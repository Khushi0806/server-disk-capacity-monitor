"""Command line entry point for the Server Disk Capacity Monitor."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from src.data_loader import InputError, load_records, load_rules
from src.formatters import format_alert
from src.rule_engine import evaluate_rules


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate disk capacity and inode alerts from daily CSV snapshots."
    )
    parser.add_argument("csv_file", type=Path, help="daily disk usage CSV")
    parser.add_argument("rules_file", type=Path, help="JSON alert rule configuration")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        records = load_records(args.csv_file)
        rules = load_rules(args.rules_file)
        for alert in evaluate_rules(records, rules):
            print(format_alert(alert))
    except (InputError, OSError, UnicodeError, csv.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
