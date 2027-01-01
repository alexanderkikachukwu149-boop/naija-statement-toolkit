import csv,hashlib,io,json,os,tempfile,unittest,zipfile
from dataclasses import replace
from pathlib import Path
from accounting_export import prepare,export_bundle,verify_bundle,preview,main
from review_journal import ReviewSnapshot
from statement_toolkit import normalize,Transaction,BalanceCheck

ROOT=Path(__file__).resolve().parents[1]
class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.source=ROOT/"examples/synthetic-split.csv"
        self.rows=normalize(self.source,"split","dmy")
        self.snap=ReviewSnapshot.capture(self.source,self.rows,None,{"profile":"split"})
        self.out=Path(self.temp.name)/"target.zip"
    def test_signed_layout_exact_gross_and_duplicate_trace(self):
        before=self.source.read_bytes()
        plan=prepare(self.snap,"dmy","NGN")
        report=export_bundle(plan,self.out,confirm_bank_account=True,ack_duplicate_hints=True)
        self.assertEqual((report["source_row_count"],report["gross_in_minor"],report["gross_out_minor"],report["net_minor"]),(4,1000000,350050,649950))
        self.assertEqual(report["duplicate_hints_retained"],1)
        self.assertEqual(verify_bundle(self.out)["export_row_count"],4)
        with zipfile.ZipFile(self.out) as z:
            data=list(csv.reader(io.StringIO(z.read("transactions.csv").decode())))
            self.assertEqual(data[0],["Date","Description","Amount"])
            self.assertEqual([row[2] for row in data[1:]],["10000.00","-2500.50","-500.00","-500.00"])
            self.assertEqual(data[3],data[4])
            doc=json.loads(z.read("reconciliation.json"));self.assertEqual([t["source_row"] for t in doc["trace"]],[2,3,4,5])
            self.assertNotIn(str(self.source),json.dumps(doc))
        self.assertEqual(self.source.read_bytes(),before)
        if os.name=="posix":self.assertEqual(self.out.stat().st_mode&0o777,0o600)
    def test_confirmation_duplicate_mutation_and_no_overwrite(self):
        plan=prepare(self.snap,"dmy","NGN")
        with self.assertRaisesRegex(ValueError,"bank account"):export_bundle(plan,self.out)
        plan.report["duplicate_hints_retained"]=0
        with self.assertRaisesRegex(ValueError,"duplicates"):export_bundle(plan,self.out,confirm_bank_account=True)
        self.assertFalse(self.out.exists())
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):export_bundle(plan,self.out,confirm_bank_account=True,ack_duplicate_hints=True)
        self.assertEqual(self.out.read_bytes(),b"existing")
    def test_dual_zero_mixed_and_mismatch_refused(self):
        for row in [replace(self.rows[0],debit=1),replace(self.rows[0],credit=0),replace(self.rows[0],credit=-1)]:
            snap=ReviewSnapshot.capture(self.source,[row],None,{})
            with self.assertRaises(ValueError):prepare(snap,"dmy","NGN")
        with self.assertRaises(ValueError):prepare(self.snap,"dmy","USD")
        checks={r.source_row:BalanceCheck("mismatch" if i==0 else "match") for i,r in enumerate(self.rows)}
        with self.assertRaisesRegex(ValueError,"mismatches"):prepare(ReviewSnapshot.capture(self.source,self.rows,checks,{}),"dmy","NGN")
        row=replace(self.rows[0],currency="KWD")
        with self.assertRaisesRegex(ValueError,"decimal places"):prepare(ReviewSnapshot.capture(self.source,[row],None,{}),"dmy","KWD")
    def test_mdy_and_formula_safe_description(self):
        row=replace(self.rows[0],date="2027-02-13",description="=SUM(1,2)",currency="USD",credit=123)
        snap=ReviewSnapshot.capture(self.source,[row],None,{})
        plan=prepare(snap,"mdy","USD")
        self.assertEqual(plan.rows[0],("02/13/2027","'=SUM(1,2)","1.23"))
        self.assertEqual(preview(plan)["escaped_descriptions"],1)
        export_bundle(plan,self.out,confirm_bank_account=True)
        self.assertEqual(verify_bundle(self.out)["gross_in_minor"],123)
    def test_changed_csv_and_forged_totals_refused(self):
        export_bundle(prepare(self.snap,"dmy","NGN"),self.out,confirm_bank_account=True,ack_duplicate_hints=True)
        with zipfile.ZipFile(self.out) as z:files={n:z.read(n) for n in z.namelist()}
        for case in ("checksum","totals","trace"):
            payload=dict(files);doc=json.loads(payload["reconciliation.json"])
            if case=="checksum":payload["transactions.csv"]+=b"bad"
            elif case=="totals":doc["gross_in_minor"]+=1;payload["reconciliation.json"]=json.dumps(doc).encode()
            else:doc["trace"][0]["signed_minor"]+=1;payload["reconciliation.json"]=json.dumps(doc).encode()
            path=Path(self.temp.name)/(case+".zip")
            with zipfile.ZipFile(path,"w") as z:
                for name,raw in payload.items():
                    info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=0o100600<<16;z.writestr(info,raw)
            with self.subTest(case=case),self.assertRaises(ValueError):verify_bundle(path)
    def test_cli_preview_export_and_verify(self):
        args=[str(self.source),"--profile","split","--date-format","dmy","--target-date","dmy","--confirm-currency","NGN"]
        self.assertEqual(main(args+["--preview"]),0)
        self.assertFalse(self.out.exists())
        self.assertEqual(main(args+[str(self.out),"--confirm-bank-account","--ack-duplicates"]),0)
        self.assertEqual(main([str(self.out),"--verify"]),0)

if __name__=="__main__":unittest.main()
