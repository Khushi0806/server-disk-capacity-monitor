import unittest

from src.rule_engine import evaluate_rules
from tests.helpers import rows, rule


class InodeDivergenceTests(unittest.TestCase):
    def test_first_day_above_threshold_does_not_fire_and_exact_crossing_does(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 80.26), ("2026-01-02", 50, 100, 80.26),
            ("2026-01-03", 50, 100, 50), ("2026-01-04", 50, 100, 80.25),
        ]), [rule("inode_divergence", min_gap_pct=30.25)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-04"])

    def test_crossing_and_rearming(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 60), ("2026-01-02", 60, 100, 85),
            ("2026-01-03", 60, 100, 90), ("2026-01-04", 80, 100, 90),
            ("2026-01-05", 70, 100, 89), ("2026-01-06", 70, 100, 96),
        ]), [rule("inode_divergence", min_gap_pct=20)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-02", "2026-01-06"])

    def test_missing_calendar_day_does_not_count_as_crossing(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 50), ("2026-01-03", 50, 100, 80),
            ("2026-01-04", 50, 100, 80),
        ]), [rule("inode_divergence", min_gap_pct=20)])
        self.assertEqual(alerts, [])
