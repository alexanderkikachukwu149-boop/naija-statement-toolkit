"""Match suggestion view, embedded within exact comparison workspace."""
from pathlib import Path
import csv
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,secondary_button,metric_cards
from match_suggestions import suggest,filter_suggestions,export_suggestions,STATUS
from statement_toolkit import format_amount,source_location
LIMIT=100

class SuggestionsPanel(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        self.report=None;self.result=None;self.visible_items=[]
        rule=styled(Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=8),"naija-panel")
        rule.pack_start(label("Exact debit + credit amounts · unresolved rows only","naija-section-title",wrap=True),True,True,0)
        rule.pack_start(label("Date window ± days","naija-muted"),False,False,0)
        self.window=Gtk.SpinButton.new_with_range(0,7,1);self.window.set_value(1)
        self.window.get_accessible().set_name("Maximum date difference, days")
        rule.pack_start(self.window,False,False,0)
        self.run=primary_button("Find candidates",lambda _:self.preview());rule.pack_end(self.run,False,False,0)
        self.pack_start(rule,False,False,0)
        cards,self.metrics=metric_cards([("candidate","REVIEW CANDIDATES","Mutually unique; not matched","naija-net-card"),
            ("ambiguous","AMBIGUOUS","Competing possibilities","naija-review-card"),
            ("none","NO CANDIDATE","Within selected window",""),("withheld","WITHHELD","Duplicate/reference hints","")],compact=True)
        self.pack_start(cards,False,False,0)
        self.status=label("Select the date window, then find candidates. Original comparison results remain unchanged.","naija-muted",wrap=True)
        self.pack_start(self.status,False,False,0)
        toolbar=Gtk.Box(spacing=6);self.pack_start(toolbar,False,False,0)
        self.search=Gtk.SearchEntry();self.search.set_placeholder_text("Search source reference or finding");self.search.set_hexpand(True)
        toolbar.pack_start(self.search,True,True,0)
        self.filter=Gtk.ComboBoxText()
        for k,t in [("all","All unresolved rows"),("a","Source A"),("b","Source B"),*STATUS.items()]:self.filter.append(k,t)
        self.filter.set_active_id("all");toolbar.pack_start(self.filter,False,False,0)
        self.save=primary_button("Export suggestions",self.save_dialog);self.save.set_sensitive(False)
        toolbar.pack_end(self.save,False,False,0)
        self.store=Gtk.ListStore(*([str]*7));self.view=styled(Gtk.TreeView(model=self.store),"naija-table")
        for index,name in enumerate(["Finding","Source","Date","Reference","Net","Options","Example rows"]):
            renderer=Gtk.CellRendererText();renderer.set_property("ellipsize",Pango.EllipsizeMode.END);renderer.set_property("ypad",5)
            if index==4:renderer.set_property("xalign",1.0)
            col=Gtk.TreeViewColumn(name,renderer,text=index);col.set_min_width([160,90,90,105,90,70,155][index])
            col.set_resizable(True)
            if index==6:col.set_expand(True)
            self.view.append_column(col)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.set_min_content_height(100);scroll.add(self.view);self.pack_start(scroll,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector")
        inspector.pack_start(label("WHY THIS WAS SUGGESTED","naija-eyebrow"),False,False,0)
        self.detail=label("Select a finding to inspect its reason and example source rows.",wrap=True);self.detail.set_selectable(True)
        inspector.pack_start(self.detail,False,False,0);self.pack_start(inspector,False,False,0)
        self.pack_start(label("One finding per unresolved source row; reciprocal suggestions can describe the same candidate pair. No automatic pairing, deletion or reconciliation certification.","naija-muted",wrap=True),False,False,0)
        self.window.connect("value-changed",self.invalidate)
        self.filter.connect("changed",self.render);self.search.connect("search-changed",self.render)
        self.view.get_selection().connect("changed",self.inspect)

    def set_report(self,report):
        self.report=report;self.run.set_sensitive(report is not None);self.invalidate()

    def invalidate(self,*_):
        self.result=None;self.visible_items=[];self.store.clear();self.save.set_sensitive(False)
        self.save.set_label("Export suggestions")
        for v in self.metrics.values():v.set_text("—")
        self.detail.set_text("Select a finding to inspect its reason and example source rows.")
        self.status.set_text("Choose the date window, then find candidates." if self.report else "Compare two snapshots first.")

    def preview(self):
        if self.report is None:return False
        try:self.result=suggest(self.report,self.window.get_value_as_int())
        except ValueError as exc:self.status.set_text(f"Cannot suggest: {exc}");return False
        for key,value in self.metrics.items():value.set_text(str(self.result.counts[key]))
        self.filter.set_active_id("all");self.search.set_text("");self.render()
        self.save.set_label(f"Export all {len(self.result.results)} findings");self.save.set_sensitive(True)
        return True

    def render(self,*_):
        self.store.clear();self.visible_items=[]
        if self.result is None:return
        items=filter_suggestions(self.result,self.filter.get_active_id(),self.search.get_text())
        self.visible_items=items[:LIMIT];currency=self.result.report.a.currency
        for item in self.visible_items:
            r=item.row;other="B" if item.side=="a" else "A"
            sample=", ".join(f"{other}:{x.source_row}" for x in item.examples) or "—"
            self.store.append([STATUS[item.status],f"{item.side.upper()}:{r.source_row}",r.date,r.reference[:100],
                format_amount(r.credit-r.debit,currency),str(item.count),sample])
        self.status.set_text(f"{len(self.visible_items)} shown / {len(items)} matched · {len(self.result.results)} total unresolved-source findings · ±{self.result.window_days} day(s)")

    def inspect(self,selection):
        model,itr=selection.get_selected()
        if itr is None:self.detail.set_text("Select a finding to inspect its reason and example source rows.");return
        item=self.visible_items[model.get_path(itr).get_indices()[0]]
        other="B" if item.side=="a" else "A"
        examples="; ".join(f"{other}: {source_location(r)} · {r.date} · {r.reference[:45] or 'no reference'}" for r in item.examples)
        self.detail.set_text(f"{item.side.upper()}: {source_location(item.row)} · {item.reason}"+("\n"+examples if examples else ""))

    def export_preview(self,path):
        if self.result is None:raise ValueError("run suggestions first")
        export_suggestions(self.result,path)

    def save_dialog(self,*_):
        if self.result is None:return
        dlg=Gtk.FileChooserDialog(title="Save complete suggestion report (not matches)",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("unresolved-match-suggestions.csv")
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:self.export_preview(Path(path))
            except (ValueError,OSError,csv.Error) as exc:self.status.set_text(f"Not saved: {exc}")
            else:self.status.set_text(f"Saved {len(self.result.results)} unresolved-source findings. No matches applied.")
