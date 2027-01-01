"""Real GTK accounting export smoke using only fictional examples."""
import sys,tempfile,unittest,zipfile,csv,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
from toolkit_gui import ToolkitWindow,ROOT
from accounting_export import verify_bundle

def main():
    w=ToolkitWindow();w.show_all()
    assert not w.save_accounting.get_sensitive()
    src=ROOT/"examples/synthetic-split.csv";before=src.read_bytes()
    w.profile.set_active_id("split");w.date_format.set_active_id("dmy")
    w.file.set_filename(str(src));assert w.preview()
    w.nav_review();assert w.save_accounting.get_sensitive()
    w.review_filter.set_active_id("duplicates")
    assert len(w.rows)==4
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"fictional-target.zip"
        try:w.export_accounting_preview(out,"dmy",True,False)
        except ValueError as exc:assert "duplicates" in str(exc)
        else:raise AssertionError("duplicate acknowledgement required")
        assert not out.exists()
        r=w.export_accounting_preview(out,"dmy",True,True)
        assert r["export_row_count"]==4 and r["gross_out_minor"]==350050
        assert verify_bundle(out)["source_row_count"]==4
        with zipfile.ZipFile(out) as z:assert len(list(csv.reader(io.StringIO(z.read("transactions.csv").decode()))))==5
        w.coverage_report={"status":"differences_found"}
        try:w.export_accounting_preview(Path(d)/"blocked.zip","dmy",True,True)
        except ValueError as exc:assert "coverage differences" in str(exc)
        else:raise AssertionError("coverage mismatch must block")
        assert not (Path(d)/"blocked.zip").exists()
    assert src.read_bytes()==before
    w.destroy();print("GTK accounting export: full snapshot, duplicate acknowledgement, trace and coverage refusal verified.")
if __name__=="__main__":main()
