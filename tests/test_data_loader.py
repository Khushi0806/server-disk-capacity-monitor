import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.data_loader import InputError, load_records, load_rules


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def csv(self, text):
        path = self.root / "usage.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_sorts_unsorted_and_supports_multiple_hosts(self):
        records = load_records(self.csv("date,host,used_gb,total_gb,inode_pct\n2026-01-02,b,2,10,20\n2026-01-01,a,1,10,10\n"))
        self.assertEqual([r.date.isoformat() for r in records["a"]], ["2026-01-01"])
        self.assertEqual(records["b"][0].used_gb, 2)

    def test_bom_reordered_header_blank_lines_extra_column_and_host_whitespace(self):
        path = self.root / "usage.csv"
        body = (
            "region,inode_pct,host,total_gb,date,used_gb\n"
            "west,0, alpha ,100,2026-01-02,0\n\n"
            "east,100,beta,100,2026-01-01,100\n"
            "west,0,alpha,100,2026-01-01,0\n"
        )
        path.write_bytes(b"\xef\xbb\xbf" + body.encode("utf-8"))
        records = load_records(path)
        self.assertEqual([r.date.isoformat() for r in records["alpha"]], ["2026-01-01", "2026-01-02"])
        self.assertEqual(records["alpha"][1].used_gb, 0)
        self.assertEqual(records["alpha"][0].inode_pct, 0)
        self.assertEqual(records["beta"][0].inode_pct, 100)

    def test_invalid_dates_hosts_numeric_ranges_and_row_shapes(self):
        cases = [
            ("2026-02-30,node,1,10,10", "invalid date"),
            ("2026-01-01,   ,1,10,10", "host must not be empty"),
            ("2026-01-01,node,NaN,10,10", "finite"),
            ("2026-01-01,node,inf,10,10", "finite"),
            ("2026-01-01,node,1,10,-Infinity", "finite"),
            ("2026-01-01,node,1,-10,10", "must not be negative"),
            ("2026-01-01,node,-1,10,10", "must not be negative"),
            ("2026-01-01,node,1,10,-0.1", "between 0 and 100"),
            ("2026-01-01,node,1,10,100.1", "between 0 and 100"),
            ("2026-01-01,node,1,10", "malformed row"),
            ("2026-01-01,node,1,10,10,unexpected", "malformed row"),
        ]
        for row, message in cases:
            csv_text = "date,host,used_gb,total_gb,inode_pct\n" + row + "\n"
            with self.subTest(row=row), self.assertRaisesRegex(InputError, message):
                load_records(self.csv(csv_text))

    def test_impossible_date_and_zero_or_negative_total(self):
        cases = [
            ("2026-04-31,node,1,10,10", "invalid date"),
            ("2026-01-01,node,0,0,0", "greater than zero"),
            ("2026-01-01,node,0,-1,0", "must not be negative"),
        ]
        for row, message in cases:
            with self.subTest(row=row), self.assertRaisesRegex(InputError, message):
                load_records(self.csv("date,host,used_gb,total_gb,inode_pct\n" + row + "\n"))

    def test_empty_and_duplicate_headers_are_rejected(self):
        headers = [
            "date,host,,used_gb,total_gb,inode_pct\n",
            "date,host,host,used_gb,total_gb,inode_pct\n",
            "date,host,host ,used_gb,total_gb,inode_pct\n",
        ]
        for header in headers:
            with self.subTest(header=header), self.assertRaises(InputError):
                load_records(self.csv(header))

    def test_missing_csv_and_invalid_utf8(self):
        with self.assertRaises(FileNotFoundError):
            load_records(self.root / "missing.csv")
        path = self.root / "invalid-utf8.csv"
        path.write_bytes(b"date,host,used_gb,total_gb,inode_pct\n\xff\xfe\n")
        with self.assertRaises(UnicodeDecodeError):
            load_records(path)

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(InputError, "duplicate"):
            load_records(self.csv(
                "date,host,used_gb,total_gb,inode_pct\n"
                "2026-01-02,a,1,10,10\n2026-01-01,b,1,10,10\n"
                "2026-01-02,a,2,10,20\n"
            ))

    def test_bad_header_date_numeric_negative_zero_and_over_capacity_rejected(self):
        cases = [
            ("other,host,used_gb,total_gb,inode_pct\n", "missing required"),
            ("date,host,used_gb,total_gb,inode_pct\nnot-a-date,a,1,10,10\n", "invalid date"),
            ("date,host,used_gb,total_gb,inode_pct\n2026-01-01,a,x,10,10\n", "numeric"),
            ("date,host,used_gb,total_gb,inode_pct\n2026-01-01,a,-1,10,10\n", "negative"),
            ("date,host,used_gb,total_gb,inode_pct\n2026-01-01,a,1,0,10\n", "greater than zero"),
            ("date,host,used_gb,total_gb,inode_pct\n2026-01-01,a,11,10,10\n", "must not exceed"),
        ]
        for body, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(InputError, error):
                load_records(self.csv(body))

    def test_empty_input(self):
        with self.assertRaisesRegex(InputError, "no header"):
            load_records(self.csv(""))

    def test_header_only_csv_has_no_records(self):
        records = load_records(self.csv("date,host,used_gb,total_gb,inode_pct\n"))
        self.assertEqual(records, {})

    def test_malformed_csv_row_rejected(self):
        with self.assertRaises((InputError, csv.Error)):
            load_records(self.csv('date,host,used_gb,total_gb,inode_pct\n2026-01-01,"unterminated,1,10,10\n'))

    def test_invalid_json_and_rule_config(self):
        path = self.root / "rules.json"
        path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(InputError, "invalid JSON"):
            load_rules(path)
        path.write_text(json.dumps([{"id": "x", "host": "a", "type": "unknown"}]), encoding="utf-8")
        with self.assertRaisesRegex(InputError, "unsupported type"):
            load_rules(path)
        path.write_text(json.dumps([{"id": "x", "host": "a", "type": "utilization_pct"}]), encoding="utf-8")
        with self.assertRaisesRegex(InputError, "missing parameter"):
            load_rules(path)

    def test_all_rule_types_integer_id_normalization_and_empty_list(self):
        path = self.root / "rules.json"
        path.write_text(json.dumps([
            {"id": 1, "host": "a", "type": "utilization_pct", "threshold_pct": 85},
            {"id": "2", "host": "b", "type": "daily_growth_gb", "min_delta_gb": 10, "streak_days": 2},
            {"id": "3", "host": "c", "type": "days_to_full", "lookback_days": 4, "max_days_left": 5},
            {"id": "4", "host": "d", "type": "inode_divergence", "min_gap_pct": 25},
        ]), encoding="utf-8")
        rules = load_rules(path)
        self.assertEqual([rule.type for rule in rules], [
            "utilization_pct", "daily_growth_gb", "days_to_full", "inode_divergence",
        ])
        self.assertEqual(rules[0].id, "1")
        path.write_text("[]", encoding="utf-8")
        self.assertEqual(load_rules(path), [])

    def test_missing_non_array_and_duplicate_json_configuration(self):
        path = self.root / "rules.json"
        with self.assertRaises(FileNotFoundError):
            load_rules(path)
        for content, message in [
            ('{}', "array"),
            ('[{"id":"x","id":"y","host":"a","type":"utilization_pct","threshold_pct":85}]', "duplicate JSON key"),
            ('[{"id":"x","host":"a","type":"utilization_pct","threshold_pct":85},{"id":"x","host":"b","type":"inode_divergence","min_gap_pct":5}]', "duplicate rule id"),
        ]:
            path.write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaisesRegex(InputError, message):
                load_rules(path)

    def test_boolean_nonfinite_and_out_of_range_rule_parameters(self):
        path = self.root / "rules.json"
        cases = [
            ('[{"id":"x","host":"a","type":"utilization_pct","threshold_pct":true}]', "finite number"),
            ('[{"id":"x","host":"a","type":"utilization_pct","threshold_pct":NaN}]', "finite number"),
            ('[{"id":"x","host":"a","type":"utilization_pct","threshold_pct":101}]', "must not exceed 100"),
            ('[{"id":"x","host":"a","type":"utilization_pct","threshold_pct":50,"hysteresis_pct":51}]', "must not exceed threshold_pct"),
            ('[{"id":"x","host":"a","type":"daily_growth_gb","min_delta_gb":-1,"streak_days":1}]', "must not be negative"),
            ('[{"id":"x","host":"a","type":"days_to_full","lookback_days":1.5,"max_days_left":1}]', "positive integer"),
        ]
        for content, message in cases:
            path.write_text(content, encoding="utf-8")
            with self.subTest(content=content), self.assertRaisesRegex(InputError, message):
                load_rules(path)

