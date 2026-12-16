"""Typed data models shared by loading and evaluation."""
from dataclasses import dataclass
from datetime import date
from typing import TypeAlias


@dataclass(frozen=True)
class UsageRecord:
    date: date
    host: str
    used_gb: float
    total_gb: float
    inode_pct: float

    @property
    def disk_util_pct(self) -> float:
        return self.used_gb / self.total_gb * 100.0


@dataclass(frozen=True)
class Rule:
    id: str
    host: str
    type: str
    parameters: dict[str, float | int]


@dataclass(frozen=True)
class Alert:
    date: date
    rule_id: str
    host: str
    message: str


RecordsByHost: TypeAlias = dict[str, list[UsageRecord]]
