import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from statement_toolkit import normalize,check_balances,summary_report
from review_journal import Journal,ReviewSnapshot,MAX_NOTE
ROOT=Path(__file__).resolve().parents[1]
def snapshot(rows=None,recipe=None,checks=None):
    p=ROOT/"examples/synthetic-bankstract.csv"
    r=normalize(p,"bankstract","iso") if rows is None else rows
    c=check_balances(r,"oldest-first") if checks is None else checks
    return ReviewSnapshot.capture(p,r,c,recipe or {"profile":"bankstract","date":"iso","balance_order":"oldest-first"})
class JournalTests(unittest.TestCase):
    def setUp(self):self.snap=snapshot();self.j=Journal(self.snap)
    def test_review_does_not_mutate_financial_evidence(self):
        original=summary_report(self.snap.rows,dict(self.snap.checks))
        line=self.snap.rows[0].source_row;self.j.record(line,"reviewed","Fictional check")
        self.assertEqual(self.j.summary()["reviewed"],1)
        self.assertEqual(summary_report(self.snap.rows,dict(self.snap.checks)),original)
    def test_flagged_remains_flagged_after_review(self):
        self.assertTrue(self.j.flagged)
        line=next(iter(self.j.flagged));self.j.record(line,"reviewed")
        self.assertIn(line,{r.source_row for r in self.j.filter("flagged")})
        self.assertEqual(self.j.summary()["flagged_reviewed"],1)
    def test_notes_and_reset(self):
        line=self.snap.rows[0].source_row
        self.j.record(line,"follow_up","Check with fictional merchant")
        self.assertEqual(self.j.filter("follow_up","fictional")[0].source_row,line)
        self.j.record(line,"unreviewed","");self.assertEqual(len(self.j.decisions),0)
        self.assertEqual(self.j.summary()["unreviewed"],len(self.snap.rows))
    def test_invalid_row_status_note(self):
        line=self.snap.rows[0].source_row
        for args in [(True,"reviewed",""),(999,"reviewed",""),(line,"verified",""),(line,"reviewed","x"*(MAX_NOTE+1)),(line,"reviewed","\0")]:
            with self.assertRaises(ValueError):self.j.record(*args)
        self.assertEqual(self.j.decisions,{})
    def test_fingerprint_stable_but_recipe_order_or_rows_change(self):
        self.assertEqual(snapshot().fingerprint,self.snap.fingerprint)
        changed=[replace(self.snap.rows[0],description="Changed fictional description"),*self.snap.rows[1:]]
        self.assertNotEqual(snapshot(changed).fingerprint,self.snap.fingerprint)
        self.assertNotEqual(snapshot(recipe={"profile":"other"}).fingerprint,self.snap.fingerprint)
        reverse=list(reversed(self.snap.rows))
        other=ReviewSnapshot.capture(self.snap.source,reverse,dict(self.snap.checks),json.loads(self.snap.recipe_json))
        self.assertNotEqual(other.fingerprint,self.snap.fingerprint)
    def test_roundtrip_and_source_unchanged_no_overwrite(self):
        original=self.snap.source.read_bytes()
        line=self.snap.rows[0].source_row;self.j.record(line,"reviewed","Sample note")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"journal.json";self.j.save(p)
            document=json.loads(p.read_text())
            self.assertNotIn("rows",document);self.assertNotIn("source",document)
            self.assertEqual(Journal.load(self.snap,p).decisions,self.j.decisions)
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):self.j.save(p)
        self.assertEqual(self.snap.source.read_bytes(),original)
    def test_mismatch_and_tampered_data(self):
        line=self.snap.rows[0].source_row;self.j.record(line,"follow_up","Sample")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"journal.json";self.j.save(p)
            changed=snapshot(recipe={"profile":"other"})
            with self.assertRaisesRegex(ValueError,"does not match"):Journal.load(changed,p)
            doc=json.loads(p.read_text());doc["decisions"].append(doc["decisions"][0]);p.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"repeated"):Journal.load(self.snap,p)
            doc["decisions"].pop();doc["decisions"][0]["origin_row"]=999;p.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"provenance"):Journal.load(self.snap,p)
    def test_duplicate_json_key_and_wrong_version(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json";p.write_text('{"journal_version":1,"journal_version":1}')
            with self.assertRaisesRegex(ValueError,"duplicate"):Journal.load(self.snap,p)
            doc=self.j.document();doc["journal_version"]=True;p.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,"version"):Journal.load(self.snap,p)
    def test_incomplete_balance_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError,"exact rows"):ReviewSnapshot.capture(self.snap.source,self.snap.rows,{},json.loads(self.snap.recipe_json))
if __name__=="__main__":unittest.main()
