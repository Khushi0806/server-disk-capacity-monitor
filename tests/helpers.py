from datetime import date

from src.models import Rule, UsageRecord


def rows(values, host="node"):
    """Create rows from (date-string, used, total, inode) tuples."""
    return {host: [UsageRecord(date.fromisoformat(day), host, used, total, inode) for day, used, total, inode in values]}


def rule(kind, **params):
    return Rule("1", "node", kind, params)
