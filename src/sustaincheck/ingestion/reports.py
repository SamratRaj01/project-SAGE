from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from sustaincheck.schemas import ReportInfo


def load_reports(path: Path) -> dict[str, ReportInfo]:
    if not path.exists():
        return {}
    raw = yaml.safe_load(path.read_text()) or {}
    reports: dict[str, ReportInfo] = {}
    for source, fields in raw.items():
        if not isinstance(fields, dict):
            raise ValueError(f"Bad entry for {source} in {path}: expected institution, title, date")
        try:
            reports[source] = ReportInfo(source=source, **fields)
        except ValidationError as e:
            raise ValueError(f"Bad entry for {source} in {path}: {e}") from e
    return reports

