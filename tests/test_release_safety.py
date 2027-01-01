import csv
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from statement_toolkit import exclusive_csv,normalize
from wallet_review import review_wallet

ROOT=Path(__file__).resolve().parents[1]

class ReleaseSafetyTests(unittest.TestCase):
    def test_atomic_complete_private_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv"
            with exclusive_csv(p) as f:
                csv.writer(f).writerow(["fictional","value"])
                self.assertFalse(p.exists())
            self.assertEqual(p.read_text(),"fictional,value\n")
            self.assertEqual(list(Path(d).iterdir()),[p])
            if os.name=="posix":self.assertEqual(p.stat().st_mode&0o777,0o600)

    def test_failed_write_never_creates_destination(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv"
            with self.assertRaises(RuntimeError):
                with exclusive_csv(p) as f:
                    f.write("not complete")
                    raise RuntimeError("synthetic failure")
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_concurrent_destination_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv"
            with self.assertRaises(FileExistsError):
                with exclusive_csv(p) as f:
                    f.write("new report")
                    p.write_text("existing report")
            self.assertEqual(p.read_text(),"existing report")
            self.assertEqual(list(Path(d).iterdir()),[p])

    def test_existing_symlink_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"original.csv";target.write_text("original")
            output=Path(d)/"link.csv"
            try:output.symlink_to(target)
            except (OSError,NotImplementedError):self.skipTest("symlinks unavailable")
            with self.assertRaises(FileExistsError):
                with exclusive_csv(output) as f:f.write("invalid")
            self.assertEqual(target.read_text(),"original")

    def test_fixed_and_custom_row_limits(self):
        with patch("statement_toolkit.MAX_TRANSACTIONS",2):
            with self.assertRaisesRegex(ValueError,"row limit"):
                normalize(ROOT/"examples/synthetic-split.csv","split","dmy")
            m={"date":"Booking day","description":"Details","credit":"Money In","debit":"Money Out","balance":"Running balance","reference":"Txn ID","currency":"Currency","ignore":["Internal note"]}
            with self.assertRaisesRegex(ValueError,"row limit"):
                normalize(ROOT/"examples/synthetic-custom.csv","custom","dmy",m)

    def test_wallet_row_limit(self):
        with patch("wallet_review.MAX_TRANSACTIONS",2):
            with self.assertRaisesRegex(ValueError,"row limit"):
                review_wallet(ROOT/"examples/synthetic-waas.csv","DEMO-WALLET-A",True)

if __name__=="__main__":unittest.main()
