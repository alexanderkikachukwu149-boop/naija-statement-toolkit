"""Exact read-only financial insights and conservative recurrence, fictional only."""
import csv,tempfile,unittest,subprocess,sys
from pathlib import Path
from dataclasses import replace
from statement_toolkit import normalize,load_mapping,Transaction
from review_journal import ReviewSnapshot
from statement_insights import insights,export_report
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"examples/synthetic-insights.csv"
MAPPING=load_mapping(ROOT/"examples/synthetic-insights-mapping.json")
def snapshot(rows=None,recipe=None):
    return ReviewSnapshot.capture(SOURCE,normalize(SOURCE,"custom","iso",MAPPING) if rows is None else rows,None,recipe or {"profile":"custom","mapping":MAPPING})
def row(n,day,description="Fictional monthly service",debit=10000,credit=0,dup=False,currency="NGN"):
    return Transaction(n,day,description,f"REF-{n}",debit,credit,dup,currency=currency)
class InsightsTests(unittest.TestCase):
    def setUp(self):
        self.report=insights(snapshot());self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.folder=Path(self.temp.name)
    def test_exact_months_and_dual_sided_row(self):
        r=self.report
        self.assertEqual([(m.key,m.credits,m.debits,m.net,len(m.rows)) for m in r.months],
          [("2026-01",2000000,450000,1550000,4),("2026-02",2000000,300000,1700000,3),("2026-03",1950000,400000,1550000,4)])
        self.assertEqual((r.credits,r.debits),(5950000,1150000))
        self.assertEqual(sum(g.total for g in r.outflows),r.debits)
        self.assertEqual(len(r.repeats),1);self.assertEqual(r.repeats[0].description,"Fictional streaming")
        self.assertEqual((r.repeats[0].amount,len(r.repeats[0].rows),r.repeats[0].total),(100000,3,300000))
    def test_missing_months_are_not_zero_or_candidate(self):
        rows=[row(1,"2027-01-10"),row(2,"2027-03-10"),row(3,"2027-04-10")]
        r=insights(snapshot(rows))
        self.assertEqual([m.key for m in r.months],["2027-01","2027-03","2027-04"]);self.assertEqual(r.repeats,())
    def test_repeats_case_whitespace_and_exact_amount(self):
        rows=[row(1,"2027-01-10","  Fictional SERVICE "),row(2,"2027-02-10","fictional service"),row(3,"2027-03-11","Fictional  service")]
        r=insights(snapshot(rows));self.assertEqual(len(r.outflows),1);self.assertEqual(len(r.repeats),1)
        self.assertEqual(insights(snapshot([rows[0],replace(rows[1],debit=10001),rows[2]])).repeats,())
    def test_repeated_same_month_duplicate_and_dual_direction_withheld(self):
        rows=[row(1,"2027-01-10"),row(2,"2027-02-10"),row(3,"2027-03-10")]
        for subset in [rows+[row(4,"2027-02-15")],[rows[0],replace(rows[1],possible_duplicate=True),rows[2]],[rows[0],replace(rows[1],credit=50),rows[2]]]:
            result=insights(snapshot(subset));self.assertEqual(result.repeats,());self.assertEqual(result.debits,sum(x.debit for x in subset))
    def test_date_gap_breaks_candidate(self):
        self.assertEqual(insights(snapshot([row(1,"2027-01-01"),row(2,"2027-02-20"),row(3,"2027-03-20")])).repeats,())
    def test_group_and_currency_exact(self):
        r=insights(snapshot([row(1,"2027-01-01",debit=1234,currency="KWD")],{"group_scope":{"currency":"KWD"}}))
        self.assertEqual(r.scope,"selected_currency_group");dest=self.folder/"kwd.csv";export_report(r,"months",dest)
        with dest.open(newline="") as f:self.assertEqual(next(csv.DictReader(f))["money_out"],"1.234")
        with self.assertRaises(ValueError):snapshot([row(1,"2027-01-01",currency="USD"),row(2,"2027-02-01",currency="NGN")])
    def test_report_privacy_evidence_no_overwrite(self):
        target=self.folder/"months.csv";export_report(self.report,"months",target)
        self.assertNotIn("Fictional streaming",target.read_text());self.assertNotIn("INS-002",target.read_text())
        with self.assertRaises(FileExistsError):export_report(self.report,"months",target)
        out=self.folder/"outflows.csv";export_report(self.report,"outflows",out)
        with out.open(newline="") as f:self.assertEqual(len(list(csv.DictReader(f))),4)
        rec=self.folder/"recurring.csv";export_report(self.report,"repeats",rec)
        with rec.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual([r["reference"] for r in items],["INS-002","INS-006","INS-009"]);self.assertEqual(len(items),3)
        self.assertTrue(all("not confirmed subscription" in r["note"] for r in items))
        with self.assertRaises(ValueError):export_report(self.report,"months",SOURCE)
    def test_formula_escape_and_ocr_trace(self):
        rows=[row(i,day,"=1+1") for i,day in enumerate(["2027-01-10","2027-02-10","2027-03-10"],1)]
        rows=[replace(r,origin_page=1,origin_row=r.source_row,origin_method="ocr_reviewed") for r in rows]
        r=insights(snapshot(rows));p=self.folder/"repeat.csv";export_report(r,"repeats",p)
        with p.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual(items[0]["description"],"'=1+1");self.assertEqual(items[0]["origin_method"],"ocr_reviewed")
    def test_cli(self):
        out=self.folder/"months.csv";cmd=[sys.executable,str(ROOT/"naija.py"),"insights",str(SOURCE),"--profile","custom","--date-format","iso","--mapping",str(ROOT/"examples/synthetic-insights-mapping.json")]
        r=subprocess.run(cmd+[str(out)],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
        self.assertTrue(out.is_file());r=subprocess.run(cmd+[str(out)],capture_output=True,text=True);self.assertEqual(r.returncode,2)
    def test_scale_full_totals_and_no_false_candidates(self):
        rows=[row(n,"2027-01-01",debit=1) for n in range(1,5001)]
        r=insights(snapshot(rows));self.assertEqual(r.debits,5000);self.assertEqual(len(r.outflows[0].rows),5000);self.assertEqual(r.repeats,())
if __name__=="__main__":unittest.main()
