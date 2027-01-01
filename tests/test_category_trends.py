"""Observed period differences, source trace and immutable classification binding."""
import csv,json,tempfile,unittest,subprocess,sys
from pathlib import Path
from dataclasses import replace
from statement_toolkit import normalize,load_mapping
from review_journal import ReviewSnapshot
from statement_categories import CategorySession
from category_trends import category_trends,compare_months,export_trends,verify_current
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"examples/synthetic-insights.csv"
MAPPING=load_mapping(ROOT/"examples/synthetic-insights-mapping.json")
RULES=ROOT/"examples/synthetic-category-rules.json"
def session(rows=None,recipe=None):
    snap=ReviewSnapshot.capture(SOURCE,normalize(SOURCE,"custom","iso",MAPPING) if rows is None else rows,None,recipe or {"profile":"custom","mapping":MAPPING})
    s=CategorySession(snap);s.apply_rules(s.read_rules(RULES));return s
class TrendsTests(unittest.TestCase):
    def setUp(self):
        self.s=session();self.report=category_trends(self.s);self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.folder=Path(self.temp.name)
    def test_exact_monthly_including_uncategorized(self):
        periods=self.report.periods
        self.assertEqual([(m.month,m.rows,m.credits,m.debits) for m in periods],[("2026-01",4,2000000,450000),("2026-02",3,2000000,300000),("2026-03",4,1950000,400000)])
        self.assertEqual(sum(b.count for m in periods for b in m.groups),11)
        self.assertEqual(sum(b.debits for m in periods for b in m.groups),1150000)
        self.assertEqual(len([b for m in periods for b in m.groups if b.label is None]),3)
        self.assertEqual(periods[-1].last_date,"2026-03-24")
    def test_month_comparison_union_and_direction(self):
        c=compare_months(self.report,"2026-02","2026-03")
        values={i.label:i for i in c.changes}
        self.assertEqual(c.b.debits-c.a.debits,100000)
        self.assertEqual(c.b.credits-c.a.credits,-50000)
        self.assertEqual(values["Transfers"].debit_change,250000)
        self.assertEqual(values["Groceries"].debit_change,-200000)
        self.assertEqual(values["Subscriptions"].debit_change,0)
        self.assertEqual(values[None].credit_change,-50000)
        self.assertEqual(values["Transfers"].a.count,0)
        self.assertEqual(values["Transfers"].b.rows[0].reference,"INS-010")
        reverse=compare_months(self.report,"2026-03","2026-02")
        self.assertEqual({i.label:i.debit_change for i in reverse.changes},{k:-v.debit_change for k,v in values.items()})
    def test_missing_and_same_month_refused(self):
        for a,b in [("2026-01","2026-01"),("2026-02","2026-04"),("2026-01","")]:
            with self.assertRaises(ValueError):compare_months(self.report,a,b)
    def test_export_bound_to_labels_and_no_raw_descriptions(self):
        p=self.folder/"monthly.csv";export_trends(self.s,self.report,p)
        with p.open(newline="") as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),10);self.assertEqual(sum(int(r["row_count"]) for r in rows),11)
        raw=p.read_text();self.assertNotIn("Fictional streaming",raw);self.assertNotIn("INS-002",raw);self.assertIn("not proof of zero actual activity",raw)
        with self.assertRaises(FileExistsError):export_trends(self.s,self.report,p)
        c=compare_months(self.report,"2026-02","2026-03");target=self.folder/"change.csv";export_trends(self.s,self.report,target,c)
        with target.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual(len(items),4);self.assertTrue(all(r["classification_fingerprint"]==self.report.classification_fingerprint for r in items))
        self.s.set_override(3,"New label")
        with self.assertRaisesRegex(ValueError,"changed"):verify_current(self.s,self.report)
        fresh=category_trends(self.s);self.assertNotEqual(fresh.classification_fingerprint,self.report.classification_fingerprint)
        self.assertEqual(fresh.snapshot_fingerprint,self.report.snapshot_fingerprint)
    def test_currency_group_exact_and_formula_escape(self):
        rows=[replace(self.s.snapshot.rows[0],currency="KWD",credit=1234)]
        s=session(rows,{"group_scope":{"currency":"KWD"}});s.set_override(rows[0].source_row,"=1+1");r=category_trends(s)
        out=self.folder/"kwd.csv";export_trends(s,r,out)
        with out.open(newline="") as f:entry=next(csv.DictReader(f))
        self.assertEqual((entry["scope"],entry["money_in"],entry["category"]),("selected_currency_group","1.234","'=1+1"))
    def test_cli_reports_and_month_selection(self):
        cmd=[sys.executable,str(ROOT/"naija.py"),"categories",str(SOURCE),"--profile","custom","--date-format","iso","--mapping",str(ROOT/"examples/synthetic-insights-mapping.json"),"--rules",str(RULES)]
        p=self.folder/"monthly.csv";r=subprocess.run(cmd+[str(p),"--report","trends"],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
        p=self.folder/"compare.csv";r=subprocess.run(cmd+[str(p),"--report","compare","--month-a","2026-02","--month-b","2026-03"],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
        r=subprocess.run(cmd+["--report","compare","--month-a","2026-02","--month-b","2026-04","--preview"],capture_output=True,text=True);self.assertEqual(r.returncode,2)
if __name__=="__main__":unittest.main()
