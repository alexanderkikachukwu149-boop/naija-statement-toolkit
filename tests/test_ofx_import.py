import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ofx_import import read_ofx,metadata,posted
from statement_toolkit import normalize,check_balances,export,export_issues,export_summary,source_location,summary_report
from review_journal import ReviewSnapshot,Journal
from evidence_pack import export_pack,verify_pack
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"examples/synthetic-bank.ofx"
QFX=ROOT/"examples/synthetic-bank.qfx"
class OFXTests(unittest.TestCase):
    def mutated(self,change,source=FIX):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        path=Path(d.name)/source.name;path.write_bytes(change(source.read_bytes()));return path
    def test_xml_exact_minor_units_and_source_trace(self):
        result=read_ofx(FIX);rows=result.rows
        self.assertEqual(result.syntax,"OFX 2.x XML")
        self.assertEqual([r.source_row for r in rows],[1,2,3])
        self.assertEqual([r.currency for r in rows],["USD"]*3)
        self.assertEqual([r.credit-r.debit for r in rows],[50000,-1234,-200])
        self.assertEqual([r.possible_duplicate for r in rows],[False,True,True])
        self.assertEqual(rows[1].reference,"0002")
        self.assertEqual(rows[0].time,"12:30:00.000[-5:EST]")
        self.assertFalse(rows[1].has_time)
        self.assertIn("cafe & bakery",rows[1].description)
        self.assertEqual(source_location(rows[2]),"OFX transaction #3")
        self.assertEqual(metadata(result)["reported_ledger_balance"],"485.66")
    def test_qfx_sgml_and_cp1252(self):
        result=read_ofx(QFX);self.assertEqual(result.syntax,"OFX 1.x SGML");self.assertEqual(result.currency,"EUR")
        self.assertEqual(summary_report(result.rows)["net_movement"],"90.55")
        p=self.mutated(lambda b:b.replace(b"Fictional purchase","Fictional café".encode("cp1252")),QFX)
        self.assertEqual(read_ofx(p).rows[1].description,"Fictional café")
    def test_sgml_explicit_scalar_end(self):
        p=self.mutated(lambda b:b.replace(b"<CURDEF>EUR",b"<CURDEF>EUR</CURDEF>"),QFX)
        self.assertEqual(read_ofx(p).currency,"EUR")
    def test_forbidden_currency_override_correction_pending(self):
        for extra in (b"<CURRENCY><CURSYM>EUR</CURSYM></CURRENCY>",b"<CORRECTFITID>OLD</CORRECTFITID><CORRECTACTION>DELETE</CORRECTACTION>",b"<REVERSALFITID>OLD</REVERSALFITID>",b"<LOANPMTINFO/>"):
            p=self.mutated(lambda b:b.replace(b"</STMTTRN>",extra+b"</STMTTRN>",1))
            with self.assertRaisesRegex(ValueError,"unsupported OFX element"):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"</STMTRS>",b"<BANKTRANLISTP/></STMTRS>"))
        with self.assertRaisesRegex(ValueError,"unsupported OFX element"):read_ofx(p)
    def test_whole_response_rejected_on_unknown_fields(self):
        p=self.mutated(lambda b:b.replace(b"<FITID>0002</FITID>",b"<FITID>0002</FITID><FITID>other</FITID>",1))
        with self.assertRaisesRegex(ValueError,"repeated OFX FITID"):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"<ACCTTYPE>CHECKING",b"<ACCTTYPE>CREDITLINE"))
        with self.assertRaisesRegex(ValueError,"checking"):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"<CODE>0",b"<CODE>15500",1))
        with self.assertRaisesRegex(ValueError,"not successful"):read_ofx(p)
    def test_multiple_statements_refused(self):
        p=self.mutated(lambda b:b.replace(b"</BANKMSGSRSV1>",b"<STMTTRNRS/></BANKMSGSRSV1>"))
        with self.assertRaisesRegex(ValueError,"repeated OFX STMTTRNRS"):read_ofx(p)
    def test_dtd_and_bad_xml_refused(self):
        p=self.mutated(lambda b:b.replace(b"<OFX>",b"<!DOCTYPE OFX [<!ELEMENT OFX ANY>]><OFX>",1))
        with self.assertRaisesRegex(ValueError,"DTD"):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"</OFX>",b"</WRONG>"))
        with self.assertRaisesRegex(ValueError,"invalid or unsupported"):read_ofx(p)
    def test_unclosed_sgml_and_invalid_header_refused(self):
        p=self.mutated(lambda b:b.replace(b"</STMTTRN>",b"",1),QFX)
        with self.assertRaises(ValueError):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"SECURITY:NONE",b"SECURITY:TYPE1"),QFX)
        with self.assertRaisesRegex(ValueError,"encrypted"):read_ofx(p)
    def test_bound_and_exact_currency(self):
        with patch("ofx_import.MAX_BYTES",50):
            with self.assertRaisesRegex(ValueError,"20 MiB"):read_ofx(FIX)
        with patch("ofx_import.MAX_ROWS",1):
            with self.assertRaisesRegex(ValueError,"50,000"):read_ofx(FIX)
        p=self.mutated(lambda b:b.replace(b"<CURDEF>USD",b"<CURDEF>JPY"))
        with self.assertRaisesRegex(ValueError,"invalid JPY amount"):read_ofx(p)
        p=self.mutated(lambda b:b.replace(b"<CURDEF>USD",b"<CURDEF>KWD"))
        self.assertEqual(read_ofx(p).rows[1].debit,12340)
    def test_timestamp_validates_calendar_and_offset(self):
        for invalid in ("20270230","20270101250000","20270101121212[99:NOT]"):
            with self.assertRaises(ValueError):posted(invalid)
    def test_profile_no_adjacent_balance_check(self):
        rows=normalize(FIX,"ofx","iso")
        with self.assertRaisesRegex(ValueError,"adjacent balance"):check_balances(rows,"oldest-first")
        with self.assertRaisesRegex(ValueError,"posted date"):normalize(FIX,"ofx","dmy")
    def test_private_exports_and_evidence_metadata(self):
        result=read_ofx(FIX);meta=metadata(result)
        with tempfile.TemporaryDirectory() as d:
            full=Path(d)/"out.csv";issues=Path(d)/"issue.csv";totals=Path(d)/"totals.json"
            export(result.rows,full);export_issues(result.rows,issues);export_summary(result.rows,totals,source_metadata=meta)
            with full.open(newline="") as f:rows=list(csv.DictReader(f))
            self.assertEqual(rows[0]["source_row_kind"],"ofx_transaction_ordinal")
            self.assertNotIn("FICTIONAL-ACCOUNT-DO-NOT-EXPORT",full.read_text())
            with issues.open(newline="") as f:items=list(csv.DictReader(f))
            self.assertEqual(len(items),2);self.assertEqual(items[0]["source_row_kind"],"ofx_transaction_ordinal")
            self.assertEqual(json.loads(totals.read_text())["reported_available_balance"],"480.66")
            s=ReviewSnapshot.capture(FIX,result.rows,None,{"profile":"ofx","ofx_metadata":meta})
            journal=Journal(s);journal.record(2,"follow_up","Fictional ID review")
            p=Path(d)/"evidence.zip";export_pack(journal,p);self.assertEqual(verify_pack(p)["source_row_count"],3)

if __name__=="__main__":unittest.main()
