import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.models import Rule
from src.rule_engine import evaluate_rules
from tests.helpers import rows

ROOT = Path(__file__).resolve().parents[1]


class IntegrationTests(unittest.TestCase):
    def test_multiple_rules_same_day_sorted_by_date_and_id(self):
        data = rows([("2026-01-01", 70, 100, 70), ("2026-01-02", 90, 100, 100)])
        rules = [Rule("10", "node", "utilization_pct", {"threshold_pct": 90}),
                 Rule("2", "node", "inode_divergence", {"min_gap_pct": 10})]
        alerts = evaluate_rules(data, rules)
        self.assertEqual([a.rule_id for a in alerts], ["2", "10"])

    def test_cli_from_project_root(self):
        result = subprocess.run(
            [sys.executable, "alerts.py", "disk_usage.csv", "rules.json"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        dates = [line[:10] for line in result.stdout.splitlines()]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(result.stderr, "")

    def test_cli_sample_output_exact_and_sorted(self):
        result = subprocess.run(
            [sys.executable, "alerts.py", "disk_usage.csv", "rules.json"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        expected = (
            "2026-09-03 2 app-node-02 daily_growth_gb >= 40GB (2d)\n"
            "2026-09-03 4 app-node-02 inode_divergence >= 25%\n"
            "2026-09-04 1 db-prod-01 utilization_pct >= 85%\n"
            "2026-09-04 3 db-prod-01 days_to_full <= 5d (3d)\n"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertEqual(result.stderr, "")

    def test_multiple_hosts_with_different_rules(self):
        data = rows([
            ("2026-01-01", 70, 100, 70), ("2026-01-02", 90, 100, 90),
        ])
        data.update(rows([
            ("2026-01-01", 50, 100, 50), ("2026-01-02", 50, 100, 80),
        ], host="other"))
        rules = [
            Rule("1", "node", "utilization_pct", {"threshold_pct": 90}),
            Rule("2", "other", "inode_divergence", {"min_gap_pct": 20}),
        ]
        alerts = evaluate_rules(data, rules)
        self.assertEqual([(a.date.isoformat(), a.rule_id, a.host) for a in alerts], [
            ("2026-01-02", "1", "node"), ("2026-01-02", "2", "other"),
        ])

    def test_cli_errors_go_to_stderr(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.csv"
            result = subprocess.run([sys.executable, str(ROOT / "alerts.py"), str(missing), str(ROOT / "rules.json")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("error:", result.stderr)
