"""Fictional multi-page document import and explicit scope checks."""
import csv,json,tempfile,unittest
from pathlib import Path
from dataclasses import replace
from pdf_import import read_page,extract_table,suggest_starts,validate_collection,export_collection,read_collection,extractor_available
from pdf_fixture import make_pages
from statement_toolkit import normalize
from test_pdf_import import MAPPING

def make_example(path):
    row=lambda date,desc,debit,credit,ref,currency:f"{date:<13}{desc:<25}{debit:<12}{credit:<12}{ref:<14}{currency}"
    header=row("Date","Description","Debit","Credit","Reference","Currency")
    make_pages(path,[
        ["FICTIONAL STATEMENT PAGE ONE","Synthetic only",header,row("2027-01-01","Fictional deposit","","100.00","MP-001","NGN"),row("2027-01-02","Fictional expense","12.34","","MP-002","NGN"),"PAGE ONE FOOTER"],
        ["FICTIONAL STATEMENT PAGE TWO","Synthetic only",header,row("2027-01-03","Fictional refund","","5.00","MP-003","NGN"),row("2027-01-04","Fictional purchase","10.00","","MP-004","NGN"),"PAGE TWO FOOTER"]])
    return path

class CollectionTests(unittest.TestCase):
    def setUp(self):
        if not extractor_available():self.skipTest("installed PDF extractor unavailable")
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=make_example(Path(self.temp.name)/"multi.pdf")
        self.tables=[]
        for n in [1,2]:
            page=read_page(self.path,n)
            self.tables.append(extract_table(page,3,5,suggest_starts(page,3)))
    def test_collection_preserves_sorted_page_line_trace_and_exact_totals(self):
        out=Path(self.temp.name)/"combined.csv";original=self.path.read_bytes()
        export_collection(self.tables[::-1],out)
        rows=normalize(out,"custom","iso",MAPPING)
        self.assertEqual([(r.origin_page,r.origin_row) for r in rows],[(1,4),(1,5),(2,4),(2,5)])
        self.assertEqual(sum(r.credit-r.debit for r in rows),8266)
        self.assertEqual(self.path.read_bytes(),original)
        with self.assertRaises(FileExistsError):export_collection(self.tables,out)
    def test_refuses_duplicate_page_different_schema_or_source(self):
        a,b=self.tables
        for bad in [a,replace(b,source_digest="different"),replace(b,headers=("Other",)),replace(b,source=a.source.parent/"other.pdf")]:
            with self.assertRaises(ValueError):validate_collection([a,bad])
    def test_source_modified_between_page_reads(self):
        a=self.tables[0]
        self.path.write_bytes(self.path.read_bytes()+b"\n")
        page=read_page(self.path,2);b=extract_table(page,3,5,suggest_starts(page,3))
        with self.assertRaisesRegex(ValueError,"source changed"):validate_collection([a,b])
        dest=Path(self.temp.name)/"changed.csv"
        with self.assertRaisesRegex(ValueError,"source changed"):export_collection(self.tables,dest)
        self.assertFalse(dest.exists())
    def test_selection_recipe(self):
        selection=[dict(page=t.page,header_line=t.header_line,last_line=t.last_line,starts=list(t.starts)) for t in self.tables]
        self.assertEqual(read_collection(self.path,selection),tuple(self.tables))
        with self.assertRaises(ValueError):read_collection(self.path,selection+selection)
        with self.assertRaises(ValueError):read_collection(self.path,[dict(selection[0],wrong=True)])

if __name__=="__main__":unittest.main()
