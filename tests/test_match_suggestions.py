import csv,tempfile,unittest
from pathlib import Path
from statement_toolkit import normalize,Transaction
from statement_compare import Snapshot,compare
from match_suggestions import suggest,filter_suggestions,export_suggestions
ROOT=Path(__file__).resolve().parents[1]
def demo():
    paths=[ROOT/"examples"/f"synthetic-suggest-{side}.csv" for side in ("a","b")]
    return compare(*(Snapshot.from_rows(p,normalize(p,"split","dmy")) for p in paths),confirmed=True)

class SuggestionTests(unittest.TestCase):
    def test_demo_mutual_and_ambiguous(self):
        report=demo();original=report.entries;result=suggest(report,1)
        self.assertEqual(dict(result.counts),{"candidate":2,"ambiguous":3,"none":2,"withheld":3})
        self.assertEqual(report.entries,original)
        self.assertEqual(len(result.results),10)
        a=next(x for x in result.results if x.side=="a" and x.row.source_row==4)
        self.assertEqual(a.status,"ambiguous");self.assertIn("2 possible counterparts",a.reason)
    def test_zero_window_specific(self):
        self.assertEqual(suggest(demo(),0).counts["candidate"],0)
        self.assertEqual(suggest(demo(),1).counts["candidate"],2)
    def test_bad_window(self):
        for days in (True,-1,8,1.5):
            with self.assertRaises(ValueError):suggest(demo(),days)
    def test_exact_pairs_never_reconsidered(self):
        report=demo();result=suggest(report,7)
        self.assertFalse(any(x.row.reference=="REF-EXACT" for x in result.results))
    def test_debit_credit_not_merely_net(self):
        a=Snapshot.from_rows("fake-a.csv",[Transaction(2,"2027-01-01","fiction","A",10,20)])
        b=Snapshot.from_rows("fake-b.csv",[Transaction(2,"2027-01-01","fiction","B",0,10)])
        r=suggest(compare(a,b,confirmed=True),0);self.assertEqual(r.counts["none"],2)
    def test_source_duplicate_flag_withheld(self):
        a=Snapshot.from_rows("a.csv",[Transaction(2,"2027-01-01","fiction","A",10,0,possible_duplicate=True)])
        b=Snapshot.from_rows("b.csv",[Transaction(2,"2027-01-01","fiction","B",10,0)])
        r=suggest(compare(a,b,confirmed=True),0);self.assertEqual(r.counts["withheld"],1);self.assertEqual(r.counts["none"],1)
    def test_bounded_examples_many_repeated_amounts(self):
        a=Snapshot.from_rows("a.csv",[Transaction(i+2,"2027-01-01","fiction",f"A-{i}",10,0) for i in range(2000)])
        b=Snapshot.from_rows("b.csv",[Transaction(i+2,"2027-01-01","fiction",f"B-{i}",10,0) for i in range(2000)])
        r=suggest(compare(a,b,confirmed=True),0)
        self.assertEqual(r.counts["ambiguous"],4000)
        self.assertTrue(all(x.count==2000 and len(x.examples)==3 for x in r.results))
    def test_export_is_complete_and_private(self):
        r=suggest(demo(),1)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"out.csv";export_suggestions(r,p)
            with p.open(newline="") as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),10);self.assertEqual(p.stat().st_mode&0o777,0o600)
            self.assertTrue(all(row["report_type"]=="unresolved_suggestions_not_matches" for row in rows))
            self.assertEqual(len(filter_suggestions(r,"candidate")),2)
            with self.assertRaises(FileExistsError):export_suggestions(r,p)
        with self.assertRaisesRegex(ValueError,"destination"):export_suggestions(r,r.report.a.source)
if __name__=="__main__":unittest.main()
