import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path

from wallet_review import review_wallet, summarize_wallet, export_wallet, main, FIELDS

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"examples/synthetic-waas.csv"
HEADER="TransactionRef,Date,DebitAccount,CreditAccount,Amount,Status,Narration\n"

class WalletReviewTests(unittest.TestCase):
    def rows(self):
        return review_wallet(FIX,"DEMO-WALLET-A",True)

    def parse(self, body, account="DEMO-A", ngn=True):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"data.csv"
            path.write_text(HEADER+body,encoding="utf-8")
            return review_wallet(path,account,ngn)

    def test_every_fixture_row_retained_and_candidate_totals(self):
        rows=self.rows()
        self.assertEqual(len(rows),11)
        self.assertEqual(sum(r.included for r in rows),3)
        self.assertEqual(sum(r.debit for r in rows),12345)
        self.assertEqual(sum(r.credit for r in rows),102000)
        self.assertEqual(sum(r.credit-r.debit for r in rows),89655)
        self.assertEqual([r.source_row for r in rows],list(range(2,13)))
        self.assertEqual([r.review_status for r in rows],
            ["candidate_success","candidate_success","failed_transfer","unrelated_account","self_transfer","unknown_status",
             "repeated_reference","repeated_reference","reference_conflict","reference_conflict","candidate_success"])

    def test_both_account_perspectives(self):
        rows=review_wallet(FIX,"DEMO-WALLET-B",True)
        self.assertEqual(rows[0].direction,"outgoing")
        self.assertEqual(rows[0].debit,100000)
        self.assertEqual(rows[1].direction,"incoming")
        self.assertEqual(rows[1].credit,12345)
        self.assertFalse(rows[2].included)
        self.assertEqual(rows[3].direction,"outgoing")

    def test_account_identity_opaque_and_leading_zero(self):
        rows=self.parse("R,2027-01-01,00001,0001,1,SUCCESS,Fictional\n",account="0001")
        self.assertEqual(rows[0].direction,"incoming")
        self.assertEqual(rows[0].credit,100)

    def test_no_matching_account_warns(self):
        rows=review_wallet(FIX,"NOT-IN-FIXTURE",True)
        self.assertFalse(any(r.included for r in rows))
        self.assertIn("selected wallet did not match",summarize_wallet(rows))

    def test_ngn_requires_explicit_true(self):
        for confirmation in [False,None,1,"true"]:
            with self.subTest(confirmation=confirmation),self.assertRaises(ValueError):
                review_wallet(FIX,"DEMO-WALLET-A",confirmation)

    def test_failures_unknown_and_self_never_count(self):
        body=("R1,2027-01-01,DEMO-B,DEMO-A,1,FAILED,Fictional\n"
              "R2,2027-01-01,DEMO-A,DEMO-B,2,PENDING,Fictional\n"
              "R3,2027-01-01,DEMO-A,DEMO-A,3,SUCCESS,Fictional\n"
              "R4,2027-01-01,DEMO-A,DEMO-B,4,,Fictional\n")
        rows=self.parse(body)
        self.assertTrue(all(not r.included for r in rows))
        self.assertEqual(sum(r.debit+r.credit for r in rows),0)
        self.assertEqual(rows[-1].status,"")
        self.assertEqual(rows[-1].review_status,"unknown_status")

    def test_repeated_reference_group_withheld_in_full(self):
        line="R,2027-01-01,DEMO-B,DEMO-A,1,SUCCESS,Fictional\n"
        rows=self.parse(line+line)
        self.assertEqual([r.review_status for r in rows],["repeated_reference"]*2)
        self.assertEqual(sum(r.credit for r in rows),0)
        rows=self.parse(line+line.replace("SUCCESS","FAILED"))
        self.assertEqual([r.review_status for r in rows],["reference_conflict"]*2)
        self.assertEqual(sum(r.credit for r in rows),0)

    def test_same_amount_different_references_remain_distinct(self):
        rows=self.parse("R1,2027-01-01,DEMO-B,DEMO-A,1,SUCCESS,Fictional\n"
                        "R2,2027-01-01,DEMO-B,DEMO-A,1,SUCCESS,Fictional\n")
        self.assertEqual(sum(r.credit for r in rows),200)
        self.assertTrue(all(r.included for r in rows))

    def test_invalid_rows_fail_closed(self):
        for line in ["R,2027-02-30,DEMO-B,DEMO-A,1,SUCCESS,Fictional",
                     "R,2027-01-01,DEMO-B,DEMO-A,-1,SUCCESS,Fictional",
                     "R,2027-01-01,DEMO-B,DEMO-A,0,SUCCESS,Fictional",
                     "R,2027-01-01,DEMO-B,DEMO-A,1.001,SUCCESS,Fictional",
                     "R,2027-01-01,,DEMO-A,1,SUCCESS,Fictional",
                     ",2027-01-01,DEMO-B,DEMO-A,1,SUCCESS,Fictional",
                     "R,2027-01-01,DEMO-B,DEMO-A,1,SUCCESS",
                     "R,2027-01-01,DEMO-B,DEMO-A,1,SUCCESS,Fictional,extra"]:
            with self.subTest(line=line),self.assertRaises(ValueError):
                self.parse(line+"\n")

    def test_export_no_overwrite_no_account_columns_and_no_fake_zero(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"report.csv"
            export_wallet(self.rows(),out)
            raw=out.read_text()
            self.assertNotIn("DEMO-WALLET",raw)
            with out.open(newline="",encoding="utf-8") as f:
                reader=csv.DictReader(f); items=list(reader)
            self.assertEqual(reader.fieldnames,list(FIELDS))
            self.assertEqual(len(items),11)
            self.assertEqual(items[2]["source_amount_ngn"],"50.00")
            self.assertEqual(items[2]["candidate_debit_ngn"],"")
            self.assertEqual(items[0]["candidate_credit_ngn"],"1000.00")
            self.assertEqual(items[0]["candidate_debit_ngn"],"0.00")
            with self.assertRaises(FileExistsError):export_wallet(self.rows(),out)
            self.assertEqual(out.read_text(),raw)

    def test_formula_like_text_escape(self):
        rows=self.parse("=FAKE,2027-01-01,DEMO-B,DEMO-A,1,@BAD,=FICTIONAL\n")
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"report.csv";export_wallet(rows,out)
            with out.open(newline="",encoding="utf-8") as f:row=next(csv.DictReader(f))
            self.assertEqual(row["reference"],"'=FAKE")
            self.assertEqual(row["narration"],"'=FICTIONAL")
            self.assertEqual(row["source_status"],"'@BAD")

    def test_cli_synthetic_demo_is_restricted_and_no_write(self):
        original=FIX.read_bytes()
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(FIX),"--demo","--confirm-ngn","--preview"]),0)
        self.assertIn("896.55",output.getvalue())
        self.assertNotIn("DEMO-WALLET",output.getvalue())
        self.assertEqual(FIX.read_bytes(),original)
        with tempfile.TemporaryDirectory() as d:
            different=Path(d)/"not-bundled.csv";different.write_bytes(original)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main([str(different),"--demo","--confirm-ngn","--preview"]),1)

if __name__=="__main__":
    unittest.main()
