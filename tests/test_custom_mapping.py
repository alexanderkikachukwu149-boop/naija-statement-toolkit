import contextlib
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from statement_toolkit import (normalize, read_headers, load_mapping, validate_mapping, export,
                               check_balances, main)

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/"examples/synthetic-custom.csv"
MAP = ROOT/"examples/synthetic-custom-mapping.json"

class CustomMappingTests(unittest.TestCase):
    def mapping(self):
        return load_mapping(MAP)

    def parse(self, data, mapping, date_format="iso"):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/"data.csv"
            source.write_text(data, encoding="utf-8")
            return normalize(source,"custom",date_format,mapping)

    def test_fixture_totals_and_preservation(self):
        rows=normalize(FIX,"custom","dmy",self.mapping())
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(r.debit for r in rows),26690)
        self.assertEqual(sum(r.credit for r in rows),105000)
        self.assertEqual(sum(r.credit-r.debit for r in rows),78310)
        self.assertEqual((rows[2].debit,rows[2].credit),(2000,5000))
        self.assertEqual(rows[-1].reported_balance,78310)
        self.assertEqual(rows[0].currency_basis,"mapped_column")
        self.assertEqual([r.possible_duplicate for r in rows],[False]*4)
        checks=check_balances(rows,"oldest-first")
        self.assertEqual([checks[r.source_row].status for r in rows],
                         ["no_previous","match","match","match"])

    def test_same_amount_different_reference_distinct(self):
        m={"date":"D","description":"Text","amount":"A","positive_means":"credit",
           "reference":"R","assume_ngn":True,"ignore":[]}
        rows=self.parse("D,Text,A,R\n2027-01-01,Fictional,-5,A\n2027-01-01,Fictional,-5,B\n2027-01-01,Fictional,-5,A\n",m)
        self.assertEqual([r.possible_duplicate for r in rows],[False,False,True])
        self.assertEqual(sum(r.debit for r in rows),1500)
        self.assertTrue(all(r.currency_basis=="user_confirmed_ngn" for r in rows))

    def test_signed_positive_direction_is_explicit(self):
        base={"date":"D","description":"Text","amount":"A","assume_ngn":True,"ignore":[]}
        csv_text="D,Text,A\n2027-01-01,Fictional,10.01\n2027-01-02,Fictional,-2\n"
        for direction,expected in [("credit",[(0,1001),(200,0)]),("debit",[(1001,0),(0,200)])]:
            rows=self.parse(csv_text,{**base,"positive_means":direction})
            self.assertEqual([(r.debit,r.credit) for r in rows],expected)
        for value in [None,[],{},42,"unknown"]:
            m={**base,"positive_means":value}
            with self.subTest(value=value),self.assertRaises(ValueError):
                self.parse(csv_text,m)

    def test_missing_or_unexpected_ignored_columns_rejected(self):
        h=read_headers(FIX)
        for ignored in [[],["Internal note","Currency"],["Internal note","Internal note"],"Internal note",[1],None]:
            m=self.mapping(); m["ignore"]=ignored
            with self.subTest(ignored=ignored),self.assertRaises(ValueError):
                validate_mapping(m,h)
        m=self.mapping(); del m["ignore"]
        with self.assertRaises(ValueError):validate_mapping(m,h)

    def test_mapping_rejects_duplicates_unknown_roles_and_mixed_modes(self):
        h=read_headers(FIX)
        for changes in [
            {"credit":"Money Out"}, {"date":"not a header"}, {"date":["Booking day"]},
            {"mystery":"Internal note"}, {"amount":"Money In","positive_means":"credit"},
            {"positive_means":"credit"}, {"assume_ngn":True}, {"assume_ngn":False}
        ]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                validate_mapping({**self.mapping(),**changes},h)

    def test_currency_must_be_mapped_or_explicitly_confirmed(self):
        m={"date":"D","description":"Text","amount":"A","positive_means":"credit","ignore":[]}
        data="D,Text,A\n2027-01-01,Fictional,1\n"
        with self.assertRaises(ValueError):self.parse(data,m)
        with self.assertRaises(ValueError):self.parse(data,{**m,"assume_ngn":"true"})
        rows=self.parse(data,{**m,"assume_ngn":True})
        self.assertEqual(rows[0].currency_basis,"user_confirmed_ngn")
        for c in ["USD","", "EUR"]:
            with self.subTest(currency=c),self.assertRaisesRegex(ValueError,"NGN"):
                self.parse(f"D,Text,A,C\n2027-01-01,Fictional,1,{c}\n",{**m,"currency":"C"})

    def test_malformed_input_has_no_partial_export(self):
        m={"date":"D","description":"Text","amount":"A","positive_means":"credit","assume_ngn":True,"ignore":[]}
        for row in ["2027-02-30,A,1","2027-01-01,A,0","2027-01-01,A,1.001","2027-01-01,A","2027-01-01,A,1,extra","2027-01-01,,1"]:
            with self.subTest(row=row),self.assertRaises(ValueError):
                self.parse("D,Text,A\n"+row+"\n",m)

    def test_header_inspection_reads_names_not_transaction_values(self):
        h=read_headers(FIX)
        self.assertEqual(h[0],"Booking day")
        self.assertNotIn("Fictional deposit",h)
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(FIX),"--list-columns"]),0)
        self.assertEqual(json.loads(out.getvalue()),h)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.csv"
            for header in ["X,,Y","X,X,Y"]:
                p.write_text(header+"\n1,2,3\n")
                with self.assertRaises(ValueError):read_headers(p)

    def test_duplicate_json_keys_and_large_mapping_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"mapping.json"
            p.write_text('{"date":"D","date":"other"}')
            with self.assertRaisesRegex(ValueError,"duplicate"):load_mapping(p)
            p.write_text(" "*65537)
            with self.assertRaisesRegex(ValueError,"64 KiB"):load_mapping(p)

    def test_export_has_currency_basis_and_omits_only_confirmed_columns(self):
        rows=normalize(FIX,"custom","dmy",self.mapping())
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"mapped.csv"; export(rows,out,check_balances(rows,"oldest-first"))
            raw=out.read_text()
            self.assertNotIn("Internal note",raw)
            self.assertNotIn("private example",raw)
            with out.open(newline="",encoding="utf-8") as f:items=list(csv.DictReader(f))
            self.assertEqual(len(items),4)
            self.assertEqual(items[0]["currency_basis"],"mapped_column")
            self.assertEqual(items[2]["credit_ngn"],"50.00")
            with self.assertRaises(FileExistsError):export(rows,out)

    def test_cli_config_and_preview_no_raw_values(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            rc=main([str(FIX),"--profile","custom","--date-format","dmy","--mapping",str(MAP),"--preview"])
        self.assertEqual(rc,0)
        self.assertIn("783.10",output.getvalue())
        self.assertIn("ignored columns: 1",output.getvalue())
        self.assertNotIn("Fictional deposit",output.getvalue())
        for args in [[str(FIX),"--profile","custom","--date-format","dmy","--preview"],
                     [str(FIX),"--profile","split","--date-format","dmy","--mapping",str(MAP),"--preview"]]:
            with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
                main(args)

if __name__=="__main__":
    unittest.main()
