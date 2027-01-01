"""Actual mixed-currency group selection, export and evidence scope."""
import sys,tempfile,json,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from toolkit_gui import ToolkitWindow
from gi.repository import Gtk
from evidence_pack import verify_pack
def main():
    w=ToolkitWindow();w.show_all()
    try:
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);source=d/"mixed.csv";source.write_text("Day,Text,Value,Ref,Ccy\n2027-01-01,Fictional local,5000,N1,NGN\n2027-01-02,Fictional other,25,U1,USD\n")
            m=d/"mapping.json";m.write_text(json.dumps({"date":"Day","description":"Text","amount":"Value","reference":"Ref","currency":"Ccy","statement_currency":"NGN","positive_means":"credit","ignore":[],"date_format":"iso"}))
            w.nav_import();w.profile.set_active_id("custom");w.file.set_filename(str(source));w.file_changed();assert w.apply_template(m)
            assert not w.preview() and w.group_button.get_visible()
            assert w.preview_currency_groups() and w.group_select.get_active_id()=="NGN"
            assert w.metric_labels["net_movement"].get_text()=="NGN 5,000.00"
            assert "Selected currency group" in w.metric_notes["credits"].get_text()
            assert w.group_bar.get_visible() and len(w.rows)==1 and not w.checks
            w.group_select.set_active_id("USD");assert w.metric_labels["net_movement"].get_text()=="USD 25.00" and w.rows[0].source_row==3
            assert "USD group only" in w.status.get_text()
            out=d/"usd.csv";w.export_preview(out)
            with out.open(newline="") as f:item=next(csv.DictReader(f))
            assert item["currency"]=="USD"
            summary=d/"usd.json";w.export_summary_preview(summary)
            assert json.loads(summary.read_text())["review_scope"]=="selected_currency_group"
            w.open_journal();j=w.pages["journal"]
            assert json.loads(j.journal.snapshot.recipe_json)["group_scope"]["group_currency"]=="USD"
            package=d/"evidence.zip";j.export_pack_preview(package);assert verify_pack(package)["currency"]=="USD"
            w.back_button.clicked();w.group_select.set_active_id("NGN")
            assert w.group_currency=="NGN" and len(w.rows)==1
            assert w.load_intl_demo() and w.currency_groups is None and not w.group_bar.get_visible()
    finally:w.destroy()
    print("GTK currency groups: explicit mapped currency, isolated totals, source line/export scope, journal/evidence scope, no FX passed.")
if __name__=="__main__":main()
