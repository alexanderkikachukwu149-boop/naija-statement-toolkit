"""Synthetic scoped OFX comparisons: no global FITID assumption."""
import csv,json,tempfile,unittest
from pathlib import Path
from ofx_import import read_ofx,metadata
from statement_compare import Snapshot,compare,scope_status,export_comparison
from match_suggestions import suggest,export_suggestions
from review_journal import ReviewSnapshot,Journal
from evidence_pack import export_pack
ROOT=Path(__file__).resolve().parents[1]
BASE=(ROOT/"examples/synthetic-bank.ofx").read_bytes()
class ScopeTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);self.d=Path(self.dir.name)
    def snap(self,name,data):
        p=self.d/name;p.write_bytes(data);return Snapshot.from_ofx(p)
    def test_same_account_fields_agree_changed_amount(self):
        a=self.snap("a.ofx",BASE);b=self.snap("b.ofx",BASE.replace(b"<TRNAMT>500.00",b"<TRNAMT>490.00"))
        self.assertEqual(scope_status(a,b),"source_metadata_agrees")
        with self.assertRaisesRegex(ValueError,"confirm"):compare(a,b)
        report=compare(a,b,confirmed=True)
        self.assertEqual(report.account_scope_status,"source_metadata_agrees")
        self.assertEqual(report.counts["changed"],1)
        self.assertIn("credit",report.entries[0].reason)
        self.assertEqual(sum(e.a is not None for e in report.entries),3)
        self.assertEqual(sum(e.b is not None for e in report.entries),3)
    def test_cross_account_and_institution_refused(self):
        a=self.snap("a.ofx",BASE)
        for name,raw in [("b.ofx",BASE.replace(b"FICTIONAL-ACCOUNT-DO-NOT-EXPORT",b"OTHER-ACCOUNT")),
                         ("c.ofx",BASE.replace(b"DEMO-FI",b"OTHER-FI")),
                         ("d.ofx",BASE.replace(b"<ACCTTYPE>CHECKING",b"<ACCTTYPE>SAVINGS")),
                         ("e.ofx",BASE.replace(b"<ACCTID>FICTIONAL",b"<BRANCHID>BRANCH1</BRANCHID><ACCTID>FICTIONAL"))]:
            b=self.snap(name,raw);self.assertEqual(scope_status(a,b),"source_metadata_differs")
            with self.assertRaisesRegex(ValueError,"metadata differs"):compare(a,b,confirmed=True)
    def test_missing_scope_disclosed_and_confirmation_required(self):
        a=self.snap("a.ofx",BASE);b=self.snap("b.ofx",BASE.replace(b"<BANKID>DEMO-FI</BANKID>",b""))
        self.assertEqual(scope_status(a,b),"user_confirmation_only")
        with self.assertRaisesRegex(ValueError,"confirm"):compare(a,b)
        self.assertEqual(compare(a,b,confirmed=True).account_scope_status,"user_confirmation_only")
    def test_tokens_and_account_fields_never_in_output(self):
        a=self.snap("a.ofx",BASE);b=self.snap("b.ofx",BASE)
        report=compare(a,b,confirmed=True)
        for name,creator in [("compare.csv",lambda p:export_comparison(report,p)),("suggest.csv",lambda p:export_suggestions(suggest(report,1),p))]:
            p=self.d/name;creator(p);raw=p.read_text()
            self.assertNotIn(a._account_scope.hex(),raw);self.assertNotIn("FICTIONAL-ACCOUNT",raw)
            self.assertIn("account_scope_status",raw)
            with p.open(newline="") as f:rows=list(csv.DictReader(f))
            self.assertTrue(all(r["account_scope_status"]=="source_metadata_agrees" for r in rows))
        r=read_ofx(a.source);m=metadata(r)
        self.assertNotIn(r.account_scope.hex(),json.dumps(m));self.assertNotIn("FICTIONAL-ACCOUNT",repr(r))
        journal=Journal(ReviewSnapshot.capture(a.source,r.rows,None,{"profile":"ofx","ofx_metadata":m}))
        p=self.d/"journal.json";journal.save(p);self.assertNotIn(r.account_scope.hex(),p.read_text())
        zip_path=self.d/"evidence.zip";export_pack(journal,zip_path)
        import zipfile
        with zipfile.ZipFile(zip_path) as z:
            for name in z.namelist():self.assertNotIn(r.account_scope.hex().encode(),z.read(name))
if __name__=="__main__":unittest.main()
