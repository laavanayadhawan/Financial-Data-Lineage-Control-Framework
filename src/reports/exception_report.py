from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

import pandas as pd

from src.controls.base import ExceptionRecord


def assign_exception_ids(exceptions: Iterable[ExceptionRecord]) -> List[ExceptionRecord]:
    output = []
    for index, exception in enumerate(exceptions, start=1):
        exception.exception_id = f"EXC_{index:06d}"
        output.append(exception)
    return output


def write_exception_report(exceptions: Iterable[ExceptionRecord], output_path: Path) -> pd.DataFrame:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    assigned = assign_exception_ids(exceptions)
    df = pd.DataFrame([exception.to_dict() for exception in assigned])

    expected_columns = [
        "exception_id",
        "control_id",
        "control_name",
        "severity",
        "table_name",
        "primary_key",
        "issue_description",
        "suggested_root_cause",
        "lineage_source",
        "downstream_impact",
    ]

    if df.empty:
        df = pd.DataFrame(columns=expected_columns)

    df.to_csv(output_path, index=False)
    return df
