import tempfile,unittest,csv,json,subprocess,sys
from pathlib import Path
from statement_toolkit import normalize_custom,summary_report
ROOT=Path(__file__).resolve().parents[1]
DATA="Day,Text,Value,Ref,Ccy\n2027-01-01,Fictional job,5000,R1,NGN\n2027-01-01,Fictional job,5000,R1,USD\n2027-01-02,Fictional purchase,-25,R2,USD\n"
MAP={"date":"Day","description":"Text","amount":"Value","reference":"Ref","currency":"Ccy","statement_currency":"NGN","positive_means":"credit","ignore":[],"date_format":"iso"}
class GroupTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);self.d=Path(self.dir.name)
        self.source=self.d/"source.csv";self.source.write_text(DATA)
    def test_groups_preserve_scope_and_line(self):
        groups=normalize_custom(self.source,"iso",MAP,group_currencies=True)
        self.assertEqual(set(groups),{"NGN","USD"});self.assertEqual([r.source_row for r in groups["USD"]],[3,4])
        self.assertEqual(summary_report(groups["NGN"])["net_movement"],"5000.00")
        self.assertEqual(summary_report(groups["USD"])["net_movement"],"4975.00")
        self.assertFalse(any(r.possible_duplicate for g in groups.values() for r in g))
        with self.assertRaises(ValueError):normalize_custom(self.source,"iso",MAP)
    def test_unknown_currency_and_no_mapped_column_refused(self):
        self.source.write_text(DATA.replace("USD","XYZ"))
        with self.assertRaisesRegex(ValueError,"currency"):normalize_custom(self.source,"iso",MAP,group_currencies=True)
        m={k:v for k,v in MAP.items() if k!="currency"};m["ignore"]=["Ccy"];m["confirm_currency"]=True
        with self.assertRaisesRegex(ValueError,"explicit mapped currency"):normalize_custom(self.source,"iso",m,group_currencies=True)
    def test_cli_preview_and_group_only_report(self):
        path=self.d/"mapping.json";path.write_text(json.dumps(MAP))
        cmd=[sys.executable,str(ROOT/"naija.py"),"group",str(self.source),"--mapping",str(path),"--date-format","iso"]
        r=subprocess.run(cmd+["--preview"],capture_output=True,text=True,check=True)
        self.assertEqual(len(json.loads(r.stdout)["groups"]),2)
        out=self.d/"usd.csv";subprocess.run(cmd+[str(out),"--currency","USD"],check=True,capture_output=True)
        with out.open(newline="") as f:rows=list(csv.DictReader(f))
        self.assertEqual([item["currency"] for item in rows],["USD","USD"])
if __name__=="__main__":unittest.main()
