import csv
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from xlsx_import import safe_text
from statement_toolkit import (CURRENCY_DECIMALS,parse_currency_amount,format_amount,normalize,
    check_balances,export,summarize,load_mapping,save_mapping,read_headers,filter_rows,summary_report,export_summary,export_issues,main)

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"examples/synthetic-eur.csv"
MAP=ROOT/"examples/synthetic-eur-mapping.json"
USD=ROOT/"examples/synthetic-usd.csv"
USDM=ROOT/"examples/synthetic-usd-mapping.json"

class InternationalReviewTests(unittest.TestCase):
    def test_spreadsheet_text_numeric_literals_remain_usable(self):
        for value in ["-1.234","-1.234,56","+1,234.56","00012"]:
            self.assertEqual(safe_text(value),value)
        for value in ["=FICTIONAL","-something","@FICTIONAL","+8+2"]:
            self.assertEqual(safe_text(value),"'"+value)

    def test_minor_units_and_explicit_decimal_conventions(self):
        self.assertEqual(len(CURRENCY_DECIMALS),14)
        self.assertEqual(parse_currency_amount("1,234.56","USD"),123456)
        self.assertEqual(parse_currency_amount("1.234,56","EUR",decimal_style="comma"),123456)
        self.assertEqual(parse_currency_amount("1,234","JPY"),1234)
        self.assertEqual(parse_currency_amount("1.234","KWD"),1234)
        self.assertEqual(format_amount(-1234,"KWD"),"-1.234")
        self.assertEqual(format_amount(1234,"JPY"),"1234")
        for value,currency,style in [("1.01","JPY","period"),("1.234","USD","period"),
                                      ("1,23","USD","period"),("1.23","EUR","comma"),
                                      ("1.2345","KWD","period"),("1","ZZZ","period")]:
            with self.subTest(value=value,currency=currency,style=style),self.assertRaises(ValueError):
                parse_currency_amount(value,currency,decimal_style=style)

    def test_european_layout_exact_totals_and_distinct_references(self):
        rows=normalize(FIX,"custom","dmy",load_mapping(MAP))
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[0].date,"2027-02-01")
        self.assertEqual([r.reference for r in rows],["00001","00002","00003","00004"])
        self.assertEqual(sum(r.credit-r.debit for r in rows),10700)
        self.assertFalse(any(r.possible_duplicate for r in rows))
        self.assertIn("Net EUR 107.00",summarize(rows))
        self.assertEqual([v.status for v in check_balances(rows,"oldest-first").values()],["no_previous","match","match","match"])

    def test_us_date_and_duplicates(self):
        rows=normalize(USD,"custom","mdy",load_mapping(USDM))
        self.assertEqual(rows[0].date,"2027-01-02")
        self.assertEqual(sum(r.credit-r.debit for r in rows),86546)
        self.assertTrue(rows[-1].possible_duplicate)
        checks=check_balances(rows,"oldest-first")
        self.assertEqual(checks[rows[-1].source_row].status,"mismatch")
        self.assertEqual(checks[rows[-1].source_row].difference,454)

    def test_mixed_currency_rejected_without_report(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"mixed.csv";p.write_text(FIX.read_text().replace(";EUR\n",";EUR\n",1).replace("00004;EUR","00004;USD"))
            with self.assertRaisesRegex(ValueError,"mixed currencies"):
                normalize(p,"custom","dmy",load_mapping(MAP))
        rows=normalize(FIX,"custom","dmy",load_mapping(MAP))
        mixed=rows+[replace(rows[0],currency="USD")]
        for f in [summarize,summary_report]:
            with self.assertRaises(ValueError):f(mixed)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.csv"
            with self.assertRaises(ValueError):export(mixed,p)
            self.assertFalse(p.exists())

    def test_expected_currency_and_confirmed_currency_no_implicit_inference(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.csv";p.write_text("D,Text,A\n2027-01-01,Fictional,4\n")
            base={"date":"D","description":"Text","amount":"A","positive_means":"credit","ignore":[]}
            for m in [{**base,"statement_currency":"USD"}, {**base,"confirm_currency":True},{**base,"statement_currency":"USD","assume_ngn":True}]:
                with self.assertRaises(ValueError):normalize(p,"custom","iso",m)
            for code,expected in [("JPY",4),("KWD",4000),("USD",400)]:
                rows=normalize(p,"custom","iso",{**base,"statement_currency":code,"confirm_currency":True})
                self.assertEqual(rows[0].credit,expected)
                self.assertEqual(rows[0].currency_basis,"user_confirmed_currency")

    def test_currency_aware_output_schema_and_no_naira_mislabel(self):
        rows=normalize(FIX,"custom","dmy",load_mapping(MAP))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"eur.csv";export(rows,p,check_balances(rows,"oldest-first"))
            with p.open(newline="",encoding="utf-8") as f:reader=csv.DictReader(f);items=list(reader)
            self.assertNotIn("debit_ngn",reader.fieldnames)
            self.assertIn("debit_amount",reader.fieldnames)
            self.assertEqual(items[-1]["currency"],"EUR")
            self.assertEqual(items[-1]["reported_balance_amount"],"107.00")
            self.assertEqual(items[-1]["reference"],"00004")
            self.assertEqual(items[-1]["balance_difference_amount"],"0.00")

    def test_mapping_template_and_delimiter_are_explicit(self):
        self.assertEqual(read_headers(FIX,"semicolon")[0],"Date")
        mapping=load_mapping(MAP)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"saved.mapping.json"
            save_mapping(mapping,read_headers(FIX,"semicolon"),p)
            self.assertEqual(load_mapping(p),mapping)
            self.assertNotIn("Fictional transit",p.read_text())
            with self.assertRaises(FileExistsError):save_mapping(mapping,read_headers(FIX,"semicolon"),p)
            with self.assertRaises(ValueError):normalize(FIX,"mdy",mapping)
            with self.assertRaises(ValueError):normalize(FIX,"dmy",{**mapping,"delimiter":"comma"})
            with self.assertRaises(ValueError):normalize(FIX,"dmy",{**mapping,"delimiter":[]})
        output=io.StringIO()
        with contextlib.redirect_stdout(output):self.assertEqual(main([str(FIX),"--list-columns","--delimiter","semicolon"]),0)
        self.assertEqual(json.loads(output.getvalue()),read_headers(FIX,"semicolon"))

    def test_issue_list_is_explicit_subset_with_source_pointer_and_reasons(self):
        rows=normalize(USD,"custom","mdy",load_mapping(USDM));checks=check_balances(rows,"oldest-first")
        self.assertEqual(len(rows),4)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"issues.csv";export_issues(rows,path,checks)
            with path.open(newline="",encoding="utf-8") as f:items=list(csv.DictReader(f))
            self.assertEqual(len(items),1)
            self.assertEqual(items[0]["source_row"],"5")
            self.assertEqual(items[0]["report_type"],"issues_only_not_full_statement")
            self.assertIn("repeated",items[0]["review_reason"])
            self.assertIn("balance differs",items[0]["review_reason"])
            self.assertEqual(items[0]["balance_difference_amount"],"4.54")
            self.assertNotIn("USD-DEMO",path.read_text())

    def test_filters_are_view_only_and_full_summary_is_private_aggregate(self):
        rows=normalize(USD,"custom","mdy",load_mapping(USDM));checks=check_balances(rows,"oldest-first")
        self.assertEqual(len(filter_rows(rows,checks,mode="flagged")),1)
        self.assertEqual(len(filter_rows(rows,checks,mode="duplicates")),1)
        self.assertEqual(len(filter_rows(rows,checks,mode="mismatch")),1)
        self.assertEqual(len(filter_rows(rows,checks,query="transit")),2)
        self.assertEqual(len(filter_rows(rows,checks,query="USD-DEMO-1",mode="credits")),1)
        self.assertEqual(len(rows),4)
        report=summary_report(rows,checks)
        self.assertEqual(report["row_count"],4)
        self.assertEqual(report["flagged_rows"],1)
        self.assertEqual(report["net_movement"],"865.46")
        self.assertEqual(report["currency"],"USD")
        with tempfile.TemporaryDirectory() as d:
            for ext in ["json","csv"]:
                dest=Path(d)/("summary."+ext);export_summary(rows,dest,checks)
                raw=dest.read_text()
                self.assertNotIn("Fictional",raw)
                self.assertNotIn("USD-DEMO",raw)
                self.assertIn("865.46",raw)
                with self.assertRaises(FileExistsError):export_summary(rows,dest,checks)

if __name__=="__main__":unittest.main()
