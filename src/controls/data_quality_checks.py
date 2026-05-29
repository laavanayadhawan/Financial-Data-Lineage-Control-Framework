from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

import pandas as pd

from src.controls.base import ControlResult, ExceptionRecord, make_result


def _primary_key_from_row(row: pd.Series, columns: Sequence[str]) -> str:
    parts = []
    for column in columns:
        parts.append(str(row.get(column, "")))
    return "|".join(parts)


def check_missing_values(
    df: pd.DataFrame,
    table_name: str,
    required_columns: Iterable[str],
    control_id_prefix: str,
) -> Tuple[List[ControlResult], List[ExceptionRecord]]:
    results: List[ControlResult] = []
    exceptions: List[ExceptionRecord] = []

    for index, column in enumerate(required_columns, start=1):
        control_id = f"{control_id_prefix}_{index:03d}"

        if column not in df.columns:
            missing_count = len(df)
            failed_rows = df.copy()
        else:
            failed_rows = df[df[column].isna() | (df[column].astype(str).str.strip() == "")]
            missing_count = len(failed_rows)

        result = make_result(
            control_id=control_id,
            control_name=f"Missing values in {column}",
            category="Completeness",
            table_name=table_name,
            severity="HIGH",
            failed_records=missing_count,
            threshold="0 missing required values",
            pass_description=f"No missing values found in {table_name}.{column}.",
            fail_description=f"{missing_count} missing values found in {table_name}.{column}.",
        )
        results.append(result)

        for _, row in failed_rows.head(50).iterrows():
            exceptions.append(
                ExceptionRecord(
                    exception_id="",
                    control_id=control_id,
                    control_name=result.control_name,
                    severity=result.severity,
                    table_name=table_name,
                    primary_key=_primary_key_from_row(row, ["trade_id", "as_of_date", "book", "instrument_id"]),
                    issue_description=f"Required field '{column}' is missing.",
                    suggested_root_cause="Upstream source produced an incomplete record or transformation dropped a required value.",
                    lineage_source=f"{table_name} -> downstream reporting",
                    downstream_impact="Missing required values can break joins, aggregations, and reconciliations.",
                )
            )

    return results, exceptions


def check_duplicate_key(
    df: pd.DataFrame,
    table_name: str,
    key_columns: List[str],
    control_id: str,
    severity: str = "HIGH",
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    existing_columns = [col for col in key_columns if col in df.columns]

    if len(existing_columns) != len(key_columns):
        duplicate_rows = df.copy()
    else:
        duplicate_rows = df[df.duplicated(subset=key_columns, keep=False)]

    result = make_result(
        control_id=control_id,
        control_name=f"Duplicate key check on {', '.join(key_columns)}",
        category="Uniqueness",
        table_name=table_name,
        severity=severity,
        failed_records=len(duplicate_rows),
        threshold="0 duplicate keys",
        pass_description=f"No duplicate keys found in {table_name}.",
        fail_description=f"{len(duplicate_rows)} duplicate records found in {table_name} for key {key_columns}.",
    )

    exceptions = []
    for _, row in duplicate_rows.head(100).iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=table_name,
                primary_key=_primary_key_from_row(row, key_columns),
                issue_description=f"Duplicate key found for {key_columns}.",
                suggested_root_cause="Source system may have replayed records or failed to enforce uniqueness.",
                lineage_source=f"{table_name} -> downstream aggregation",
                downstream_impact="Duplicate records may overstate positions, exposure, and report totals.",
            )
        )

    return result, exceptions


def check_allowed_values(
    df: pd.DataFrame,
    table_name: str,
    column: str,
    allowed_values: Iterable[str],
    control_id: str,
    severity: str = "MEDIUM",
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    allowed = set(allowed_values)

    if column not in df.columns:
        failed_rows = df.copy()
    else:
        failed_rows = df[~df[column].isin(allowed)]

    result = make_result(
        control_id=control_id,
        control_name=f"Allowed values check for {column}",
        category="Validity",
        table_name=table_name,
        severity=severity,
        failed_records=len(failed_rows),
        threshold=f"Values must be in {sorted(allowed)}",
        pass_description=f"All values in {table_name}.{column} are valid.",
        fail_description=f"{len(failed_rows)} invalid values found in {table_name}.{column}.",
    )

    exceptions = []
    for _, row in failed_rows.head(100).iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=table_name,
                primary_key=_primary_key_from_row(row, ["trade_id", "as_of_date", "book", "instrument_id"]),
                issue_description=f"Invalid value '{row.get(column)}' found in column '{column}'.",
                suggested_root_cause="Source system sent a non-standard domain value or mapping logic is incomplete.",
                lineage_source=f"{table_name} -> downstream transformations",
                downstream_impact="Invalid domain values can cause incorrect classification, filters, and aggregations.",
            )
        )

    return result, exceptions


def check_numeric_range(
    df: pd.DataFrame,
    table_name: str,
    column: str,
    control_id: str,
    min_value: float | None = None,
    max_value: float | None = None,
    severity: str = "MEDIUM",
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    if column not in df.columns:
        failed_rows = df.copy()
    else:
        series = pd.to_numeric(df[column], errors="coerce")
        failed_mask = pd.Series(False, index=df.index)
        if min_value is not None:
            failed_mask = failed_mask | (series < min_value)
        if max_value is not None:
            failed_mask = failed_mask | (series > max_value)
        failed_mask = failed_mask | series.isna()
        failed_rows = df[failed_mask]

    threshold_parts = []
    if min_value is not None:
        threshold_parts.append(f">= {min_value}")
    if max_value is not None:
        threshold_parts.append(f"<= {max_value}")
    threshold = " and ".join(threshold_parts) if threshold_parts else "numeric value required"

    result = make_result(
        control_id=control_id,
        control_name=f"Numeric range check for {column}",
        category="Validity",
        table_name=table_name,
        severity=severity,
        failed_records=len(failed_rows),
        threshold=threshold,
        pass_description=f"All values in {table_name}.{column} are within range.",
        fail_description=f"{len(failed_rows)} values in {table_name}.{column} are outside the expected range.",
    )

    exceptions = []
    for _, row in failed_rows.head(100).iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=table_name,
                primary_key=_primary_key_from_row(row, ["trade_id", "as_of_date", "book", "instrument_id"]),
                issue_description=f"Value '{row.get(column)}' violates range rule for '{column}'.",
                suggested_root_cause="Bad upstream value, incorrect sign convention, or transformation error.",
                lineage_source=f"{table_name} -> valuation/reporting",
                downstream_impact="Out-of-range values may distort valuation, exposure, and statistical controls.",
            )
        )

    return result, exceptions


def check_stale_prices(
    prices_df: pd.DataFrame,
    as_of_date: str,
    control_id: str,
    max_stale_days: int = 3,
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    prices = prices_df.copy()
    prices["last_updated_timestamp"] = pd.to_datetime(prices["last_updated_timestamp"], errors="coerce")
    as_of = pd.to_datetime(as_of_date)
    prices["days_since_update"] = (as_of - prices["last_updated_timestamp"]).dt.days

    stale = prices[prices["days_since_update"] > max_stale_days]

    result = make_result(
        control_id=control_id,
        control_name="Stale market price check",
        category="Market Data",
        table_name="market_prices",
        severity="HIGH",
        failed_records=len(stale),
        threshold=f"last update <= {max_stale_days} days old",
        pass_description="No stale market prices found.",
        fail_description=f"{len(stale)} stale market prices found.",
    )

    exceptions = []
    for _, row in stale.iterrows():
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name="market_prices",
                primary_key=str(row.get("instrument_id")),
                issue_description=f"Price is {int(row.get('days_since_update'))} days old.",
                suggested_root_cause="Market data vendor feed may be delayed or failed for this instrument.",
                lineage_source="market_prices -> positions_finance -> regulatory_report",
                downstream_impact="Stale prices can misstate market value, exposure, risk, and report totals.",
            )
        )

    return result, exceptions
