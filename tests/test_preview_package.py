"""Private packaging and local-only launcher safety, using synthetic temporary files."""
import os,stat,tempfile,unittest,zipfile,subprocess,sys
from pathlib import Path
from build_preview import build_preview,verify_preview,read_manifest,safe_name,zip_entry
from desktop_launcher import content,install
ROOT=Path(__file__).resolve().parents[1]

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)/"source";self.root.mkdir()
        (self.root/"examples").mkdir();(self.root/"README.md").write_text("Fictional only")
        (self.root/"examples"/"synthetic.csv").write_text("Date,Amount\n2027-01-01,1\n")
        (self.root/"release_manifest.txt").write_text("README.md\nexamples/synthetic.csv\nrelease_manifest.txt\n")
        self.out=Path(self.temp.name)/"first.zip"
    def test_deterministic_and_private_excludes_unlisted(self):
        (self.root/"private.csv").write_text("private not included")
        build_preview(self.out,self.root);other=self.out.with_name("second.zip");build_preview(other,self.root)
        self.assertEqual(self.out.read_bytes(),other.read_bytes());self.assertEqual(verify_preview(self.out,self.root,True)["files"],3)
        with zipfile.ZipFile(self.out) as z:self.assertNotIn("private.csv",z.namelist())
        if os.name=="posix":self.assertEqual(self.out.stat().st_mode&0o777,0o600)
        with self.assertRaises(FileExistsError):build_preview(self.out,self.root)
    def test_source_changed_and_archive_tamper_refused(self):
        build_preview(self.out,self.root)
        (self.root/"README.md").write_text("Changed")
        with self.assertRaisesRegex(ValueError,"differs"):verify_preview(self.out,self.root,True)
        with zipfile.ZipFile(self.out) as z:files={n:z.read(n) for n in z.namelist()}
        bad=self.out.with_name("tamper.zip");files["README.md"]=b"altered"
        with zipfile.ZipFile(bad,"w") as z:
            for name,data in files.items():zip_entry(z,name,data)
        with self.assertRaisesRegex(ValueError,"Checksum mismatch"):verify_preview(bad,self.root)
    def test_extra_or_duplicate_entries_refused(self):
        build_preview(self.out,self.root)
        with zipfile.ZipFile(self.out,"a") as z:zip_entry(z,"extra.csv",b"extra")
        with self.assertRaisesRegex(ValueError,"Unexpected"):verify_preview(self.out,self.root)
    def test_invalid_manifest_and_symlink(self):
        for name in ("../escape","/abs","docs/../x","docs/.git/config","private.csv","docs//x"):
            with self.assertRaises(ValueError):safe_name(name)
        target=self.root/"README.md";target.unlink();target.symlink_to(self.root/"examples"/"synthetic.csv")
        with self.assertRaisesRegex(ValueError,"Symlinks"):build_preview(self.out,self.root)
        self.assertFalse(self.out.exists())
    def test_current_manifest_only_approved_files(self):
        names=read_manifest(ROOT)
        self.assertIn("naija.py",names);self.assertIn("docs/quickstart.md",names);self.assertIn("release_manifest.txt",names)
        self.assertTrue(all((ROOT/n).is_file() for n in names))

class LauncherTests(unittest.TestCase):
    def test_launcher_path_spaces_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"project with spaces";root.mkdir();(root/"naija.py").write_text("# fictional")
            (root/"assets").mkdir();(root/"assets/naija-mark.svg").write_text("<svg/>")
            text=content(root,sys.executable);self.assertIn('"'+str(root/"naija.py")+'" gui',text);self.assertIn("Terminal=false",text)
            dest=Path(d)/"applications"/"preview.desktop";install(dest,root,sys.executable)
            self.assertEqual(dest.read_text(),text)
            with self.assertRaises(FileExistsError):install(dest,root,sys.executable)
            self.assertEqual(dest.read_text(),text)
    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            env={**os.environ,"XDG_DATA_HOME":d}
            r=subprocess.run([sys.executable,str(ROOT/"desktop_launcher.py"),"--dry-run"],env=env,capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn("No changes made",r.stdout);self.assertEqual(list(Path(d).iterdir()),[])
if __name__=="__main__":unittest.main()
