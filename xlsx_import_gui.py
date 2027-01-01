#!/usr/bin/env python3
"""Optional GTK interface for restricted local XLSX extraction."""
import argparse
import sys
import tempfile
import csv
import zipfile
from pathlib import Path

import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk

from desktop_style import apply_theme,styled,label as ui_label,header_bar,primary_button,secondary_button,metric_cards,focused_hero
from xlsx_import import list_sheets,read_table,export_table,TRACE
ROOT=Path(__file__).resolve().parent
ERRORS=(OSError,ValueError,zipfile.BadZipFile,RuntimeError,NotImplementedError,csv.Error)

class XlsxPanel(Gtk.Box):
    def __init__(self, on_continue=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.set_border_width(16)
        self.on_continue=on_continue
        self.last_export=None
        self.table,self.source=None,None
        box=self
        box.pack_start(focused_hero("Extract a statement table","Pick an exact worksheet and contiguous data range. Values only; no formula execution.","IMPORT TOOLS / XLSX EXTRACTOR"),False,False,0)
        self.inputs=Gtk.Expander(label="01  Import settings · workbook, sheet & range")
        self.inputs.set_expanded(True);box.pack_start(self.inputs,False,False,0)
        inputs=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7),"naija-panel");self.inputs.add(inputs)
        grid=Gtk.Grid(column_spacing=10,row_spacing=6);inputs.pack_start(grid,False,False,0)
        self.file=Gtk.FileChooserButton(title="Choose a local XLSX file",action=Gtk.FileChooserAction.OPEN)
        self.file.set_hexpand(True)
        ff=Gtk.FileFilter();ff.set_name("XLSX workbooks");ff.add_pattern("*.xlsx");ff.add_pattern("*.XLSX");self.file.add_filter(ff)
        self.sheet=Gtk.ComboBoxText()
        self.header=Gtk.SpinButton.new_with_range(1,1048575,1);self.header.set_value(1)
        self.last=Gtk.SpinButton.new_with_range(2,1048576,1);self.last.set_value(2)
        self.date=Gtk.Entry();self.date.set_placeholder_text("Optional exact header, e.g. Date")
        for n,(label,widget) in enumerate([("Workbook",self.file),("Worksheet",self.sheet),("Header row",self.header),
                                          ("Last data row",self.last),("Explicit Excel date column",self.date)]):
            lab=Gtk.Label(label=label);lab.set_xalign(0);lab.set_mnemonic_widget(widget);widget.get_accessible().set_name(label);grid.attach(lab,(n%2)*2,n//2,1,1);grid.attach(widget,(n%2)*2+1,n//2,1,1)
        controls=Gtk.Box(spacing=8);inputs.pack_start(controls,False,False,0)
        for label,cb in [("Load fictional workbook",lambda _:self.load_demo()),("Preview selected range",lambda _:self.preview()),
                         ("Clear",lambda _:self.clear())]:
            button=(primary_button if label=="Preview selected range" else secondary_button)(label,cb);controls.pack_start(button,False,False,0)
        self.save=primary_button("Export extracted CSV",self.save_dialog);self.save.set_sensitive(False)

        self.continue_button=primary_button("Review exported CSV",self.continue_to_review)
        self.continue_button.set_sensitive(False)

        cards,self.metrics=metric_cards([("rows","SELECTED DATA ROWS","Contiguous range only",""),("columns","SOURCE COLUMNS","No invented columns",""),("dates","CONVERTED DATES","Explicit Excel serials","naija-net-card")],compact=True)
        box.pack_start(cards,False,False,0)
        self.status=ui_label("Choose an XLSX workbook or load the fictional example.","naija-muted",wrap=True)
        self.status.set_xalign(0);self.status.set_line_wrap(True);self.status.set_selectable(True)
        box.pack_start(self.status,False,False,0)
        self.details=ui_label("","naija-muted",wrap=True);self.details.set_xalign(0);self.details.set_line_wrap(True);self.details.set_selectable(True)
        box.pack_start(self.details,False,False,0)
        actions=Gtk.Box(spacing=8);box.pack_start(actions,False,False,0)
        actions.pack_start(ui_label("02  Extracted table","naija-section-title"),True,True,0)
        actions.pack_start(self.save,False,False,0)
        if on_continue:actions.pack_start(self.continue_button,False,False,0)
        self.view=styled(Gtk.TreeView(),"naija-table")
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.add(self.view)
        box.pack_start(scroll,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector")
        inspector.pack_start(ui_label("SOURCE EVIDENCE","naija-eyebrow"),False,False,0)
        self.row_detail=ui_label("Select a row to see its original worksheet position.",wrap=True)
        self.row_detail.set_selectable(True);inspector.pack_start(self.row_detail,False,False,0);box.pack_start(inspector,False,False,0)
        self.view.get_selection().connect("changed",self.inspect_row)
        footer=Gtk.Label(label="The source is not changed. Rows outside the range are not imported. Numeric dates are converted only for the exact column you select. The CSV retains the worksheet row number. Export it, then continue to statement mapping.")
        footer.set_xalign(0);footer.set_line_wrap(True);box.pack_start(footer,False,False,0)
        self.file.connect("file-set",self.load_sheets)
        self.sheet.connect("changed",self.invalidate)
        self.header.connect("value-changed",self.invalidate)
        self.last.connect("value-changed",self.invalidate)
        self.date.connect("changed",self.invalidate)

    def invalidate(self,*_):
        self.table,self.source=None,None
        self.last_export=None
        self.continue_button.set_sensitive(False)
        self.view.set_model(None)
        for col in self.view.get_columns():self.view.remove_column(col)
        self.save.set_label("Export extracted CSV");self.save.set_sensitive(False)
        for value in self.metrics.values():value.set_text("—")
        self.status.set_text("Preview the selected worksheet and exact range before saving.")
        self.details.set_text("")
        self.inputs.set_expanded(True)
        self.row_detail.set_text("Select a row to see its original worksheet position.")

    def inspect_row(self,selection):
        model,itr=selection.get_selected()
        if itr is None:
            self.row_detail.set_text("Select a row to see its original worksheet position.");return
        self.row_detail.set_text(f"Worksheet: {self.sheet.get_active_id()} · original row {model[itr][0]} · header row {self.header.get_value_as_int()}\nThe exported CSV keeps this row trace for statement review.")

    def load_sheets(self,*_):
        self.invalidate()
        self.sheet.remove_all()
        self.date.set_text("")
        name=self.file.get_filename()
        if not name:return False
        try:sheets=list_sheets(Path(name))
        except ERRORS as exc:
            self.status.set_text(f"Cannot inspect workbook: {exc}");return False
        for s in sheets:self.sheet.append(s.name,s.name+(" ("+s.visibility+")" if s.visibility!="visible" else ""))
        self.sheet.set_active(-1)
        self.status.set_text(f"{len(sheets)} worksheet(s). Explicitly select the worksheet, header and last data row.")
        return True

    def clear(self):
        self.file.unselect_all();self.load_sheets()

    def load_demo(self):
        self.file.set_filename(str(ROOT/"examples"/"synthetic-workbook.xlsx"))
        if not self.load_sheets():return False
        self.sheet.set_active_id("Fictional Statement");self.header.set_value(2);self.last.set_value(5);self.date.set_text("Date")
        return self.preview()

    def preview(self):
        self.invalidate()
        name=self.file.get_filename();sheet=self.sheet.get_active_id()
        if not name or sheet is None:
            self.status.set_text("Choose a workbook and exact worksheet first.");return False
        try:
            source=Path(name);date=self.date.get_text()
            table=read_table(source,sheet,self.header.get_value_as_int(),self.last.get_value_as_int(),[date] if date else [])
        except ERRORS as exc:
            self.status.set_text(f"Cannot extract this range: {exc}");return False
        self.table,self.source=table,source
        self.metrics["rows"].set_text(str(len(table.rows)))
        self.metrics["columns"].set_text(str(len(table.headers)))
        self.metrics["dates"].set_text(str(table.converted_dates))
        headers=[TRACE,*table.headers[:20]]
        model=Gtk.ListStore(*([str]*len(headers)))
        for index,label in enumerate(headers):
            renderer=Gtk.CellRendererText();renderer.set_property("ellipsize",3);renderer.set_property("ypad",5)
            col=Gtk.TreeViewColumn(label[:100],renderer,text=index);col.set_min_width(110);col.set_resizable(True);self.view.append_column(col)
        for number,data in table.rows[:100]:model.append([str(number),*(v[:300] for v in data[:20])])
        self.view.set_model(model)
        self.status.set_text(f"{len(table.rows)} selected data rows, {len(table.headers)} source columns, {table.converted_dates} explicitly converted numeric dates.")
        self.details.set_text(f"Showing {min(len(table.rows),100)} rows and {min(len(table.headers),20)} source columns; export contains every selected row and column plus worksheet-row trace.")
        self.save.set_label(f'Export {len(table.rows)} selected rows');self.save.set_sensitive(True);self.inputs.set_expanded(False);return True

    def export_preview(self,path):
        if self.table is None:raise ValueError("Preview the selected table first.")
        if path.resolve()==self.source.resolve():raise ValueError("Choose a different file from the original workbook.")
        if path.suffix.lower()!=".csv":raise ValueError("Choose a .csv destination.")
        export_table(self.table,path)
        self.last_export=path.resolve()
        self.continue_button.set_sensitive(self.on_continue is not None)

    def continue_to_review(self,*_):
        if self.last_export is not None and self.on_continue is not None:
            self.on_continue(self.last_export)

    def save_dialog(self,*_):
        if self.table is None:return
        dlg=Gtk.FileChooserDialog(title="Save separate extracted CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("extracted-statement.csv")
        result=dlg.run();path=dlg.get_filename();dlg.destroy()
        if result==Gtk.ResponseType.ACCEPT and path:
            try:self.export_preview(Path(path))
            except ERRORS as exc:self.details.set_text(f"Not saved: {exc}")
            else:self.details.set_text(f"Saved {len(self.table.rows)} selected rows. "+("Select Review exported CSV to continue in this workspace." if self.on_continue else "Open this CSV in Custom column mapping."))

class XlsxWindow(Gtk.Window):
    """Standalone CLI entry point, reusing the same workspace panel."""
    def __init__(self):
        super().__init__(title="Naija Statement Toolkit — Spreadsheet import")
        self.set_default_size(1040,650)
        apply_theme(self)
        self.set_titlebar(header_bar("Naija Statement Toolkit","Spreadsheet import"))
        self.panel=XlsxPanel()
        self.add(self.panel)

def self_test():
    window=XlsxWindow();w=window.panel
    try:
        assert w.load_demo()
        assert len(w.table.rows)==3 and w.table.converted_dates==3 and w.save.get_sensitive()
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"extracted.csv";w.export_preview(dest)
            with dest.open(newline="",encoding="utf-8") as f:items=list(csv.DictReader(f))
            assert len(items)==3 and items[0][TRACE]=="3" and items[0]["Date"]=="2027-01-01"
            try:w.export_preview(dest)
            except FileExistsError:pass
            else:raise AssertionError("existing destination overwritten")
        w.last.set_value(6)
        assert not w.save.get_sensitive() and w.table is None and not w.preview()
        w.last.set_value(5);assert w.preview()
        w.clear();assert w.table is None and not w.file.get_filename()
    finally:window.destroy()
    print("XLSX GTK smoke passed: sheet and range selection, date conversion, export, no overwrite and invalidation.")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--demo",action="store_true");p.add_argument("--self-test",action="store_true");a=p.parse_args(argv)
    if a.self_test:self_test();return 0
    w=XlsxWindow();w.connect("destroy",Gtk.main_quit);w.show_all()
    if a.demo:w.panel.load_demo()
    Gtk.main();return 0

if __name__=="__main__":sys.exit(main())
