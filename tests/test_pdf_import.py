"""Synthetic restricted PDF extraction and trace regression; optional installed sandbox."""
import csv,json,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
from pdf_import import read_page,suggest_starts,extract_table,export_table,extractor_available,PdfPage
from statement_toolkit import normalize,origin_location,export,export_issues
from review_journal import ReviewSnapshot,Journal
from evidence_pack import export_pack,verify_pack
from pdf_fixture import make_pdf
ROOT=Path(__file__).resolve().parents[1]
PDF=ROOT/"examples/synthetic-statement.pdf"
MAPPING={"date":"Date","description":"Description","debit":"Debit","credit":"Credit","reference":"Reference","currency":"Currency","statement_currency":"NGN","origin_page":"__pdf_page","origin_row":"__pdf_line","date_format":"iso","ignore":[]}
class PdfTests(unittest.TestCase):
    def setUp(self):self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);self.d=Path(self.dir.name)
    def sample(self):
        if not extractor_available():self.skipTest("installed sandbox/extractor unavailable")
        page=read_page(PDF,1);return extract_table(page,3,6,suggest_starts(page,3))
    def test_actual_sandbox_extraction_normalized_trace(self):
        original=PDF.read_bytes();table=self.sample();dest=self.d/"out.csv";export_table(table,dest)
        rows=normalize(dest,"custom","iso",MAPPING)
        self.assertEqual(len(rows),3);self.assertEqual(sum(r.credit-r.debit for r in rows),9266)
        self.assertEqual([(r.origin_page,r.origin_row) for r in rows],[(1,4),(1,5),(1,6)])
        self.assertIn("PDF page 1, extracted line 4",origin_location(rows[0]))
        out=self.d/"normalized.csv";export(rows,out)
        with out.open(newline="") as f:items=list(csv.DictReader(f))
        self.assertEqual(items[0]["origin_page"],"1");self.assertEqual(items[0]["origin_kind"],"pdf_text_line")
        self.assertEqual(PDF.read_bytes(),original)
        with self.assertRaises(FileExistsError):export_table(table,dest)
        snap=ReviewSnapshot.capture(dest,rows,None,{"profile":"custom","mapping":MAPPING})
        j=Journal(snap);j.record(rows[0].source_row,"reviewed","Fictional PDF trace")
        saved=self.d/"review.json";j.save(saved);self.assertEqual(Journal.load(snap,saved).decisions,j.decisions)
        self.assertEqual(json.loads(saved.read_text())["decisions"][0]["origin_page"],1)
        package=self.d/"evidence.zip";export_pack(j,package);self.assertEqual(verify_pack(package)["source_row_count"],3)
    def test_range_and_boundary_refusal(self):
        page=PdfPage(PDF,1,("Date    Desc","2027    value","             ","Date    Desc"))
        with self.assertRaisesRegex(ValueError,"blank"):extract_table(page,1,3,(1,9))
        with self.assertRaisesRegex(ValueError,"cuts through"):extract_table(page,1,2,(1,3))
        with self.assertRaises(ValueError):extract_table(page,1,2,(8,1))
    def test_provenance_columns_pair_required(self):
        table=self.sample();out=self.d/"data.csv";export_table(table,out)
        bad={k:v for k,v in MAPPING.items() if k!="origin_row"};bad["ignore"]=["__pdf_line"]
        with self.assertRaisesRegex(ValueError,"requires"):normalize(out,"custom","iso",bad)
    def test_formula_like_text_escaped_but_numeric_preserved(self):
        page=PdfPage(PDF,1,("Description    Amount","=1+1           -12.34"))
        t=extract_table(page,1,2,(1,16));p=self.d/"safe.csv";export_table(t,p)
        with p.open(newline="") as f:r=next(csv.DictReader(f))
        self.assertEqual(r["Description"],"'=1+1");self.assertEqual(r["Amount"],"-12.34")
    def test_fail_closed_if_sandbox_missing(self):
        with patch("pdf_import.extractor_available",return_value=False):
            with self.assertRaisesRegex(ValueError,"no unsafe fallback"):read_page(PDF,1)
    def test_failed_and_timeout(self):
        p=self.d/"fake.pdf";p.write_bytes(b"not a pdf")
        if extractor_available():
            with self.assertRaisesRegex(ValueError,"header"):read_page(p,1)
        with patch("pdf_import.extractor_available",return_value=True),patch("pdf_import.subprocess.run",side_effect=subprocess.TimeoutExpired("extract",20)):
            with self.assertRaisesRegex(ValueError,"timed out"):read_page(PDF,1)
    def test_prose_is_not_guessed_as_table(self):
        if not extractor_available():self.skipTest("installed sandbox/extractor unavailable")
        p=self.d/"prose.pdf";make_pdf(p,["Fictional bank statement: 100.00 credit"])
        page=read_page(p,1)
        with self.assertRaises(ValueError):suggest_starts(page,1)
if __name__=="__main__":unittest.main()
