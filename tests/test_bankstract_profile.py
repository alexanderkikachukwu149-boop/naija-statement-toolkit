import csv
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from statement_toolkit import (normalize, export, check_balances, summarize,
                               parse_timestamp, main, FIELDS, EXTENDED_FIELDS)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples/synthetic-bankstract.csv"
HEADERS = "date,narration,debit,credit,balance,reference,currency,has_time\n"

class ExtendedProfileTests(unittest.TestCase):
    def fixture(self):
        return normalize(FIXTURE, "bankstract", "iso")

    def parse(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "synthetic.csv"
            p.write_text(HEADERS + text, encoding="utf-8")
            return normalize(p, "bankstract", "iso")

    def test_fixture_exact_money_and_fields(self):
        rows = self.fixture()
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum(r.debit for r in rows), 352050)
        self.assertEqual(sum(r.credit for r in rows), 1010001)
        self.assertEqual(sum(r.credit-r.debit for r in rows), 657951)
        self.assertEqual((rows[1].debit, rows[1].credit), (250050, 10000))
        self.assertEqual(rows[1].reported_balance, 759950)
        self.assertEqual(rows[1].time, "09:01:02")
        self.assertIsNone(rows[0].time)
        self.assertFalse(rows[0].has_time)
        self.assertTrue(rows[-1].has_time)
        self.assertIsNone(rows[-1].reported_balance)
        self.assertFalse(any(r.possible_duplicate for r in rows))

    def test_duplicate_same_reference_and_balance_preserved(self):
        line = "2027-01-01T00:00:00,Fictional,5,0,20,DEMO,NGN,false\n"
        rows = self.parse(line + line)
        self.assertEqual(len(rows), 2)
        self.assertEqual([r.possible_duplicate for r in rows], [False, True])
        different = self.parse(line + line.replace(",DEMO,", ",OTHER,"))
        self.assertFalse(different[1].possible_duplicate)
        different_balance = self.parse(line + line.replace(",20,", ",15,"))
        self.assertFalse(different_balance[1].possible_duplicate)

    def test_oldest_first_balance_mismatch_and_missing(self):
        rows = self.fixture()
        checks = check_balances(rows, "oldest-first")
        self.assertEqual([checks[r.source_row].status for r in rows],
                         ["no_previous", "match", "match", "match", "mismatch", "missing_balance"])
        self.assertEqual(checks[rows[4].source_row].difference, 1)
        self.assertIn("3 match, 1 mismatch, 2 not checkable", summarize(rows, checks))

    def test_newest_first_checks_same_chronological_pairs(self):
        rows = self.fixture()
        self.assertEqual(check_balances(rows, "oldest-first"),
                         check_balances(list(reversed(rows)), "newest-first"))

    def test_declared_order_conflict_blocks_check(self):
        rows = self.fixture()
        with self.assertRaisesRegex(ValueError, "contradict"):
            check_balances(rows, "newest-first")
        same_day = self.parse(
            "2027-01-01T10:00:00,A,1,0,5,A,NGN,true\n"
            "2027-01-01T09:00:00,B,1,0,4,B,NGN,true\n")
        with self.assertRaisesRegex(ValueError, "contradict"):
            check_balances(same_day, "oldest-first")

    def test_missing_balance_does_not_bridge_gap(self):
        rows = self.parse(
            "2027-01-01T00:00:00,A,0,5,5,A,NGN,false\n"
            "2027-01-02T00:00:00,B,1,0,,B,NGN,false\n"
            "2027-01-03T00:00:00,C,1,0,3,C,NGN,false\n"
            "2027-01-04T00:00:00,D,1,0,2,D,NGN,false\n")
        checks = check_balances(rows, "oldest-first")
        self.assertEqual([checks[r.source_row].status for r in rows],
                         ["no_previous", "missing_balance", "missing_previous", "match"])

    def test_negative_reported_balance_is_valid(self):
        rows = self.parse("2027-01-01 00:00:00,A,1,0,-0.01,A,NGN,false\n")
        self.assertEqual(rows[0].reported_balance, -1)

    def test_timestamp_and_currency_validation(self):
        self.assertEqual(parse_timestamp("2027-01-01 00:00:00", "TRUE"),
                         ("2027-01-01", "00:00:00", True))
        for stamp, flag in [("2027-01-01T25:00:00", "true"),
                            ("2027-01-01T10:00:00", "false"),
                            ("2027-01-01T00:00:00", "unknown"),
                            ("2027-02-29T00:00:00", "true"),
                            ("2027-01-01", "false")]:
            with self.subTest(stamp=stamp, flag=flag), self.assertRaises(ValueError):
                parse_timestamp(stamp, flag)
        for currency in ("USD", "", "EUR"):
            with self.subTest(currency=currency), self.assertRaisesRegex(ValueError, "NGN"):
                self.parse(f"2027-01-01T00:00:00,A,0,1,1,A,{currency},false\n")
        with self.assertRaises(ValueError):
            normalize(FIXTURE, "bankstract", "dmy")

    def test_invalid_money_rejected(self):
        for debit, credit, balance in [("-1", "2", "2"), ("0", "0", "0"),
                                      ("1", "2", "NaN"), ("1.001", "0", "1")]:
            with self.subTest(debit=debit, credit=credit, balance=balance), self.assertRaises(ValueError):
                self.parse(f"2027-01-01T00:00:00,A,{debit},{credit},{balance},A,NGN,false\n")

    def test_checks_not_automatic(self):
        rows = self.fixture()
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/"result.csv"
            export(rows, dest)
            with dest.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, FIELDS + EXTENDED_FIELDS)
                exported = list(reader)
            self.assertEqual(exported[0]["time"], "")
            self.assertEqual(exported[0]["has_time"], "false")
            self.assertEqual(exported[1]["time"], "09:01:02")
            self.assertEqual(exported[4]["reported_balance_ngn"], "6599.52")
            self.assertEqual(exported[-1]["reported_balance_ngn"], "")
            self.assertTrue(all(r["balance_status"] == "not_requested" for r in exported))
            with self.assertRaises(FileExistsError):
                export(rows, dest)

    def test_checked_export_actual_difference(self):
        rows = self.fixture()
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/"result.csv"
            export(rows, dest, check_balances(rows,"oldest-first"))
            with dest.open(newline="", encoding="utf-8") as f:
                exported = list(csv.DictReader(f))
            self.assertEqual(exported[4]["balance_status"], "mismatch")
            self.assertEqual(exported[4]["balance_difference_ngn"], "0.01")
            self.assertEqual(exported[1]["balance_difference_ngn"], "0.00")
            self.assertEqual(exported[0]["balance_difference_ngn"], "")
            self.assertEqual(len(exported), len(rows))

    def test_legacy_output_schema_unchanged(self):
        rows = normalize(ROOT/"examples/synthetic-split.csv", "split", "dmy")
        with self.assertRaisesRegex(ValueError, "bankstract"):
            check_balances(rows, "oldest-first")
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/"legacy.csv"
            export(rows, dest)
            with dest.open(newline="", encoding="utf-8") as f:
                self.assertEqual(next(csv.reader(f)), FIELDS)

    def test_cli_preview_no_file_write_and_warning(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"synthetic.csv"
            p.write_bytes(FIXTURE.read_bytes())
            before = p.read_bytes()
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = main([str(p), "--profile", "bankstract", "--date-format", "iso",
                           "--preview", "--balance-order", "oldest-first"])
            self.assertEqual(rc, 0)
            self.assertIn("6579.51", out.getvalue())
            self.assertIn("Warning:", err.getvalue())
            self.assertEqual(p.read_bytes(), before)
            self.assertEqual(list(Path(d).iterdir()), [p])

    def test_cli_rejects_conflicting_preview_and_output(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/"result.csv"
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
                main([str(FIXTURE),str(dest),"--profile","bankstract","--date-format","iso","--preview"])
            self.assertEqual(caught.exception.code, 2)
            self.assertFalse(dest.exists())

if __name__ == "__main__":
    unittest.main()
