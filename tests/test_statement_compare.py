import csv
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from statement_toolkit import normalize, Transaction
from statement_compare import Snapshot,compare,filter_entries,export_comparison
ROOT=Path(__file__).resolve().parents[1]
def demo(side):
    source=ROOT/"examples"/f"synthetic-compare-{side}.csv"
    return Snapshot.from_rows(source,normalize(source,"split","dmy"))
class ComparisonTests(unittest.TestCase):
    def setUp(self):self.a,self.b=demo("a"),demo("b")
    def test_explicit_confirmation(self):
        with self.assertRaisesRegex(ValueError,"confirm"):compare(self.a,self.b)
    def test_demo_all_rows_accounted_once(self):
        r=compare(self.a,self.b,confirmed=True)
        self.assertEqual(dict(r.counts),{"aligned":1,"changed":1,"ambiguous":3,"only_a":1,"only_b":1,"no_reference":2})
        self.assertCountEqual([e.a for e in r.entries if e.a],self.a.rows)
        self.assertCountEqual([e.b for e in r.entries if e.b],self.b.rows)
        self.assertEqual(len(filter_entries(r,"review")),8)
        self.assertEqual(len(filter_entries(r,"all","demo-003")),3)
    def test_currency_mismatch(self):
        other=Snapshot.from_rows(self.b.source,[replace(x,currency="JPY") for x in self.b.rows])
        with self.assertRaisesRegex(ValueError,"currency"):compare(self.a,other,confirmed=True)
    def test_same_source(self):
        with self.assertRaisesRegex(ValueError,"different source"):compare(self.a,self.a,confirmed=True)
    def test_same_amount_not_pair(self):
        a=Snapshot.from_rows("fake-a.csv",[Transaction(2,"2027-01-01","demo","0001",123,0)])
        b=Snapshot.from_rows("fake-b.csv",[Transaction(2,"2027-01-01","demo","1",123,0)])
        self.assertEqual({e.status for e in compare(a,b,confirmed=True).entries},{"only_a","only_b"})
    def test_direction_and_date_changed(self):
        a=Snapshot.from_rows("fake-a.csv",[Transaction(2,"2027-01-01","demo","R",123,0)])
        b=Snapshot.from_rows("fake-b.csv",[Transaction(2,"2027-01-02","demo","R",0,123)])
        result=compare(a,b,confirmed=True).entries[0]
        self.assertEqual(result.status,"changed");self.assertIn("date, debit, credit",result.reason)
    def test_report_preserves_private_atomic_source_trace_and_escaping(self):
        a=Snapshot.from_rows("=fake-a.csv",[Transaction(2,"2027-01-01","demo","=1+1",123,0,origin_row=42)])
        b=Snapshot.from_rows("fake-b.csv",[Transaction(3,"2027-01-01","demo","=1+1",123,0)])
        r=compare(a,b,confirmed=True)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv";export_comparison(r,p)
            with p.open(newline="") as f:record=next(csv.DictReader(f))
            self.assertEqual(record["a_worksheet_row"],"42")
            self.assertEqual(record["a_reference"],"'=1+1")
            self.assertEqual(record["source_a"],"'=fake-a.csv")
            self.assertEqual(record["report_type"],"comparison_not_reconciliation")
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):export_comparison(r,p)
        with self.assertRaisesRegex(ValueError,"destination"):export_comparison(r,a.source)
    def test_balance_only_when_present(self):
        a=Snapshot.from_rows("a.csv",[Transaction(2,"2027-01-01","demo","R",0,100,reported_balance=100)])
        b=Snapshot.from_rows("b.csv",[Transaction(3,"2027-01-01","demo","R",0,100,reported_balance=101)])
        self.assertEqual(compare(a,b,confirmed=True).entries[0].status,"changed")
        b=Snapshot.from_rows("b.csv",[replace(b.rows[0],reported_balance=None)])
        self.assertEqual(compare(a,b,confirmed=True).entries[0].status,"aligned")
    def test_repeated_reference_on_one_side_never_pairs(self):
        a=Snapshot.from_rows("a.csv",[Transaction(i,"2027-01-01","demo","R",0,100) for i in [2,3]])
        b=Snapshot.from_rows("b.csv",[Transaction(2,"2027-01-01","demo","R",0,100)])
        self.assertEqual(compare(a,b,confirmed=True).counts["ambiguous"],3)
    def test_duplicate_source_row_refused(self):
        with self.assertRaisesRegex(ValueError,"unique"):Snapshot.from_rows("a.csv",[self.a.rows[0]]*2)
if __name__=="__main__":unittest.main()
