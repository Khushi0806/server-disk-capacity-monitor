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

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(InputError, "duplicate"):
            load_records(self.csv("date,host,used_gb,total_gb,inode_pct\n2026-01-01,a,1,10,10\n2026-01-01,a,2,10,20\n"))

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

