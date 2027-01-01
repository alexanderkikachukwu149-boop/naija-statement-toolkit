import csv
import contextlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from workbook_fixture import build, fixture_sheet, sheet, text_cell, num
from xlsx_import import (list_sheets,read_table,export_table,serial_date,main,TRACE,MAX_PART)
from statement_toolkit import normalize,check_balances

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"examples/synthetic-workbook.xlsx"
SHEET="Fictional Statement"

class XlsxTests(unittest.TestCase):
    def make(self,**kwargs):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p=Path(temp.name)/"fixture.xlsx";build(p,**kwargs);return p

    def test_read_sheets_and_explicit_table(self):
        self.assertEqual([s.name for s in list_sheets(FIX)],[SHEET])
        t=read_table(FIX,SHEET,2,5,["Date"])
        self.assertEqual(len(t.rows),3)
        self.assertEqual(t.converted_dates,3)
        self.assertEqual(t.rows[0][1],("2027-01-01","Fictional deposit","","500","500","DEMO-X1","NGN"))
        self.assertEqual(t.rows[-1][1][3],"0.01")
        self.assertEqual([row[0] for row in t.rows],[3,4,5])

    def test_numeric_dates_not_inferred(self):
        table=read_table(FIX,SHEET,2,5)
        self.assertEqual(table.converted_dates,0)
        self.assertTrue(table.rows[0][1][0].isdigit())
        with self.assertRaises(ValueError):read_table(FIX,SHEET,2,5,["Unknown"])

    def test_1904_and_fictitious_1900_day(self):
        p=self.make(date1904=True)
        self.assertEqual(read_table(p,SHEET,2,5,["Date"]).rows[0][1][0],"2027-01-01")
        self.assertEqual(serial_date("59",False),"1900-02-28")
        self.assertEqual(serial_date("61",False),"1900-03-01")
        self.assertEqual(serial_date("0",True),"1904-01-01")
        for x in ["60","1.5","0","-1","99999999"]:
            with self.subTest(x=x),self.assertRaises(ValueError):serial_date(x,False)

    def test_csv_roundtrip_into_custom_mapping(self):
        t=read_table(FIX,SHEET,2,5,["Date"])
        original=FIX.read_bytes()
        m={"date":"Date","description":"Details","debit":"Debit","credit":"Credit","balance":"Balance","reference":"Reference","currency":"Currency","ignore":[TRACE]}
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"table.csv";export_table(t,out)
            with out.open(newline="",encoding="utf-8") as f:items=list(csv.DictReader(f))
            self.assertEqual([r[TRACE] for r in items],["3","4","5"])
            rows=normalize(out,"custom","iso",m)
            self.assertEqual(sum(r.credit-r.debit for r in rows),48767)
            checks=check_balances(rows,"oldest-first")
            self.assertEqual([checks[r.source_row].status for r in rows],["no_previous","match","match"])
            with self.assertRaises(FileExistsError):export_table(t,out)
        self.assertEqual(FIX.read_bytes(),original)

    def test_formula_and_cached_result_rejected(self):
        xml=fixture_sheet().replace('<c r="D3"><v>500</v></c>','<c r="D3"><f>1+499</f><v>500</v></c>')
        self.assertIn("<f>",xml)
        with self.assertRaisesRegex(ValueError,"formula"):
            read_table(self.make(sheet_xml=xml),SHEET,2,5)

    def test_formula_like_text_is_spreadsheet_safe(self):
        xml=fixture_sheet().replace("Fictional purchase","=FICTIONAL")
        t=read_table(self.make(sheet_xml=xml),SHEET,2,5)
        self.assertEqual(t.rows[1][1][1],"'=FICTIONAL")

    def test_external_and_macro_workbooks_rejected(self):
        for kwargs in [{"external":True},{"extra":{"xl/vbaProject.bin":b"synthetic"}},{"extra":{"xl/embeddings/demo.bin":b"x"}}]:
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):list_sheets(self.make(**kwargs))

    def test_dtd_and_bad_member_rejected(self):
        p=self.make(sheet_xml='<!DOCTYPE worksheet [<!ENTITY demo "fictional">]>'+fixture_sheet())
        with self.assertRaisesRegex(ValueError,"DTD"):
            read_table(p,SHEET,2,5)
        with self.assertRaisesRegex(ValueError,"unsafe"):
            list_sheets(self.make(extra={"../escape.xml":"fictional"}))

    def test_expansion_limit(self):
        p=self.make(extra={"xl/oversized.xml":"x"*(MAX_PART+1)})
        with self.assertRaises(ValueError):list_sheets(p)

    def test_blank_and_outside_header_rejected(self):
        xml=fixture_sheet().replace('<row r="4">','<row r="4-unused">')
        with self.assertRaises(ValueError):read_table(self.make(sheet_xml=xml),SHEET,2,5)
        xml=fixture_sheet().replace('</row></sheetData>',text_cell("H5","extra")+'</row></sheetData>')
        with self.assertRaisesRegex(ValueError,"beyond"):
            read_table(self.make(sheet_xml=xml),SHEET,2,5)
        rows='<row r="1">'+text_cell("A1","Date")+'</row><row r="3">'+text_cell("A3","2027-01-01")+'</row>'
        with self.assertRaisesRegex(ValueError,"blank"):
            read_table(self.make(sheet_xml=sheet(rows)),SHEET,1,3)

    def test_merged_data_cells_rejected_but_title_merge_allowed(self):
        text=fixture_sheet()
        bad=text.replace("</worksheet>",'<mergeCells><mergeCell ref="A2:B2"/></mergeCells></worksheet>')
        with self.assertRaisesRegex(ValueError,"merged"):
            read_table(self.make(sheet_xml=bad),SHEET,2,5)
        ok=text.replace("</worksheet>",'<mergeCells><mergeCell ref="A1:B1"/></mergeCells></worksheet>')
        self.assertEqual(len(read_table(self.make(sheet_xml=ok),SHEET,2,5).rows),3)

    def test_wrong_sheet_range_and_type(self):
        for args in [("Unknown",2,5),(SHEET,2,2),(SHEET,2,6000),(SHEET,2,6)]:
            with self.subTest(args=args),self.assertRaises(ValueError):read_table(FIX,*args)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"not.xls";p.write_bytes(FIX.read_bytes())
            with self.assertRaises(ValueError):list_sheets(p)

    def test_cli_preview_and_list_sheets(self):
        original=FIX.read_bytes();out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main([str(FIX),"--list-sheets"]),0)
            self.assertEqual(main([str(FIX),"--sheet",SHEET,"--header-row","2","--last-row","5","--excel-date-column","Date","--preview"]),0)
        self.assertIn("3 data rows",out.getvalue())
        self.assertNotIn("Fictional deposit",out.getvalue())
        self.assertEqual(FIX.read_bytes(),original)

if __name__=="__main__":
    unittest.main()
