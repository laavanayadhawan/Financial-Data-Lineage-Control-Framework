from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Iterable, List, Optional


@dataclass
class ControlResult:
    control_id: str
    control_name: str
    category: str
    table_name: str
    severity: str
    status: str
    failed_records: int
    threshold: str
    description: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExceptionRecord:
    exception_id: str
    control_id: str
    control_name: str
    severity: str
    table_name: str
    primary_key: str
    issue_description: str
    suggested_root_cause: str
    lineage_source: str
    downstream_impact: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def make_result(
    control_id: str,
    control_name: str,
    category: str,
    table_name: str,
    severity: str,
    failed_records: int,
    threshold: str,
    pass_description: str,
    fail_description: Optional[str] = None,
) -> ControlResult:
    status = "PASS" if failed_records == 0 else "FAIL"
    description = pass_description if status == "PASS" else (fail_description or pass_description)

    return ControlResult(
        control_id=control_id,
        control_name=control_name,
        category=category,
        table_name=table_name,
        severity=severity,
        status=status,
        failed_records=int(failed_records),
        threshold=threshold,
        description=description,
    )


def records_to_dicts(records: Iterable[Any]) -> List[Dict[str, Any]]:
    output = []
    for record in records:
        if hasattr(record, "to_dict"):
            output.append(record.to_dict())
        elif isinstance(record, dict):
            output.append(record)
        else:
            output.append(dict(record))
    return output
