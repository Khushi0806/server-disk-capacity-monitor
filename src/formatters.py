"""Stable human-readable alert formatting."""
from .models import Alert


def format_alert(alert: Alert) -> str:
    """Format a single alert using the assessment's four-column layout."""
    return f"{alert.date.isoformat()} {alert.rule_id} {alert.host} {alert.message}"
