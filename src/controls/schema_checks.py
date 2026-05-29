from __future__ import annotations

from typing import List, Tuple

import pandas as pd

from src.controls.base import ControlResult, ExceptionRecord, make_result


def check_schema_drift(
    df: pd.DataFrame,
    table_name: str,
    expected_columns: List[str],
    control_id: str,
) -> Tuple[ControlResult, List[ExceptionRecord]]:
    actual_columns = set(df.columns)
    expected_columns_set = set(expected_columns)

    missing_columns = sorted(expected_columns_set - actual_columns)
    extra_columns = sorted(actual_columns - expected_columns_set)
    failed_records = len(missing_columns) + len(extra_columns)

    result = make_result(
        control_id=control_id,
        control_name="Schema drift check",
        category="Schema",
        table_name=table_name,
        severity="CRITICAL",
        failed_records=failed_records,
        threshold="0 missing or unexpected columns",
        pass_description=f"{table_name} schema matches expected schema.",
        fail_description=f"{table_name} schema drift detected. Missing={missing_columns}, Extra={extra_columns}.",
    )

    exceptions: List[ExceptionRecord] = []
    for column in missing_columns:
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=table_name,
                primary_key=column,
                issue_description=f"Expected column '{column}' is missing.",
                suggested_root_cause="Upstream file layout changed or feed contract was not followed.",
                lineage_source=f"{table_name} -> downstream controls",
                downstream_impact="Controls and transformations depending on this column may fail or produce incorrect results.",
            )
        )

    for column in extra_columns:
        exceptions.append(
            ExceptionRecord(
                exception_id="",
                control_id=control_id,
                control_name=result.control_name,
                severity=result.severity,
                table_name=table_name,
                primary_key=column,
                issue_description=f"Unexpected column '{column}' was found.",
                suggested_root_cause="Upstream source added a field without updating the downstream contract.",
                lineage_source=f"{table_name} -> downstream controls",
                downstream_impact="Unexpected fields may indicate schema drift and downstream compatibility risk.",
            )
        )

    return result, exceptions
