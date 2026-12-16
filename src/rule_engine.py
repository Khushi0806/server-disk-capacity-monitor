"""Deterministic evaluation of stateful capacity alert rules."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
import math

from .models import Alert, RecordsByHost, Rule, UsageRecord


def _rule_id_key(rule_id: str) -> tuple[int, int | str]:
    return (0, int(rule_id)) if rule_id.isdigit() else (1, rule_id)


def evaluate_rules(records: RecordsByHost, rules: list[Rule]) -> list[Alert]:
    """Evaluate rules independently per rule and return alerts in stable order."""
    alerts: list[Alert] = []
    for rule in rules:
        history = records.get(rule.host, [])
        if not history:
            continue
        alerts.extend(_evaluate_one(rule, history))
    return sorted(alerts, key=lambda a: (a.date, _rule_id_key(a.rule_id)))


def _alert(rule: Rule, record: UsageRecord, message: str) -> Alert:
    return Alert(record.date, rule.id, record.host, message)


def _format_number(value: float | int) -> str:
    """Render a finite rule value without scientific notation or padding."""
    rendered = format(Decimal(str(value)), "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return "0" if rendered in {"", "-0"} else rendered


def _evaluate_one(rule: Rule, history: list[UsageRecord]) -> list[Alert]:
    p = rule.parameters
    fired: list[Alert] = []
    previous: UsageRecord | None = None
    if rule.type == "utilization_pct":
        active = False
        threshold = p["threshold_pct"]
        reset_at = threshold - p.get("hysteresis_pct", 0)
        for record in history:
            util = record.disk_util_pct
            if active:
                if util < reset_at:
                    active = False
            elif util >= threshold:
                fired.append(_alert(rule, record, f"utilization_pct >= {_format_number(threshold)}%"))
                active = True
    elif rule.type == "daily_growth_gb":
        streak = 0
        active = False
        required = int(p["streak_days"])
        for record in history:
            consecutive = previous is not None and record.date == previous.date + timedelta(days=1)
            delta = record.used_gb - previous.used_gb if consecutive and previous else None
            if delta is None or delta < p["min_delta_gb"]:
                streak = 0
                active = False
            else:
                streak += 1
                if streak >= required and not active:
                    fired.append(_alert(rule, record, f"daily_growth_gb >= {_format_number(p['min_delta_gb'])}GB ({required}d)"))
                    active = True
            previous = record
    elif rule.type == "days_to_full":
        lookback = int(p["lookback_days"])
        active = False
        for index, record in enumerate(history):
            growths: list[float] = []
            valid = index >= lookback
            if valid:
                window = history[index - lookback:index + 1]
                for left, right in zip(window, window[1:]):
                    if right.date != left.date + timedelta(days=1):
                        valid = False
                        break
                    growth = right.used_gb - left.used_gb
                    growths.append(growth)
            # Average every valid daily transition, including zero and
            # negative changes. A prediction is useful only with net growth.
            average_growth = sum(growths) / lookback if valid and len(growths) == lookback else None
            predicted = (
                (record.total_gb - record.used_gb) / average_growth
                if average_growth is not None and average_growth > 0
                else None
            )
            condition = predicted is not None and predicted <= p["max_days_left"]
            if condition and not active:
                fired.append(_alert(rule, record, f"days_to_full <= {_format_number(p['max_days_left'])}d ({math.floor(predicted)}d)"))
            active = bool(condition)
    elif rule.type == "inode_divergence":
        for record in history:
            consecutive = previous is not None and record.date == previous.date + timedelta(days=1)
            gap = record.inode_pct - record.disk_util_pct
            condition = gap >= p["min_gap_pct"]
            if condition and consecutive and previous is not None:
                prior_gap = previous.inode_pct - previous.disk_util_pct
                if prior_gap < p["min_gap_pct"]:
                    fired.append(_alert(rule, record, f"inode_divergence >= {_format_number(p['min_gap_pct'])}%"))
            previous = record
    return fired
