import unittest

from src.rule_engine import evaluate_rules
from src.formatters import format_alert
from tests.helpers import rows, rule


class UtilizationTests(unittest.TestCase):
    def test_threshold_boundary_hysteresis_reset_and_retrigger(self):
        data = rows([
            ("2026-01-01", 85, 100, 1), ("2026-01-02", 90, 100, 1),
            ("2026-01-03", 82, 100, 1), ("2026-01-04", 81.9, 100, 1),
            ("2026-01-05", 85, 100, 1),
        ])
        alerts = evaluate_rules(data, [rule("utilization_pct", threshold_pct=85, hysteresis_pct=3)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-01", "2026-01-05"])
        self.assertEqual(alerts[0].message, "utilization_pct >= 85%")

    def test_zero_hysteresis_and_decimal_threshold_boundary(self):
        data = rows([
            ("2026-01-01", 84.9999, 100, 0), ("2026-01-02", 85, 100, 0),
            ("2026-01-03", 84.9999, 100, 0), ("2026-01-04", 85, 100, 0),
        ])
        alerts = evaluate_rules(data, [rule("utilization_pct", threshold_pct=85, hysteresis_pct=0)])
        self.assertEqual([a.date.isoformat() for a in alerts], ["2026-01-02", "2026-01-04"])

    def test_small_decimal_threshold_formats_without_scientific_notation(self):
        data = rows([("2026-01-01", 0.00001, 100, 0)])
        alerts = evaluate_rules(data, [rule("utilization_pct", threshold_pct=0.00001)])
        self.assertEqual(
            format_alert(alerts[0]),
            "2026-01-01 1 node utilization_pct >= 0.00001%",
        )

