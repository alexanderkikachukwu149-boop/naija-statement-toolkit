"""Independent controls detect missing offsetting movements and preserve privacy."""
from pathlib import Path
from dataclasses import replace
import json,tempfile,unittest,subprocess,sys
from coverage_review import parse_controls,evaluate,save_report,save_table,load_report,pages_from_text,verify_report
from statement_toolkit import normalize,load_mapping
from review_journal import ReviewSnapshot
ROOT=Path(__file__).resolve().parents[1]
MAPPING=load_mapping(ROOT/"examples/synthetic-pdf-mapping.json")
EXPECTED={"row_count":"3","gross_credits":"500.00","gross_debits":"1100.00","opening_balance":"10000.00","closing_balance":"9400.00","pdf_pages":"1-2"}

def snapshot(filename):
    src=ROOT/"examples"/filename
    return ReviewSnapshot.capture(src,normalize(src,"custom","iso",MAPPING),None,{"profile":"custom","mapping":MAPPING})
class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.full=snapshot("synthetic-coverage-original.csv");self.missing=snapshot("synthetic-coverage-missing.csv")
        self.controls=parse_controls(EXPECTED,"NGN")
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.dest=Path(self.tmp.name)/"report.json"
    def test_offsetting_omissions_even_when_net_agrees(self):
        report=evaluate(self.missing,self.controls)
        values={x["control"]:x for x in report["checks"]}
        self.assertEqual(report["status"],"differences_found")
        self.assertEqual(values["net_from_balances"]["result"],"agrees")
        self.assertEqual(values["row_count"]["difference"],-2)
        self.assertEqual(values["gross_credits"]["difference"],-50000)
        self.assertEqual(values["gross_debits"]["difference"],-50000)
        self.assertEqual(values["pdf_pages"]["difference"],{"missing":[1],"unexpected":[]})
        self.assertEqual(report["observed"]["net_movement"],-60000)
    def test_net_alone_only_limited_even_when_agrees(self):
        report=evaluate(self.missing,parse_controls({"opening_balance":"10000","closing_balance":"9400"},"NGN"))
        self.assertEqual(report["status"],"limited_checks_agree")
        self.assertEqual(report["missing_recommended_controls"],["row_count","gross_credits","gross_debits","pdf_pages"])
        self.assertIn("does not prove completeness",report["note"])
    def test_full_supplied_controls_agree_not_certificate(self):
        report=evaluate(self.full,self.controls)
        self.assertEqual(report["status"],"supplied_coverage_controls_agree");self.assertTrue(all(c["result"]=="agrees" for c in report["checks"]))
        self.assertEqual(report["missing_recommended_controls"],[])
    def test_restore_exact_snapshot_no_overwrite_tamper(self):
        report=evaluate(self.full,self.controls);save_report(self.full,report,self.dest)
        self.assertEqual(load_report(self.full,self.dest),report)
        with self.assertRaises(FileExistsError):save_report(self.full,report,self.dest)
        with self.assertRaisesRegex(ValueError,"exact snapshot"):load_report(self.missing,self.dest)
        altered=dict(report,status="differences_found")
        with self.assertRaisesRegex(ValueError,"recalculated"):verify_report(self.full,altered)
        data=self.dest.read_text();self.assertNotIn("Fictional transfer",data);self.assertNotIn("COV-001",data);self.assertNotIn(self.full.source.name,data)
    def test_page_coverage_requires_trace_and_refuses_duplicates(self):
        rows=[replace(r,origin_page=None,origin_row=None) for r in self.full.rows]
        no=ReviewSnapshot.capture(self.full.source,rows,None,{})
        with self.assertRaisesRegex(ValueError,"page provenance"):evaluate(no,self.controls)
        for bad in ["1,1","1-3,2","501","3-1","1,","0"]:
            with self.assertRaises(ValueError):pages_from_text(bad)
        self.assertEqual(pages_from_text("1, 3-5"),[1,3,4,5])
    def test_strict_controls_currency_and_group(self):
        for raw in [{"gross_credits":"-1"},{"opening_balance":"10"},{"row_count":"1.5"},{}]:
            with self.assertRaises(ValueError):parse_controls(raw,"NGN")
        self.assertEqual(parse_controls({"gross_debits":"1.234,56"},"EUR","comma")["gross_debits"],123456)
        with self.assertRaises(ValueError):parse_controls({"gross_credits":"0.5"},"JPY")
        group=ReviewSnapshot.capture(self.full.source,self.full.rows,None,{"group_scope":{"currency":"NGN"}})
        self.assertEqual(evaluate(group,self.controls)["scope"],"selected_currency_group")
    def test_cli_explicit_controls_and_verification(self):
        command=[sys.executable,str(ROOT/"naija.py"),"coverage",str(self.missing.source),"--profile","custom","--date-format","iso","--mapping",str(ROOT/"examples/synthetic-pdf-mapping.json")]
        r=subprocess.run(command+[str(self.dest),"--controls",str(ROOT/"examples/synthetic-coverage-controls.json")],capture_output=True,text=True)
        self.assertEqual(r.returncode,3,r.stderr);self.assertTrue(self.dest.exists())
        r=subprocess.run(command+["--verify-report",str(self.dest)],capture_output=True,text=True)
        self.assertEqual(r.returncode,3,r.stderr)
        r=subprocess.run(command+[str(self.dest),"--controls",str(ROOT/"examples/synthetic-coverage-controls.json")],capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
    def test_private_csv_is_human_readable(self):
        import csv
        dest=self.dest.with_suffix(".csv");save_table(self.missing,evaluate(self.missing,self.controls),dest)
        with dest.open(newline="") as f:rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[1]["source_value"],"500.00");self.assertEqual(rows[1]["imported_value"],"0.00")
        self.assertNotIn("COV-001",dest.read_text())
        with self.assertRaises(FileExistsError):save_table(self.missing,evaluate(self.missing,self.controls),dest)
    def test_invalid_json_and_false_integer(self):
        with self.assertRaises(ValueError):evaluate(self.full,{"row_count":True})
        self.dest.write_text('{"a":1,"a":2}')
        with self.assertRaises(ValueError):load_report(self.full,self.dest)
if __name__=="__main__":unittest.main()
