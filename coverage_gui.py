"""GTK statement coverage dialog; comparison is separate from statement export."""
from pathlib import Path
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,secondary_button
from coverage_review import (FIELDS,parse_controls,evaluate,display_value,display_difference,
                             verify_report,save_report,save_table,load_report)
from statement_toolkit import format_amount

TITLES={"row_count":"Transaction count","gross_credits":"Gross money in","gross_debits":"Gross money out",
        "opening_balance":"Opening balance","closing_balance":"Closing balance","pdf_pages":"Transaction-bearing pages",
        "net_from_balances":"Closing − opening"}
STATUS={"differences_found":"Differences found",
        "limited_checks_agree":"Limited checks agree",
        "supplied_coverage_controls_agree":"Supplied coverage controls agree"}

class CoverageDialog(Gtk.Dialog):
    def __init__(self,parent,snapshot,report,on_update):
        super().__init__(title="Check statement coverage",transient_for=parent,modal=True)
        self.set_default_size(1050,560);self.snapshot=snapshot;self.report=None;self.on_update=on_update;self._updating=False
        self.add_button("Close",Gtk.ResponseType.CLOSE)
        area=self.get_content_area();area.set_border_width(12);area.set_spacing(8)
        heading=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
        heading.pack_start(label("STATEMENT REVIEW / INDEPENDENT CONTROLS","naija-eyebrow"),False,False,0)
        heading.pack_start(label("Check against the original statement","naija-title",wrap=True),False,False,0)
        heading.pack_start(label("Enter only counts, totals and page numbers observed independently on the original. Do not copy figures from this app; leave unavailable controls blank.","naija-muted",wrap=True),False,False,0)
        area.pack_start(heading,False,False,0)
        body=Gtk.Box(spacing=10);area.pack_start(body,True,True,0)
        left=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7),"naija-panel");left.set_size_request(320,-1);body.pack_start(left,False,False,0)
        left.pack_start(label("Source controls · "+snapshot.currency,"naija-section-title"),False,False,0)
        scope="Selected currency group only" if '"group_scope"' in snapshot.recipe_json else "All rows of selected snapshot"
        left.pack_start(label(scope,"naija-muted",wrap=True),False,False,0)
        grid=Gtk.Grid(column_spacing=8,row_spacing=7);left.pack_start(grid,False,False,0)
        self.entries={};has_pages=all(r.origin_page is not None for r in snapshot.rows)
        for i,k in enumerate(FIELDS):
            if k=="pdf_pages" and not has_pages:continue
            lab=label(TITLES[k]);grid.attach(lab,0,i,1,1)
            ent=Gtk.Entry();ent.set_width_chars(14);ent.set_hexpand(True);ent.set_max_length(2048 if k=="pdf_pages" else 32);ent.get_accessible().set_name(TITLES[k])
            ent.set_placeholder_text("e.g. 1,3-5" if k=="pdf_pages" else "Optional")
            grid.attach(ent,1,i,1,1);lab.set_mnemonic_widget(ent);self.entries[k]=ent
            ent.connect("changed",self.invalidate)
        self.style=Gtk.ComboBoxText();self.style.append("period","1,234.56");self.style.append("comma","1.234,56");self.style.set_active_id("period")
        self.style.connect("changed",self.invalidate);grid.attach(label("Number convention"),0,len(FIELDS),1,1);grid.attach(self.style,1,len(FIELDS),1,1)
        hint=label("Page list means pages containing transactions, not cover pages. Opening and closing must be supplied together.","naija-muted",wrap=True);hint.set_max_width_chars(42);left.pack_start(hint,False,False,0)
        self.check_button=primary_button("Compare controls",lambda _:self.calculate());left.pack_start(self.check_button,False,False,0)
        self.clear_button=secondary_button("Clear controls",lambda _:self.clear());left.pack_start(self.clear_button,False,False,0)
        if snapshot.source==(Path(__file__).resolve().parent/"examples"/"synthetic-coverage-missing.csv").resolve():
            left.pack_start(secondary_button("Use fictional original controls",lambda _:self.load_fictional_controls()),False,False,0)

        right=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7),"naija-panel");right.set_hexpand(True);body.pack_start(right,True,True,0)
        right.pack_start(label("Comparison results","naija-section-title"),False,False,0)
        self.status=label("No controls checked.","naija-card-value",wrap=True);right.pack_start(self.status,False,False,0)
        self.explanation=label("An agreeing net movement alone cannot establish that all rows are present.","naija-muted",wrap=True);right.pack_start(self.explanation,False,False,0)
        self.store=Gtk.ListStore(str,str,str,str,str);view=styled(Gtk.TreeView(model=self.store),"naija-table")
        for i,title in enumerate(("Control","Original","Imported","Difference","Result")):
            cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END);cell.set_property("ypad",6)
            col=Gtk.TreeViewColumn(title,cell,text=i);col.set_resizable(True);col.set_min_width(100 if i==0 else 75);view.append_column(col)
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(155);sc.add(view);right.pack_start(sc,True,True,0)
        self.missing=label("","naija-muted",wrap=True);right.pack_start(self.missing,False,False,0)
        buttons=Gtk.Box(spacing=6);right.pack_start(buttons,False,False,0)
        self.save=primary_button("Save coverage report",self.save_dialog);buttons.pack_end(self.save,False,False,0)
        self.restore=secondary_button("Load saved check",self.restore_dialog);buttons.pack_end(self.restore,False,False,0)
        area.pack_start(label("Coverage controls are user-supplied comparisons, not certification. Missing offsetting entries, altered exports or an incorrect source count may still escape detection. Reports contain financial aggregates but no descriptions/references.","naija-muted",wrap=True),False,False,0)
        self.save.set_sensitive(False)
        if report is not None:
            try:self.present(verify_report(snapshot,report),fill=True)
            except ValueError:self.invalidate()
        self.show_all()
    def invalidate(self,*_):
        if self._updating:return
        self.report=None;self.store.clear();self.status.set_text("Controls not checked");self.explanation.set_text("Compare values entered from the original; no current coverage result.");self.missing.set_text("");self.save.set_sensitive(False);self.on_update(None)
    def clear(self):
        for e in self.entries.values():e.set_text("")
        self.invalidate()
    def set_inputs(self,values,style="period"):
        self._updating=True
        for k,e in self.entries.items():e.set_text(values.get(k,""))
        self.style.set_active_id(style);self._updating=False;self.invalidate()
    def load_fictional_controls(self):
        self.set_inputs({"row_count":"3","gross_credits":"500.00","gross_debits":"1100.00",
                         "opening_balance":"10000.00","closing_balance":"9400.00","pdf_pages":"1-2"})
        return self.calculate()
    def calculate(self):
        self.invalidate()
        try:
            controls=parse_controls({k:e.get_text() for k,e in self.entries.items()},self.snapshot.currency,self.style.get_active_id())
            report=evaluate(self.snapshot,controls)
        except ValueError as exc:self.status.set_text("Check the inputs");self.explanation.set_text(str(exc));return False
        self.present(report);return True
    def present(self,report,fill=False):
        self.report=report
        if fill:
            self._updating=True
            for k,e in self.entries.items():
                v=report["controls"].get(k);e.set_text("" if v is None else display_value(k,v,self.snapshot.currency))
            self.style.set_active_id("period");self._updating=False
        self.store.clear()
        for c in report["checks"]:
            key=c["control"];short={"row_count":"Transactions","gross_credits":"Money in","gross_debits":"Money out","pdf_pages":"PDF pages","net_from_balances":"Balance change"};self.store.append([short[key],display_value(key,c["expected"],self.snapshot.currency),display_value(key,c["observed"],self.snapshot.currency),
                display_difference(key,c["difference"],self.snapshot.currency),"Agrees" if c["result"]=="agrees" else "DIFFERS"])
        self.status.set_text(STATUS[report["status"]])
        text={"differences_found":"At least one source control differs. Investigate missing, duplicated or misread entries before relying on totals.",
              "limited_checks_agree":"The supplied checks agree, but important controls are absent. Matching opening/closing balances alone do not detect offsetting missing transactions.",
              "supplied_coverage_controls_agree":"Count and gross controls agree for the selected snapshot. This is stronger evidence, but not proof of completeness."}
        self.explanation.set_text(text[report["status"]])
        missing=report["missing_recommended_controls"]
        self.missing.set_text("Not supplied: "+", ".join(TITLES[k] for k in missing) if missing else "Recommended controls supplied. Independent verification still required.")
        self.save.set_sensitive(True);self.on_update(report)
    def export_preview(self,path):
        if self.report is None:raise ValueError("Compare controls first")
        return (save_table if Path(path).suffix.lower()==".csv" else save_report)(self.snapshot,self.report,path)
    def load_preview(self,path):
        report=load_report(self.snapshot,path);self.present(report,fill=True);return report
    def save_dialog(self,*_):
        if self.report is None:return
        dlg=Gtk.FileChooserDialog(title="Save private statement coverage report",parent=self,action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new file",Gtk.ResponseType.ACCEPT);dlg.set_current_name("statement-coverage.json")
        dlg.set_extra_widget(label("Use .json for later restoration or .csv for spreadsheet review.","naija-muted",wrap=True))
        response=dlg.run();name=dlg.get_filename();dlg.destroy()
        if response!=Gtk.ResponseType.ACCEPT or not name:return
        try:self.export_preview(Path(name))
        except (OSError,ValueError) as exc:self.explanation.set_text(str(exc))
        else:self.explanation.set_text("Saved private coverage report with source controls and aggregate results. Use JSON to restore the review.")
    def restore_dialog(self,*_):
        dlg=Gtk.FileChooserDialog(title="Open an existing coverage report",parent=self,action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Load report",Gtk.ResponseType.ACCEPT)
        response=dlg.run();name=dlg.get_filename();dlg.destroy()
        if response!=Gtk.ResponseType.ACCEPT or not name:return
        try:self.load_preview(Path(name))
        except (OSError,ValueError) as exc:self.explanation.set_text(str(exc))
