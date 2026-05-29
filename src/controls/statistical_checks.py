from __future__ import annotations

from typing import List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from src.controls.base import ControlResult, ExceptionRecord, make_result


def detect_zscore_anomalies(
    df: pd.DataFrame,
    table_name: str,
    column: str,
    control_id: str,
    z_threshold: float = 3.0,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    working = df.copy()
    values = pd.to_numeric(working[column], errors="coerce")

    std = values.std(ddof=0)
    if std == 0 or np.isnan(std):
        working["z_score"] = 0.0
    else:
        working["z_score"] = (values - values.mean()) / std

    anomalies = working[working["z_score"].abs() > z_threshold].copy()

    result = make_result(
        control_id=control_id,
        control_name=f"Z-score anomaly detection on {column}",
        category="Statistical",
        table_name=table_name,
        severity="MEDIUM",
        failed_records=len(anomalies),
        threshold=f"abs(z-score) <= {z_threshold}",
        pass_description=f"No z-score anomalies found in {table_name}.{column}.",
        fail_description=f"{len(anomalies)} z-score anomalies found in {table_name}.{column}.",
    )

    exceptions = _build_anomaly_exceptions(anomalies, result, column, "z_score")
    return result, exceptions, anomalies


def detect_iqr_anomalies(
    df: pd.DataFrame,
    table_name: str,
    column: str,
    control_id: str,
    iqr_multiplier: float = 1.5,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    working = df.copy()
    values = pd.to_numeric(working[column], errors="coerce")

    q1 = values.quantile(0.25)
    q3 = values.quantile(0.75)
    iqr = q3 - q1
    lower = q1 - iqr_multiplier * iqr
    upper = q3 + iqr_multiplier * iqr

    anomalies = working[(values < lower) | (values > upper)].copy()
    anomalies["iqr_lower_bound"] = lower
    anomalies["iqr_upper_bound"] = upper

    result = make_result(
        control_id=control_id,
        control_name=f"IQR anomaly detection on {column}",
        category="Statistical",
        table_name=table_name,
        severity="MEDIUM",
        failed_records=len(anomalies),
        threshold=f"between {round(float(lower), 4)} and {round(float(upper), 4)}",
        pass_description=f"No IQR anomalies found in {table_name}.{column}.",
        fail_description=f"{len(anomalies)} IQR anomalies found in {table_name}.{column}.",
    )

    exceptions = _build_anomaly_exceptions(anomalies, result, column, "IQR bounds")
    return result, exceptions, anomalies


def detect_isolation_forest_anomalies(
    df: pd.DataFrame,
    table_name: str,
    numeric_columns: List[str],
    control_id: str,
    contamination: float = 0.05,
) -> Tuple[ControlResult, List[ExceptionRecord], pd.DataFrame]:
    working = df.copy()
    model_input = working[numeric_columns].apply(pd.to_numeric, errors="coerce").fillna(0)

    if len(model_input) < 10:
        anomalies = working.iloc[0:0].copy()
    else:
        model = IsolationForest(contamination=contamination, random_state=42)
        working["isolation_forest_flag"] = model.fit_predict(model_input)
        anomalies = working[working["isolation_forest_flag"] == -1].copy()

    result = make_result(
        control_id=control_id,
        control_name="Isolation Forest anomaly detection",
        category="Statistical",
        table_name=table_name,
        severity="MEDIUM",
        failed_records=len(anomalies),
        threshold=f"contamination={contamination}",
        pass_description=f"No multivariate anomalies found in {table_name}.",
        fail_description=f"{len(anomalies)} multivariate anomalies found in {table_name}.",
    )

    exceptions = _build_anomaly_exceptions(anomalies, result, ", ".join(numeric_columns), "IsolationForest")
    return result, exceptions, anomalies


def _build_anomaly_exceptions(
    anomalies: pd.DataFrame,
    result: ControlResult,
    column: str,
    method: str,
) -> List[ExceptionRecord]:
    exceptions: List[ExceptionRecord] = []
    for _, row in anomalies.head(100).iterrows():
        primary_key = "|".join(
            str(row.get(col, "")) for col in ["as_of_date", "book", "instrument_id", "price_date"] if col in row.index
        )
        if not primary_key:
            primary_key = str(row.name)

        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=result.control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=result.table_name,
                primary_key=primary_key,
                issue_description=f"Statistical anomaly detected using {method} for {column}.",
                suggested_root_cause="Potential bad price, incorrect quantity, duplicated feed, or unusual market move requiring investigation.",
                lineage_source=f"{result.table_name} -> downstream valuation/reporting",
                downstream_impact="Anomalous values may distort risk, valuation, exposure, and report-level aggregates.",
            )
        )
    return exceptions
