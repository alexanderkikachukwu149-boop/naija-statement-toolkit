import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path
from statement_toolkit import normalize,export
from naija import main

ROOT=Path(__file__).resolve().parents[1]

class FinalReviewTests(unittest.TestCase):
    def test_provenance_is_exported_and_source_line_unchanged(self):
        data="Date,Details,Amount,Original row\n2027-01-01,Fictional,3,42\n2027-01-02,Fictional,-1,43\n"
        mapping={"date":"Date","description":"Details","amount":"Amount","positive_means":"credit",
                 "assume_ngn":True,"origin_row":"Original row","ignore":[]}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.csv";p.write_text(data)
            rows=normalize(p,"custom","iso",mapping)
            out=Path(d)/"output.csv";export(rows,out)
            with out.open(newline="",encoding="utf-8") as f:records=list(csv.DictReader(f))
            self.assertEqual([r["source_row"] for r in records],["2","3"])
            self.assertEqual([r["origin_row"] for r in records],["42","43"])
            for bad in ["0","-1","1.5","1048577","42",""]:
                p.write_text(data.replace(",43",","+bad))
                with self.subTest(bad=bad),self.assertRaises(ValueError):normalize(p,"custom","iso",mapping)

    def test_unified_demo_and_routing(self):
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["demo"]),0)
            self.assertEqual(main(["csv",str(ROOT/"examples/synthetic-split.csv"),"--profile","split","--date-format","dmy","--preview"]),0)
        self.assertIn("487.67",out.getvalue())
        self.assertIn("896.55",out.getvalue())
        self.assertIn("6499.50",out.getvalue())

    def test_unified_version(self):
        with contextlib.redirect_stdout(io.StringIO()) as out,self.assertRaises(SystemExit) as ex:
            main(["--version"])
        self.assertEqual(ex.exception.code,0)
        self.assertIn("0.1.0-alpha",out.getvalue())

if __name__=="__main__":unittest.main()
