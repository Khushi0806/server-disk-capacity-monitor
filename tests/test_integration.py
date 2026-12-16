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

    def test_numeric_ids_precede_text_ids_and_zero_padded_ties_are_stable(self):
        data = rows([("2026-01-01", 100, 100, 100)])
        rules = [
            Rule("alpha", "node", "utilization_pct", {"threshold_pct": 50}),
            Rule("2", "node", "utilization_pct", {"threshold_pct": 50}),
            Rule("02", "node", "utilization_pct", {"threshold_pct": 50}),
            Rule("10", "node", "utilization_pct", {"threshold_pct": 50}),
        ]
        alerts = evaluate_rules(data, rules)
        self.assertEqual([alert.rule_id for alert in alerts], ["2", "02", "10", "alpha"])

    def test_rule_states_are_independent_and_unmatched_hosts_are_silent(self):
        data = rows([
            ("2026-01-01", 80, 100, 0), ("2026-01-02", 90, 100, 0),
            ("2026-01-03", 90, 100, 0), ("2026-01-04", 74, 100, 0),
            ("2026-01-05", 80, 100, 0), ("2026-01-06", 90, 100, 0),
        ])
        rules = [
            Rule("1", "node", "utilization_pct", {"threshold_pct": 80, "hysteresis_pct": 5}),
            Rule("2", "node", "utilization_pct", {"threshold_pct": 90, "hysteresis_pct": 0}),
            Rule("3", "no-snapshot", "utilization_pct", {"threshold_pct": 1}),
        ]
        alerts = evaluate_rules(data, rules)
        self.assertEqual([(a.date.isoformat(), a.rule_id) for a in alerts], [
            ("2026-01-01", "1"), ("2026-01-02", "2"),
            ("2026-01-05", "1"), ("2026-01-06", "2"),
        ])

    def test_no_matching_rules_or_snapshots_produces_no_alerts(self):
        self.assertEqual(evaluate_rules(rows([("2026-01-01", 1, 100, 1)]), []), [])
        self.assertEqual(evaluate_rules({}, [Rule("1", "missing", "utilization_pct", {"threshold_pct": 1})]), [])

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

    def test_cli_runs_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            csv_path = work / "input.csv"
            rules_path = work / "rules.json"
            csv_path.write_text(
                "date,host,used_gb,total_gb,inode_pct\n2026-01-01,n,90,100,0\n",
                encoding="utf-8",
            )
            rules_path.write_text(
                '[{"id":"1","host":"n","type":"utilization_pct","threshold_pct":90}]',
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                cwd=work, capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "2026-01-01 1 n utilization_pct >= 90%\n")
        self.assertEqual(result.stderr, "")

    def test_cli_no_alerts_is_silent_and_invalid_later_row_has_no_partial_alerts(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            csv_path = work / "input.csv"
            rules_path = work / "rules.json"
            rules_path.write_text(
                '[{"id":"1","host":"n","type":"utilization_pct","threshold_pct":90}]',
                encoding="utf-8",
            )
            csv_path.write_text(
                "date,host,used_gb,total_gb,inode_pct\n2026-01-01,n,10,100,0\n",
                encoding="utf-8",
            )
            clean = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual((clean.returncode, clean.stdout, clean.stderr), (0, "", ""))

            csv_path.write_text(
                "date,host,used_gb,total_gb,inode_pct\n"
                "2026-01-01,n,90,100,0\n2026-01-02,n,bad,100,0\n",
                encoding="utf-8",
            )
            invalid = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(invalid.returncode, 2)
        self.assertEqual(invalid.stdout, "")
        self.assertIn("numeric", invalid.stderr)

    def test_cli_reports_missing_json_and_invalid_rule_files_to_stderr(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            csv_path = work / "input.csv"
            rules_path = work / "rules.json"
            csv_path.write_text("date,host,used_gb,total_gb,inode_pct\n", encoding="utf-8")
            missing = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
            rules_path.write_text("{", encoding="utf-8")
            invalid_json = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
            rules_path.write_text('[{"id":"x","host":"n","type":"unknown"}]', encoding="utf-8")
            invalid_schema = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
        for result in (missing, invalid_json, invalid_schema):
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            self.assertTrue(result.stderr.strip())

    def test_cli_reports_missing_required_csv_column_to_stderr(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            csv_path = work / "input.csv"
            rules_path = work / "rules.json"
            csv_path.write_text("date,host,used_gb,total_gb\n", encoding="utf-8")
            rules_path.write_text("[]", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "alerts.py"), str(csv_path), str(rules_path)],
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("missing required columns", result.stderr)

    def test_argparse_rejects_zero_one_and_three_positional_arguments(self):
        for arguments in ([], ["disk.csv"], ["disk.csv", "rules.json", "extra"]):
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    [sys.executable, str(ROOT / "alerts.py"), *arguments],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("usage:", result.stderr.lower())
