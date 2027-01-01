"""User labels are exact, source-bound annotations; no financial changes."""
import csv,json,tempfile,unittest,subprocess,sys
from pathlib import Path
from dataclasses import replace
from statement_toolkit import normalize,load_mapping,Transaction
from review_journal import ReviewSnapshot
from statement_categories import CategorySession,rule_key
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"examples/synthetic-insights.csv"
MAPPING=load_mapping(ROOT/"examples/synthetic-insights-mapping.json")
def snapshot(rows=None,recipe=None):
    return ReviewSnapshot.capture(SOURCE,normalize(SOURCE,"custom","iso",MAPPING) if rows is None else rows,None,recipe or {"profile":"custom","mapping":MAPPING})
class CategoryTests(unittest.TestCase):
    def setUp(self):
        self.snap=snapshot();self.s=CategorySession(self.snap);self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.folder=Path(self.temp.name)
    def test_preview_rule_manual_priority_and_exact_unchanged_values(self):
        before=self.snap.rows;rule,count,overrides=self.s.preview_rule(3,"Subscriptions")
        self.assertEqual((count,overrides),(3,0));self.assertEqual(self.s.rules,{})
        self.assertEqual(self.s.add_rule(3,"Subscriptions"),(3,0))
        self.assertEqual([i for i in self.s.rows if self.s.assignment(i).label=="Subscriptions"],[3,7,10])
        self.s.set_override(3,"Entertainment");self.s.set_override(7,None)
        self.assertEqual(self.s.assignment(3).method,"manual_override")
        self.assertEqual(self.s.assignment(7).method,"manual_uncategorized");self.assertIsNone(self.s.assignment(7).label)
        self.assertEqual(self.s.assignment(10).method,"user_rule")
        groups=self.s.totals();self.assertEqual(sum(x.debits for x in groups),1150000);self.assertEqual(sum(x.credits for x in groups),5950000);self.assertEqual(sum(len(x.rows) for x in groups),11)
        self.assertEqual(before,self.snap.rows);self.s.clear_override(7);self.assertEqual(self.s.assignment(7).label,"Subscriptions")
    def test_rule_conflict_refused_and_remove_only_rule(self):
        self.s.add_rule(3,"Subscriptions");self.s.set_override(3,"Entertainment")
        with self.assertRaisesRegex(ValueError,"conflicting"):self.s.add_rule(7,"Other")
        self.s.remove_rule(rule_key(self.s.row(7)))
        self.assertEqual(self.s.assignment(3).label,"Entertainment");self.assertIsNone(self.s.assignment(7).label)
    def test_rules_currency_and_direction_distinct(self):
        rows=[Transaction(1,"2026-01-01","Same", "A",100,0,currency="NGN"),
              Transaction(2,"2026-01-02","same", "B",0,100,currency="NGN"),
              Transaction(3,"2026-01-03","SAME", "C",100,100,currency="NGN")]
        s=CategorySession(snapshot(rows));self.assertEqual(s.add_rule(1,"Debit label"),(1,0))
        self.assertIsNone(s.assignment(2).label);self.assertIsNone(s.assignment(3).label)
        p=self.folder/"rules.json";s.save_rules(p)
        other=CategorySession(snapshot([replace(r,currency="USD") for r in rows]));other.apply_rules(other.read_rules(p));self.assertTrue(all(other.assignment(i).label is None for i in other.rows))
    def test_template_no_overrides_and_explicit_apply(self):
        self.s.add_rule(3,"Subscriptions");self.s.set_override(7,"Manual")
        target=self.folder/"rules.json";self.s.save_rules(target);doc=json.loads(target.read_text())
        self.assertNotIn("overrides",doc);self.assertNotIn("snapshot_fingerprint",doc)
        new=CategorySession(self.snap);new.set_override(10,"Keep")
        rules=new.read_rules(target);self.assertIsNone(new.assignment(3).label)
        new.apply_rules(rules);self.assertEqual(new.assignment(3).label,"Subscriptions");self.assertEqual(new.assignment(10).label,"Keep")
        with self.assertRaises(FileExistsError):self.s.save_rules(target)
    def test_save_restore_exact_snapshot_with_manual_null(self):
        self.s.add_rule(3,"Subscriptions");self.s.set_override(7,None)
        target=self.folder/"session.json";self.s.save(target)
        self.assertFalse(self.s.dirty);new=CategorySession.load(self.snap,target)
        self.assertEqual(new.document(),self.s.document());self.assertEqual(new.assignment(7).method,"manual_uncategorized")
        alt=snapshot([replace(self.snap.rows[0],credit=1),*self.snap.rows[1:]])
        with self.assertRaisesRegex(ValueError,"exact statement snapshot"):CategorySession.load(alt,target)
        doc=json.loads(target.read_text());doc["overrides"].append({"source_row":9999,"label":"Invalid"})
        bad=self.folder/"bad.json";bad.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):CategorySession.load(self.snap,bad)
    def test_exports_safe_include_all_rows_and_provenance(self):
        self.s.add_rule(3,"=1+1");self.s.set_override(7,"Manual")
        summary=self.folder/"summary.csv";self.s.export("summary",summary)
        with summary.open(newline="") as f:groups=list(csv.DictReader(f))
        self.assertEqual(sum(int(g["row_count"]) for g in groups),11)
        self.assertIn("'=1+1",{g["category"] for g in groups});self.assertIn("Uncategorized",{g["category"] for g in groups})
        rows=self.folder/"rows.csv";self.s.export("labels",rows)
        with rows.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual(len(items),11);self.assertEqual(items[1]["category"],"'=1+1")
        self.assertNotIn("INS-002",rows.read_text());self.assertNotIn("Fictional streaming",rows.read_text())
        with self.assertRaises(FileExistsError):self.s.export("labels",rows)
        with self.assertRaises(ValueError):self.s.export("labels",SOURCE)
    def test_source_provenance_and_scope(self):
        rows=[replace(self.snap.rows[0],origin_page=2,origin_row=7,origin_method="ocr_reviewed")]
        s=CategorySession(snapshot(rows,{"group_scope":{"currency":"NGN"}}))
        p=self.folder/"trace.csv";s.export("labels",p)
        with p.open(newline="") as f:r=next(csv.DictReader(f))
        self.assertEqual((r["scope"],r["origin_page"],r["origin_line_or_sheet_row"],r["origin_method"]),("selected_currency_group","2","7","ocr_reviewed"))
    def test_bad_rule_and_invalid_label_refused(self):
        for bad in ["","Uncategorized","x"*49,"bad\nlabel"]:
            with self.assertRaises(ValueError):self.s.set_override(3,bad)
        with self.assertRaises(ValueError):self.s.set_override(9999,"Label")
        template=self.folder/"bad.json";template.write_text('{"version":1,"kind":"naija_category_rules","rules":[{"currency":"NGN","direction":"out","description_key":"x","label":"A"},{"currency":"NGN","direction":"out","description_key":"x","label":"B"}]}')
        with self.assertRaisesRegex(ValueError,"Duplicate"):self.s.read_rules(template)
    def test_cli_template_and_session(self):
        cmd=[sys.executable,str(ROOT/"naija.py"),"categories",str(SOURCE),"--profile","custom","--date-format","iso","--mapping",str(ROOT/"examples/synthetic-insights-mapping.json")]
        rules=ROOT/"examples/synthetic-category-rules.json";target=self.folder/"session.json"
        result=subprocess.run(cmd+[str(target),"--rules",str(rules),"--report","session"],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        dest=self.folder/"summary.csv";result=subprocess.run(cmd+[str(dest),"--session",str(target)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        with dest.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual(sum(int(x["row_count"]) for x in items),11);self.assertIn("Subscriptions",{x["category"] for x in items})
if __name__=="__main__":unittest.main()
