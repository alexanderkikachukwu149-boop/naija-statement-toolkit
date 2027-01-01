"""Synthetic GUI dialog smoke test. Run with GTK 3 on an active desktop."""
import csv
import tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, GLib
from toolkit_gui import ToolkitWindow, ROOT

def main(utf16=False):
    w=ToolkitWindow()
    w.profile.set_active_id("custom")
    w.date_format.set_active_id("dmy")
    p=ROOT/"examples/synthetic-custom.csv"
    temp=None
    if utf16:
        temp=tempfile.TemporaryDirectory()
        original_text=p.read_text(encoding="utf-8-sig")
        p=Path(temp.name)/"fictional-utf16.csv"
        p.write_text(original_text,encoding="utf-16")
    w.file.set_filename(str(p))
    original=p.read_bytes()
    state={"mapped":False,"ignored":False,"attempts":0,"error":None}
    def tick():
        state["attempts"]+=1
        dialogs=[x for x in Gtk.Window.list_toplevels() if isinstance(x,Gtk.Dialog) and x.get_visible()]
        try:
            for d in dialogs:
                if d.get_title()=="Explicit column mapping" and not state["mapped"]:
                    grid=next(x for x in d.get_content_area().get_children() if isinstance(x,Gtk.Grid))
                    for row,col in {0:0,1:1,2:5,3:3,4:2,6:4,7:6}.items():
                        grid.get_child_at(1,row).set_active_id(str(col))
                    state["mapped"]=True
                    d.response(Gtk.ResponseType.OK)
                elif d.get_title()=="Confirm unmapped columns" and not state["ignored"]:
                    state["ignored"]=True
                    d.response(Gtk.ResponseType.OK)
            if state["attempts"]>50:
                for d in dialogs:d.response(Gtk.ResponseType.CANCEL)
                return False
        except Exception as exc:
            state["error"]=repr(exc)
            for d in dialogs:d.response(Gtk.ResponseType.CANCEL)
            return False
        return not state["ignored"]
    GLib.timeout_add(100,tick)
    w.map_columns()
    assert not state["error"],state
    assert state["mapped"] and state["ignored"],state
    assert w.mapping["ignore"]==["Internal note"]
    w.order.set_active_id("oldest-first")
    assert w.preview()
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)/"new.csv"
        w.export_preview(out)
        with out.open(newline="") as f: rows=list(csv.DictReader(f))
        assert len(rows)==4 and rows[-1]["reported_balance_ngn"]=="783.10"
        assert rows[-1]["balance_status"]=="match"
    assert p.read_bytes()==original
    w.destroy()
    if temp is not None:temp.cleanup()
    print(("UTF-16: " if utf16 else "")+"GTK mapping dialog, ignore confirmation, preview, export and unchanged source verified.")
if __name__ == "__main__":
    main("--utf16" in sys.argv[1:])
