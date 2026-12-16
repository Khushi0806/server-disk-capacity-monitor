"""CSV and JSON parsing plus input validation."""
from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path
from typing import Any

from .models import RecordsByHost, Rule, UsageRecord


class InputError(ValueError):
    """An input file is readable but violates the documented format."""


CSV_COLUMNS = {"date", "host", "used_gb", "total_gb", "inode_pct"}
RULE_PARAMETERS: dict[str, tuple[set[str], set[str]]] = {
    "utilization_pct": ({"threshold_pct"}, {"hysteresis_pct"}),
    "daily_growth_gb": ({"min_delta_gb", "streak_days"}, set()),
    "days_to_full": ({"lookback_days", "max_days_left"}, set()),
    "inode_divergence": ({"min_gap_pct"}, set()),
}


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object while rejecting repeated member names."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_records(path: Path) -> RecordsByHost:
    """Read, validate and date-sort CSV records, rejecting duplicate host-days."""
    try:
        handle = path.open("r", newline="", encoding="utf-8-sig")
    except OSError:
        raise
    with handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames is None:
            raise InputError("CSV is empty or has no header")
        if any(not name.strip() for name in reader.fieldnames):
            raise InputError("CSV contains an empty column name")
        normalized_headers = [name.strip() for name in reader.fieldnames]
        if len(normalized_headers) != len(set(normalized_headers)):
            raise InputError("CSV contains duplicate column names")
        missing = CSV_COLUMNS - set(reader.fieldnames)
        if missing:
            raise InputError(f"CSV missing required columns: {', '.join(sorted(missing))}")
        records: RecordsByHost = {}
        seen: set[tuple[str, date]] = set()
        for line, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise InputError(f"CSV line {line}: malformed row or missing field")
            host = row["host"].strip()
            if not host:
                raise InputError(f"CSV line {line}: host must not be empty")
            try:
                day = date.fromisoformat(row["date"].strip())
            except ValueError as exc:
                raise InputError(f"CSV line {line}: invalid date {row['date']!r}; expected YYYY-MM-DD") from exc
            try:
                used, total, inode = (float(row[name]) for name in ("used_gb", "total_gb", "inode_pct"))
            except ValueError as exc:
                raise InputError(f"CSV line {line}: used_gb, total_gb and inode_pct must be numeric") from exc
            if not all(math.isfinite(v) for v in (used, total, inode)):
                raise InputError(f"CSV line {line}: numeric values must be finite")
            if used < 0 or total < 0:
                raise InputError(f"CSV line {line}: storage values must not be negative")
            if total == 0:
                raise InputError(f"CSV line {line}: total_gb must be greater than zero")
            if used > total:
                raise InputError(f"CSV line {line}: used_gb must not exceed total_gb")
            if not 0 <= inode <= 100:
                raise InputError(f"CSV line {line}: inode_pct must be between 0 and 100")
            key = (host, day)
            if key in seen:
                raise InputError(f"CSV line {line}: duplicate record for host {host!r} on {day.isoformat()}")
            seen.add(key)
            records.setdefault(host, []).append(UsageRecord(day, host, used, total, inode))
    for host_records in records.values():
        host_records.sort(key=lambda record: record.date)
    return records


def _number(value: Any, name: str, rule_id: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise InputError(f"rule {rule_id!r}: {name} must be a finite number")
    return float(value)


def load_rules(path: Path) -> list[Rule]:
    """Load and validate a JSON array of rules with strict per-type parameters."""
    try:
        with path.open("r", encoding="utf-8-sig") as handle:
            data = json.load(handle, object_pairs_hook=_unique_json_object)
    except json.JSONDecodeError as exc:
        raise InputError(f"invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    if not isinstance(data, list):
        raise InputError("rules JSON must contain an array")
    rules: list[Rule] = []
    ids: set[str] = set()
    for index, item in enumerate(data):
        where = f"rule at index {index}"
        if not isinstance(item, dict):
            raise InputError(f"{where} must be an object")
        rid, host, kind = item.get("id"), item.get("host"), item.get("type")
        if not isinstance(rid, (str, int)) or isinstance(rid, bool) or not str(rid).strip():
            raise InputError(f"{where}: id must be a non-empty string or integer")
        rid = str(rid)
        if rid in ids:
            raise InputError(f"duplicate rule id {rid!r}")
        ids.add(rid)
        if not isinstance(host, str) or not host.strip():
            raise InputError(f"rule {rid!r}: host must be a non-empty string")
        if not isinstance(kind, str) or kind not in RULE_PARAMETERS:
            raise InputError(f"rule {rid!r}: unsupported type {kind!r}")
        required, optional = RULE_PARAMETERS[kind]
        allowed = {"id", "host", "type"} | required | optional
        unknown = set(item) - allowed
        missing = required - set(item)
        if unknown:
            raise InputError(f"rule {rid!r}: unknown parameter(s): {', '.join(sorted(unknown))}")
        if missing:
            raise InputError(f"rule {rid!r}: missing parameter(s): {', '.join(sorted(missing))}")
        params: dict[str, float | int] = {}
        for name in required | (optional & set(item)):
            val = _number(item[name], name, rid)
            if name in {"streak_days", "lookback_days"}:
                if not val.is_integer() or val < 1:
                    raise InputError(f"rule {rid!r}: {name} must be a positive integer")
                params[name] = int(val)
            else:
                if val < 0:
                    raise InputError(f"rule {rid!r}: {name} must not be negative")
                if name in {"threshold_pct", "hysteresis_pct", "min_gap_pct"} and val > 100:
                    raise InputError(f"rule {rid!r}: {name} must not exceed 100")
                params[name] = val
        if kind == "utilization_pct" and params.get("hysteresis_pct", 0) > params["threshold_pct"]:
            raise InputError(f"rule {rid!r}: hysteresis_pct must not exceed threshold_pct")
        rules.append(Rule(rid, host.strip(), kind, params))
    return rules
