import unittest

from src.rule_engine import evaluate_rules
from tests.helpers import rows, rule


class DaysToFullTests(unittest.TestCase):
    def test_all_positive_growth_and_rearm_when_condition_clears(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 1), ("2026-01-02", 60, 100, 1),
            ("2026-01-03", 70, 100, 1), ("2026-01-04", 80, 100, 1),
            ("2026-01-05", 90, 100, 1), ("2026-01-06", 70, 100, 1),
            ("2026-01-07", 95, 100, 1), ("2026-01-08", 90, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=2)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-04", "2026-01-07"])
        self.assertEqual(alerts[0].message, "days_to_full <= 2d (2d)")

    def test_mixed_positive_and_negative_growth_uses_arithmetic_average(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 1), ("2026-01-02", 70, 100, 1),
            ("2026-01-03", 60, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=8)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-03"])
        self.assertEqual(alerts[0].message, "days_to_full <= 8d (8d)")

    def test_fractional_days_to_full_display_is_floored(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 45, 100, 1), ("2026-01-02", 55, 100, 1),
            ("2026-01-03", 75, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=2)])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].message, "days_to_full <= 2d (1d)")

    def test_zero_average_growth_does_not_predict(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 1), ("2026-01-02", 60, 100, 1),
            ("2026-01-03", 50, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=100)])
        self.assertEqual(alerts, [])

    def test_negative_average_growth_does_not_predict(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 70, 100, 1), ("2026-01-02", 65, 100, 1),
            ("2026-01-03", 55, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=100)])
        self.assertEqual(alerts, [])

    def test_insufficient_history_does_not_predict(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 1), ("2026-01-02", 60, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=100)])
        self.assertEqual(alerts, [])

    def test_missing_calendar_transition_invalidates_window(self):
        alerts = evaluate_rules(rows([
            ("2026-01-01", 50, 100, 1), ("2026-01-02", 60, 100, 1),
            ("2026-01-04", 80, 100, 1), ("2026-01-05", 90, 100, 1),
        ]), [rule("days_to_full", lookback_days=2, max_days_left=100)])
        self.assertEqual(alerts, [])

