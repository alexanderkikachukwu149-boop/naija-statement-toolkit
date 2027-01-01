import csv
import tempfile
import unittest
from pathlib import Path
from statement_toolkit import normalize, export, parse_money, parse_date, summarize, spreadsheet_safe

ROOT=Path(__file__).resolve().parents[1]

class ToolkitTests(unittest.TestCase):
    def test_sample_formats_match(self):
        a=normalize(ROOT/"examples/synthetic-split.csv","split","dmy")
        b=normalize(ROOT/"examples/synthetic-signed.csv","signed","iso")
        self.assertEqual(a,b)
        self.assertEqual(sum(r.debit for r in a),350050)
        self.assertEqual(sum(r.credit for r in a),1000000)
        self.assertEqual(sum(r.credit-r.debit for r in a),649950)
        self.assertEqual([r.possible_duplicate for r in a],[False,False,False,True])
        self.assertIn("6499.50",summarize(a))
    def test_exact_decimal(self):
        self.assertEqual(parse_money("1,000.01"),100001)
        self.assertEqual(parse_money("-0.01"),-1)
    def test_invalid_amounts(self):
        for amount in ["1.001","NaN","1,00","1e3","₦10",""]:
            with self.subTest(amount=amount),self.assertRaises(ValueError):
                parse_money(amount)
    def test_date_explicit(self):
        self.assertEqual(parse_date("02/01/2027","dmy"),"2027-01-02")
        for date in ["31/02/2027","01/02/27","2/1/2027"]:
            with self.subTest(date=date),self.assertRaises(ValueError):
                parse_date(date,"dmy")
    def _bad(self,text,profile="split",fmt="dmy"):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.csv"; p.write_text(text,encoding="utf-8")
            with self.assertRaises(ValueError): normalize(p,profile,fmt)
    def test_both_sides_rejected(self):
        self._bad("Date,Description,Debit,Credit,Reference\n01/01/2027,Test,10,10,R\n")
    def test_negative_split_rejected(self):
        self._bad("Date,Description,Debit,Credit,Reference\n01/01/2027,Test,-1,,R\n")
    def test_zero_rejected(self):
        self._bad("transaction_date,narration,amount,reference\n2027-01-01,Test,0,R\n","signed","iso")
    def test_ragged_row_rejected(self):
        self._bad("Date,Description,Debit,Credit,Reference\n01/01/2027,Test,10\n")
    def test_extra_column_rejected(self):
        self._bad("Date,Description,Debit,Credit,Reference,Balance\n01/01/2027,Test,10,,R,23\n")
    def test_duplicate_headers_rejected(self):
        self._bad("Date,Description,Debit,Credit,Reference,Reference\n01/01/2027,Test,10,,R,R\n")
    def test_formula_safe(self):
        self.assertEqual(spreadsheet_safe("=1+1"),"'=1+1")
        self.assertEqual(spreadsheet_safe("  @TEST"),"'  @TEST")
        self.assertEqual(spreadsheet_safe("Ordinary purchase"),"Ordinary purchase")
    def test_export_no_overwrite(self):
        rows=normalize(ROOT/"examples/synthetic-split.csv","split","dmy")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"clean.csv"; export(rows,p)
            original=p.read_bytes()
            with self.assertRaises(FileExistsError): export(rows,p)
            self.assertEqual(original,p.read_bytes())
            with p.open(newline="",encoding="utf-8") as f: exported=list(csv.DictReader(f))
            self.assertEqual(exported[1]["net_ngn"],"-2500.50")
            self.assertEqual(exported[-1]["possible_duplicate"],"yes")
            self.assertEqual(len(exported),4)

if __name__=="__main__":
    unittest.main()
