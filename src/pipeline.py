from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from src.config import (
    EXPECTED_SCHEMAS,
    RAW_DATA_DIR,
    REQUIRED_COLUMNS,
    VALID_BUY_SELL,
    VALID_CURRENCIES,
    VALID_PRODUCT_TYPES,
)
from src.controls.base import ControlResult, ExceptionRecord
from src.controls.data_quality_checks import (
    check_allowed_values,
    check_duplicate_key,
    check_missing_values,
    check_numeric_range,
    check_stale_prices,
)
from src.controls.lineage_checks import generate_lineage_graph
from src.controls.reconciliation_checks import (
    check_inactive_instruments,
    check_instrument_mapping,
    reconcile_positions,
    reconcile_trades_to_positions,
    validate_report_totals,
)
from src.controls.schema_checks import check_schema_drift
from src.controls.statistical_checks import (
    detect_iqr_anomalies,
    detect_isolation_forest_anomalies,
    detect_zscore_anomalies,
)
from src.database import FinancialDatabase
from src.reports.exception_report import write_exception_report
from src.reports.scorecard import (
    build_scorecard,
    build_severity_summary,
    control_results_to_dataframe,
    write_control_summary_markdown,
)


def load_raw_datasets(raw_data_dir: Path = RAW_DATA_DIR) -> Dict[str, pd.DataFrame]:
    datasets: Dict[str, pd.DataFrame] = {}
    for table_name in EXPECTED_SCHEMAS:
        path = raw_data_dir / f"{table_name}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing dataset: {path}. Run generate_data.py first.")
        datasets[table_name] = pd.read_csv(path)
    return datasets


def run_controls(datasets: Dict[str, pd.DataFrame], as_of_date: str) -> Tuple[List[ControlResult], List[ExceptionRecord]]:
    results: List[ControlResult] = []
    exceptions: List[ExceptionRecord] = []

    # Schema controls.
    for index, (table_name, expected_columns) in enumerate(EXPECTED_SCHEMAS.items(), start=1):
        result, exception_records = check_schema_drift(
            datasets[table_name],
            table_name,
            expected_columns,
            control_id=f"CTRL_SCHEMA_{index:03d}",
        )
        results.append(result)
        exceptions.extend(exception_records)

    # Missing-value controls.
    for table_index, (table_name, required_columns) in enumerate(REQUIRED_COLUMNS.items(), start=1):
        table_results, table_exceptions = check_missing_values(
            datasets[table_name],
            table_name,
            required_columns,
            control_id_prefix=f"CTRL_MISS_{table_index:03d}",
        )
        results.extend(table_results)
        exceptions.extend(table_exceptions)

    # Duplicate-key controls.
    duplicate_specs = [
        ("trades", ["trade_id"], "CTRL_UNIQ_001", "HIGH"),
        ("positions_front_office", ["as_of_date", "book", "instrument_id"], "CTRL_UNIQ_002", "HIGH"),
        ("positions_finance", ["as_of_date", "book", "instrument_id"], "CTRL_UNIQ_003", "HIGH"),
        ("market_prices", ["price_date", "instrument_id", "vendor"], "CTRL_UNIQ_004", "MEDIUM"),
        ("instrument_master", ["instrument_id"], "CTRL_UNIQ_005", "HIGH"),
        ("regulatory_report", ["as_of_date", "book", "asset_class"], "CTRL_UNIQ_006", "HIGH"),
    ]
    for table_name, key_columns, control_id, severity in duplicate_specs:
        result, exception_records = check_duplicate_key(datasets[table_name], table_name, key_columns, control_id, severity)
        results.append(result)
        exceptions.extend(exception_records)

    # Validity controls.
    validity_checks = [
        check_allowed_values(datasets["trades"], "trades", "buy_sell", VALID_BUY_SELL, "CTRL_VALID_001", "MEDIUM"),
        check_allowed_values(datasets["trades"], "trades", "currency", VALID_CURRENCIES, "CTRL_VALID_002", "MEDIUM"),
        check_allowed_values(datasets["trades"], "trades", "product_type", VALID_PRODUCT_TYPES, "CTRL_VALID_003", "MEDIUM"),
        check_allowed_values(datasets["market_prices"], "market_prices", "currency", VALID_CURRENCIES, "CTRL_VALID_004", "MEDIUM"),
        check_numeric_range(datasets["market_prices"], "market_prices", "price", "CTRL_VALID_005", min_value=0.0001, severity="HIGH"),
        check_numeric_range(datasets["risk_factors"], "risk_factors", "factor_value", "CTRL_VALID_006", min_value=0.0, max_value=2.0, severity="MEDIUM"),
    ]
    for result, exception_records in validity_checks:
        results.append(result)
        exceptions.extend(exception_records)

    # Market data controls.
    result, exception_records = check_stale_prices(
        datasets["market_prices"],
        as_of_date=as_of_date,
        control_id="CTRL_MKT_001",
        max_stale_days=3,
    )
    results.append(result)
    exceptions.extend(exception_records)

    # Reference-data controls.
    result, exception_records = check_instrument_mapping(
        datasets["trades"],
        datasets["instrument_master"],
        control_id="CTRL_REF_001",
    )
    results.append(result)
    exceptions.extend(exception_records)

    result, exception_records = check_inactive_instruments(
        datasets["trades"],
        datasets["instrument_master"],
        control_id="CTRL_REF_002",
    )
    results.append(result)
    exceptions.extend(exception_records)

    # Reconciliation controls.
    result, exception_records, _ = reconcile_trades_to_positions(
        datasets["trades"],
        datasets["positions_front_office"],
        control_id="CTRL_REC_001",
    )
    results.append(result)
    exceptions.extend(exception_records)

    result, exception_records, _ = reconcile_positions(
        datasets["positions_front_office"],
        datasets["positions_finance"],
        control_id="CTRL_REC_002",
        market_value_tolerance=1.0,
    )
    results.append(result)
    exceptions.extend(exception_records)

    result, exception_records, _ = validate_report_totals(
        datasets["positions_finance"],
        datasets["instrument_master"],
        datasets["regulatory_report"],
        control_id="CTRL_REP_001",
        tolerance=1.0,
    )
    results.append(result)
    exceptions.extend(exception_records)

    # Statistical controls.
    result, exception_records, _ = detect_zscore_anomalies(
        datasets["positions_finance"],
        table_name="positions_finance",
        column="market_value",
        control_id="CTRL_STAT_001",
        z_threshold=3.0,
    )
    results.append(result)
    exceptions.extend(exception_records)

    result, exception_records, _ = detect_iqr_anomalies(
        datasets["market_prices"],
        table_name="market_prices",
        column="price",
        control_id="CTRL_STAT_002",
        iqr_multiplier=1.5,
    )
    results.append(result)
    exceptions.extend(exception_records)

    result, exception_records, _ = detect_isolation_forest_anomalies(
        datasets["positions_finance"],
        table_name="positions_finance",
        numeric_columns=["quantity", "market_value"],
        control_id="CTRL_STAT_003",
        contamination=0.05,
    )
    results.append(result)
    exceptions.extend(exception_records)

    return results, exceptions


def run_pipeline(
    as_of_date: str,
    raw_data_dir: Path,
    output_dir: Path,
) -> Dict[str, pd.DataFrame]:
    output_dir.mkdir(parents=True, exist_ok=True)

    datasets = load_raw_datasets(raw_data_dir)

    db = FinancialDatabase()
    try:
        db.load_datasets(datasets)
        print(f"Loaded {len(datasets)} datasets into {db.engine.upper()} database at {db.db_path}")
    finally:
        db.close()

    results, exceptions = run_controls(datasets, as_of_date)

    control_results_df = control_results_to_dataframe(results)
    scorecard_df = build_scorecard(control_results_df)
    severity_df = build_severity_summary(control_results_df)
    exception_df = write_exception_report(exceptions, output_dir / "exception_report.csv")

    control_results_df.to_csv(output_dir / "control_results.csv", index=False)
    scorecard_df.to_csv(output_dir / "data_quality_scorecard.csv", index=False)
    severity_df.to_csv(output_dir / "severity_summary.csv", index=False)

    write_control_summary_markdown(
        control_results_df,
        scorecard_df,
        severity_df,
        output_dir / "control_summary.md",
    )

    generate_lineage_graph(output_dir / "lineage_graph.png")

    return {
        "control_results": control_results_df,
        "scorecard": scorecard_df,
        "severity_summary": severity_df,
        "exceptions": exception_df,
    }
