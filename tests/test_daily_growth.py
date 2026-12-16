import unittest

from src.rule_engine import evaluate_rules
from tests.helpers import rows, rule


class DailyGrowthTests(unittest.TestCase):
    def evaluate(self, samples, streak=2):
        return evaluate_rules(rows(samples), [rule("daily_growth_gb", min_delta_gb=10, streak_days=streak)])

    def test_streak_fires_once_when_completed_at_boundary(self):
        alerts = self.evaluate([
            ("2026-01-01", 10, 100, 10), ("2026-01-02", 20, 100, 10),
            ("2026-01-03", 30, 100, 10), ("2026-01-04", 40, 100, 10),
        ])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-03"])

    def test_one_day_streak_fires_on_first_qualifying_transition_only(self):
        alerts = self.evaluate([
            ("2026-01-01", 0, 100, 1), ("2026-01-02", 10, 100, 1),
            ("2026-01-03", 20, 100, 1),
        ], streak=1)
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-02"])

    def test_one_snapshot_is_insufficient_for_daily_growth(self):
        alerts = self.evaluate([("2026-01-01", 10, 100, 1)])
        self.assertEqual(alerts, [])

    def test_insufficient_increase_and_missing_day_break_streak(self):
        alerts = self.evaluate([
            ("2026-01-01", 0, 100, 1), ("2026-01-02", 10, 100, 1),
            ("2026-01-04", 20, 100, 1), ("2026-01-05", 30, 100, 1),
            ("2026-01-06", 31, 100, 1), ("2026-01-07", 41, 100, 1),
            ("2026-01-08", 51, 100, 1),
        ])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-08"])

    def test_new_qualifying_streak_can_fire_after_inactive_day(self):
        alerts = self.evaluate([
            ("2026-01-01", 0, 100, 1), ("2026-01-02", 10, 100, 1),
            ("2026-01-03", 20, 100, 1), ("2026-01-04", 20, 100, 1),
            ("2026-01-05", 30, 100, 1), ("2026-01-06", 40, 100, 1),
        ])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-03", "2026-01-06"])
