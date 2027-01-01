#!/usr/bin/env python3
"""Optional GTK wallet-transfer review, completely local."""
import argparse
import csv
import sys
import tempfile
from pathlib import Path

import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk

from desktop_style import apply_theme,styled,label as ui_label,header_bar,primary_button,secondary_button,metric_cards,focused_hero
from statement_toolkit import ngn
from wallet_review import review_wallet, summarize_wallet, export_wallet

ROOT=Path(__file__).resolve().parent
LABELS={"candidate_success":"Candidate movement","failed_transfer":"Failed","unknown_status":"Unknown / unresolved status",
        "unrelated_account":"Unrelated account","self_transfer":"Self transfer",
        "repeated_reference":"Repeated reference","reference_conflict":"Conflicting reference"}

class WalletReviewPanel(Gtk.Box):
    def __init__(self, on_continue=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=10)
        self.set_border_width(16)
        self.on_continue=on_continue
        self.last_export=None
        self.rows,self.source=None,None
        box=self
        box.pack_start(focused_hero("Wallet transfer review","Documented Access Bank WaaS layout · fictional tests, not retail statement certification","IMPORT TOOLS / ACCOUNT PERSPECTIVE"),False,False,0)
        self.inputs=Gtk.Expander(label="01  Import settings · source, wallet & currency")
        self.inputs.set_expanded(True);box.pack_start(self.inputs,False,False,0)
        inputs=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7),"naija-panel");self.inputs.add(inputs)
        self.notice=ui_label("Choose the wallet whose inflows and outflows you want to review. No login, network, or credentials.","naija-muted",wrap=True)
        inputs.pack_start(self.notice,False,False,0)
        grid=Gtk.Grid(column_spacing=10,row_spacing=7);inputs.pack_start(grid,False,False,0)
        self.file=Gtk.FileChooserButton(title="Choose a local WaaS wallet CSV",action=Gtk.FileChooserAction.OPEN)
        ff=Gtk.FileFilter();ff.set_name("CSV files");ff.add_pattern("*.csv");ff.add_pattern("*.CSV")
        self.file.add_filter(ff);self.file.set_hexpand(True)
        self.account=Gtk.Entry();self.account.set_visibility(False);self.account.set_max_length(128)
        self.account.set_placeholder_text("Exact wallet identifier from file (not a password)")
        for n,(label,widget) in enumerate([("Local CSV file",self.file),("Wallet perspective",self.account)]):
            lab=Gtk.Label(label=label);lab.set_xalign(0);lab.set_mnemonic_widget(widget)
            widget.get_accessible().set_name(label)
            grid.attach(lab,0,n,1,1);grid.attach(widget,1,n,1,1)
        self.confirm=Gtk.CheckButton(label="I confirm all amounts in the file are NGN")
        inputs.pack_start(self.confirm,False,False,0)
        buttons=Gtk.Box(spacing=8);inputs.pack_start(buttons,False,False,0)
        for label,callback in [("Load fictional example",lambda _: self.load_demo()),("Review transfers",lambda _: self.preview()),
                               ("Clear",lambda _: self.clear())]:
            button=(primary_button if label=="Review transfers" else secondary_button)(label,callback);buttons.pack_start(button,False,False,0)
        self.save=primary_button("Export all source rows",self.save_dialog);self.save.set_sensitive(False)
        cards,self.metrics=metric_cards([("rows","SOURCE ROWS","All records retained",""),("candidate","CANDIDATE MOVEMENTS","Selected wallet perspective",""),("net","CANDIDATE NET","Not a bank balance","naija-net-card"),("withheld","WITHHELD FROM TOTALS","Investigate review reasons","naija-review-card")],compact=True)
        box.pack_start(cards,False,False,0)
        self.status=ui_label("Choose the source file and confirm the wallet perspective, or load the fictional example.","naija-muted",wrap=True)
        self.status.set_xalign(0);self.status.set_line_wrap(True);self.status.set_selectable(True)
        box.pack_start(self.status,False,False,0)
        self.details=ui_label("","naija-muted",wrap=True);self.details.set_xalign(0);self.details.set_line_wrap(True);self.details.set_selectable(True)
        box.pack_start(self.details,False,False,0)
        tools=Gtk.Box(spacing=7);box.pack_start(tools,False,False,0)
        tools.pack_start(ui_label("02  Transfer review","naija-section-title"),False,False,0)
        self.search=Gtk.SearchEntry();self.search.set_placeholder_text("Search reference, status or source line")
        self.search.set_hexpand(True);tools.pack_start(self.search,True,True,0)
        self.filter=Gtk.ComboBoxText()
        for key,caption in [("all","All transfers"),("withheld","Withheld only"),("candidate","Candidate movements")]:
            self.filter.append(key,caption)
        self.filter.set_active_id("all");tools.pack_start(self.filter,False,False,0)
        tools.pack_end(self.save,False,False,0)
        self.store=Gtk.ListStore(*([str]*9))
        self.view=view=styled(Gtk.TreeView(model=self.store),"naija-table")
        for i,name in enumerate(["Source line","Date","Reference","Amount NGN","Source status","Perspective","Review decision","Candidate debit","Candidate credit"]):
            render=Gtk.CellRendererText();render.set_property("ellipsize",3);render.set_property("ypad",5)
            if i in {3,7,8}:render.set_property("xalign",1.0)
            col=Gtk.TreeViewColumn(name,render,text=i)
            col.set_resizable(True);col.set_min_width(85 if i!=6 else 175); view.append_column(col)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.add(view)
        box.pack_start(scroll,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector")
        inspector.pack_start(ui_label("SOURCE EVIDENCE","naija-eyebrow"),False,False,0)
        self.row_detail=ui_label("Select a transfer to see its source line and review decision.",wrap=True)
        self.row_detail.set_selectable(True);inspector.pack_start(self.row_detail,False,False,0);box.pack_start(inspector,False,False,0)
        view.get_selection().connect("changed",self.inspect_row)
        self.search.connect("search-changed",self.render_rows);self.filter.connect("changed",self.render_rows)
        hint=Gtk.Label(label="Every source row remains in the report. Repeated or conflicting references, failures, unknown statuses and out-of-scope transfers are withheld from candidate totals. These totals are not a statement balance.")
        hint.set_xalign(0);hint.set_line_wrap(True);box.pack_start(hint,False,False,0)
        self.file.connect("file-set",self.file_changed)
        self.account.connect("changed",self.invalidate)
        self.confirm.connect("toggled",self.invalidate)

    def invalidate(self,*_):
        self.rows,self.source=None,None
        self.store.clear();self.save.set_label('Export all source rows');self.save.set_sensitive(False)
        for value in self.metrics.values():value.set_text("—")
        self.status.set_text("Review the selected file before saving.")
        self.details.set_text("")
        self.search.set_text("");self.filter.set_active_id("all")
        self.row_detail.set_text("Select a transfer to see its source line and review decision.")
        self.inputs.set_expanded(True)

    def file_changed(self,*_):
        self.account.set_text("");self.confirm.set_active(False)
        self.invalidate()

    def clear(self):
        self.file.unselect_all();self.file_changed()

    def load_demo(self):
        self.file.set_filename(str(ROOT/"examples"/"synthetic-waas.csv"))
        self.account.set_text("DEMO-WALLET-A");self.confirm.set_active(True)
        return self.preview()

    def preview(self):
        self.invalidate()
        name=self.file.get_filename()
        if not name:
            self.status.set_text("Choose a CSV file.");return False
        try:
            self.source=Path(name)
            rows=review_wallet(self.source,self.account.get_text(),self.confirm.get_active())
        except (OSError,ValueError,csv.Error,UnicodeError) as exc:
            self.status.set_text(f"Cannot review: {exc}");self.source=None
            return False
        self.rows=rows
        included=sum(r.included for r in rows)
        self.metrics["rows"].set_text(str(len(rows)))
        self.metrics["candidate"].set_text(str(included))
        self.metrics["net"].set_text("NGN "+ngn(sum(r.credit-r.debit for r in rows)))
        self.metrics["withheld"].set_text(str(len(rows)-included))
        self.status.set_text(summarize_wallet(rows))
        self.render_rows()
        self.save.set_label(f'Export all {len(rows)} rows');self.save.set_sensitive(True)
        self.inputs.set_expanded(False)
        return True

    def render_rows(self,*_):
        self.store.clear()
        if self.rows is None:return
        mode=self.filter.get_active_id()
        q=self.search.get_text().strip().casefold()
        rows=[r for r in self.rows if (mode=="all" or (mode=="withheld" and not r.included) or (mode=="candidate" and r.included))
              and (not q or q in " ".join([str(r.source_row),r.date,r.reference,r.status,r.direction,LABELS[r.review_status]]).casefold())]
        for r in rows[:100]:
            self.store.append([str(r.source_row),r.date,r.reference[:200],ngn(r.amount),r.status[:100],r.direction,
                               LABELS[r.review_status],ngn(r.debit) if r.included else "—",ngn(r.credit) if r.included else "—"])
        self.details.set_text(f"{min(len(rows),100)} shown / {len(rows)} matched · {len(self.rows)} total. Export always retains all source rows; references and narration may contain private information.")

    def inspect_row(self,selection):
        model,itr=selection.get_selected()
        if itr is None:
            self.row_detail.set_text("Select a transfer to see its source line and review decision.");return
        line=model[itr][0]
        row=next((r for r in (self.rows or []) if str(r.source_row)==line),None)
        if row is None:return
        explanation={"candidate_success":"Successful transfer in the chosen wallet perspective; included in candidate totals.",
          "failed_transfer":"Source status is FAILED; withheld from candidate totals.",
          "unknown_status":"Source status is not a confirmed success or failure; withheld.",
          "unrelated_account":"Neither side belongs to the selected wallet; withheld.",
          "self_transfer":"Both sides identify the selected wallet; no external movement counted.",
          "repeated_reference":"Repeated reference; compare with source before counting.",
          "reference_conflict":"Conflicting records share a reference; withheld pending review."}[row.review_status]
        self.row_detail.set_text(f"CSV line {line} · {row.reference[:100]} · {LABELS[row.review_status]}\n{explanation}")

    def export_preview(self,path):
        if self.rows is None:
            raise ValueError("Review a file first.")
        if path.resolve()==self.source.resolve():
            raise ValueError("Choose a different file from the source.")
        export_wallet(self.rows,path)

    def save_dialog(self,*_):
        if self.rows is None:return
        dlg=Gtk.FileChooserDialog(title="Save new wallet review CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new file",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("reviewed-wallet-transfers.csv")
        answer=dlg.run();path=dlg.get_filename();dlg.destroy()
        if answer==Gtk.ResponseType.ACCEPT and path:
            try:self.export_preview(Path(path))
            except (OSError,ValueError,csv.Error) as exc:self.details.set_text(f"Not saved: {exc}")
            else:self.details.set_text(f"Saved {len(self.rows)} source rows to a separate review CSV.")

class WalletReviewWindow(Gtk.Window):
    """Standalone CLI entry point, reusing the same workspace panel."""
    def __init__(self):
        super().__init__(title="Naija Statement Toolkit — Wallet transfer review")
        self.set_default_size(1030,650)
        apply_theme(self)
        self.set_titlebar(header_bar("Naija Statement Toolkit","Wallet transfer review"))
        self.panel=WalletReviewPanel()
        self.add(self.panel)

def self_test():
    window=WalletReviewWindow();w=window.panel
    try:
        assert w.load_demo() and len(w.rows)==11 and len(w.store)==11
        assert "896.55" in w.status.get_text() and "8 withheld" in w.status.get_text()
        w.filter.set_active_id("withheld");assert len(w.store)==8
        w.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
        assert "withheld" in w.row_detail.get_text()
        w.search.set_text("no matching fictional reference");w.render_rows();assert len(w.store)==0
        w.search.set_text("");w.filter.set_active_id("candidate");w.render_rows();assert len(w.store)==3
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"review.csv";w.export_preview(dest)
            with dest.open(newline="",encoding="utf-8") as f:rows=list(csv.DictReader(f))
            assert len(rows)==11 and rows[2]["candidate_debit_ngn"]==""
            assert rows[6]["review_status"]=="repeated_reference"
            assert "DEMO-WALLET" not in dest.read_text()
            try:w.export_preview(dest)
            except FileExistsError:pass
            else:raise AssertionError("existing report overwritten")
            try:w.export_preview(w.source)
            except ValueError:pass
            else:raise AssertionError("source overwrite allowed")
        w.account.set_text("DEMO-WALLET-B")
        assert not w.save.get_sensitive() and w.rows is None
        assert w.preview() and w.rows[0].direction=="outgoing"
        w.confirm.set_active(False)
        assert not w.save.get_sensitive() and not w.preview()
        w.clear();assert not w.file.get_filename()
    finally:window.destroy()
    print("Wallet GTK smoke passed: demo, 11-row export, no account columns or overwrite, perspective/currency invalidation.")

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo",action="store_true")
    p.add_argument("--self-test",action="store_true")
    a=p.parse_args(argv)
    if a.self_test:
        self_test();return 0
    w=WalletReviewWindow();w.connect("destroy",Gtk.main_quit);w.show_all()
    if a.demo:w.panel.load_demo()
    Gtk.main();return 0

if __name__=="__main__":
    sys.exit(main())
