"""Actual offline image-only OCR and explicit review, synthetic data only."""
import csv,json,tempfile,unittest,subprocess
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from ocr_pdf import available,read_scan,suggest_starts,select_table,read_pgm,parse_words
from pdf_import import read_page
from statement_toolkit import normalize,export,origin_location
from review_journal import ReviewSnapshot,Journal
from evidence_pack import export_pack,verify_pack
from statement_compare import Snapshot,compare,export_comparison
from match_suggestions import suggest,export_suggestions
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"examples/synthetic-scanned.pdf"
MAP=json.loads((ROOT/"examples/synthetic-ocr-mapping.json").read_text())
class ScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not available():raise unittest.SkipTest("optional OCR engine unavailable")
        cls.page=read_scan(SOURCE,1)
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)
    def table(self):return select_table(self.page,3,6,suggest_starts(self.page,3))
    def verified(self):
        rev=self.table()
        for i in range(len(rev.rows)):rev.confirm(i,True)
        rev.confirm_coverage(True);return rev
    def test_actual_image_only_review_and_exact_financial_values(self):
        with self.assertRaisesRegex(ValueError,"no extractable text"):read_page(SOURCE,1)
        r=self.table();self.assertEqual(r.headers,("Date","Description","Debit","Credit","Reference","Currency"))
        self.assertEqual([row[1] for row in r.rows],[("2027-01-01","Fictional deposit","","100.00","PDF-001","NGN"),("2027-01-02","Fictional purchase","12.34","","PDF-002","NGN"),("2027-01-03","Fictional refund","","5.00","PDF-003","NGN")])
        out=self.path/"reviewed.csv";before=SOURCE.read_bytes()
        with self.assertRaises(ValueError):r.export(out)
        for i in range(3):r.confirm(i,True)
        with self.assertRaises(ValueError):r.export(out)
        r.confirm_coverage(True)
        r.edit(0,3,"100.00");self.assertFalse(r.ready)
        r.confirm(0,True);self.assertFalse(r.ready);r.confirm_coverage(True)
        r.export(out);rows=normalize(out,"custom","iso",MAP)
        self.assertEqual(sum(x.credit-x.debit for x in rows),9266)
        self.assertEqual([(x.origin_page,x.origin_row,x.origin_method) for x in rows],[(1,4,"ocr_reviewed"),(1,5,"ocr_reviewed"),(1,6,"ocr_reviewed")])
        self.assertIn("OCR line 4",origin_location(rows[0]));self.assertEqual(before,SOURCE.read_bytes())
        with self.assertRaises(FileExistsError):r.export(out)
        report=self.path/"normalized.csv";export(rows,report)
        with report.open(newline="") as f:self.assertTrue(all(x["origin_kind"]=="pdf_ocr_reviewed_line" for x in csv.DictReader(f)))
    def test_provenance_cannot_be_ignored_and_markers_cannot_be_unknown(self):
        out=self.path/"reviewed.csv";self.verified().export(out)
        bad={k:v for k,v in MAP.items() if k!="origin_method"};bad["ignore"]=["__pdf_method"]
        with self.assertRaisesRegex(ValueError,"must be mapped"):normalize(out,"custom","iso",bad)
        changed=self.path/"changed.csv";changed.write_text(out.read_text().replace("ocr_reviewed","unreviewed"))
        with self.assertRaisesRegex(ValueError,"user-reviewed"):normalize(changed,"custom","iso",MAP)
    def test_source_change_refused(self):
        rev=self.verified();copy=self.path/"source.pdf";copy.write_bytes(SOURCE.read_bytes()+b"\n")
        rev.page=replace(rev.page,source=copy)
        with self.assertRaisesRegex(ValueError,"Source changed"):rev.export(self.path/"no.csv")
        self.assertFalse((self.path/"no.csv").exists())
    def test_journal_evidence_comparison_and_suggestions_keep_ocr(self):
        out=self.path/"reviewed.csv";self.verified().export(out);rows=normalize(out,"custom","iso",MAP)
        snap=ReviewSnapshot.capture(out,rows,None,{"profile":"custom","mapping":MAP});j=Journal(snap);j.record(rows[0].source_row,"reviewed","Fictional checked")
        path=self.path/"journal.json";j.save(path);self.assertEqual(Journal.load(snap,path).decisions,j.decisions)
        self.assertEqual(json.loads(path.read_text())["decisions"][0]["origin_method"],"ocr_reviewed")
        pack=self.path/"evidence.zip";export_pack(j,pack);self.assertEqual(verify_pack(pack)["source_row_count"],3)
        others=[replace(r,reference="OTHER"+r.reference,origin_method=None) for r in rows]
        a=Snapshot.from_rows(out,rows);b=Snapshot.from_rows(self.path/"other.csv",others)
        report=compare(a,b,confirmed=True);target=self.path/"compare.csv";export_comparison(report,target)
        with target.open(newline="") as f:self.assertTrue(any(x["a_original_pdf_method"]=="ocr_reviewed" for x in csv.DictReader(f)))
        dest=self.path/"suggest.csv";export_suggestions(suggest(report,0),dest)
        with dest.open(newline="") as f:self.assertTrue(any(x["original_pdf_method"]=="ocr_reviewed" for x in csv.DictReader(f)))
    def test_geometry_and_limits(self):
        with self.assertRaises(ValueError):select_table(self.page,3,6,(0,100))
        with self.assertRaises(ValueError):select_table(self.page,3,6,(900,10))
        with self.assertRaises(ValueError):read_pgm(b"P5\n2201 1\n255\n0")
        with self.assertRaises(ValueError):parse_words(b"invalid",10,10)
        with patch("ocr_pdf.available",return_value=False):
            with self.assertRaisesRegex(ValueError,"required"):read_scan(SOURCE,1)
    def test_unsafe_formula_text_escapes(self):
        r=self.verified();r.edit(0,1,"=1+1");r.confirm(0,True);r.confirm_coverage(True)
        p=self.path/"safe.csv";r.export(p)
        with p.open(newline="") as f:self.assertEqual(next(csv.DictReader(f))["Description"],"'=1+1")
if __name__=="__main__":unittest.main()
