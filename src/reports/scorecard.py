from __future__ import annotations

from pathlib import Path
from typing import Iterable

import pandas as pd

from src.controls.base import ControlResult


def control_results_to_dataframe(results: Iterable[ControlResult]) -> pd.DataFrame:
    df = pd.DataFrame([result.to_dict() for result in results])
    expected_columns = [
        "control_id",
        "control_name",
        "category",
        "table_name",
        "severity",
        "status",
        "failed_records",
        "threshold",
        "description",
    ]
    if df.empty:
        df = pd.DataFrame(columns=expected_columns)
    return df


def build_scorecard(control_results_df: pd.DataFrame) -> pd.DataFrame:
    if control_results_df.empty:
        return pd.DataFrame(columns=["category", "total_controls", "passed", "failed", "score_percent"])

    grouped = (
        control_results_df.groupby("category")
        .agg(
            total_controls=("control_id", "count"),
            passed=("status", lambda values: int((values == "PASS").sum())),
            failed=("status", lambda values: int((values == "FAIL").sum())),
        )
        .reset_index()
    )
    grouped["score_percent"] = (grouped["passed"] / grouped["total_controls"] * 100).round(2)
    return grouped.sort_values(["score_percent", "category"])


def build_severity_summary(control_results_df: pd.DataFrame) -> pd.DataFrame:
    failed = control_results_df[control_results_df["status"] == "FAIL"]
    if failed.empty:
        return pd.DataFrame(columns=["severity", "failed_controls", "failed_records"])

    summary = (
        failed.groupby("severity")
        .agg(
            failed_controls=("control_id", "count"),
            failed_records=("failed_records", "sum"),
        )
        .reset_index()
    )

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    summary["severity_order"] = summary["severity"].map(severity_order).fillna(99)
    summary = summary.sort_values("severity_order").drop(columns=["severity_order"])
    return summary


def write_control_summary_markdown(
    control_results_df: pd.DataFrame,
    scorecard_df: pd.DataFrame,
    severity_df: pd.DataFrame,
    output_path: Path,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    total_controls = len(control_results_df)
    passed = int((control_results_df["status"] == "PASS").sum()) if total_controls else 0
    failed = int((control_results_df["status"] == "FAIL").sum()) if total_controls else 0
    total_failed_records = int(control_results_df["failed_records"].sum()) if total_controls else 0

    lines = []
    lines.append("# Financial Data Control Summary")
    lines.append("")
    lines.append(f"Total controls run: **{total_controls}**")
    lines.append(f"Passed controls: **{passed}**")
    lines.append(f"Failed controls: **{failed}**")
    lines.append(f"Total failed records: **{total_failed_records}**")
    lines.append("")

    lines.append("## Scorecard by Category")
    lines.append("")
    if scorecard_df.empty:
        lines.append("No scorecard records generated.")
    else:
        lines.append(scorecard_df.to_markdown(index=False))
    lines.append("")

    lines.append("## Failed Controls by Severity")
    lines.append("")
    if severity_df.empty:
        lines.append("No failed controls.")
    else:
        lines.append(severity_df.to_markdown(index=False))
    lines.append("")

    lines.append("## Failed Control Details")
    lines.append("")
    failed_controls = control_results_df[control_results_df["status"] == "FAIL"]
    if failed_controls.empty:
        lines.append("No failed controls.")
    else:
        for _, row in failed_controls.iterrows():
            lines.append(f"### {row['control_id']} - {row['control_name']}")
            lines.append(f"- Category: {row['category']}")
            lines.append(f"- Table: {row['table_name']}")
            lines.append(f"- Severity: {row['severity']}")
            lines.append(f"- Failed records: {row['failed_records']}")
            lines.append(f"- Description: {row['description']}")
            lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")
