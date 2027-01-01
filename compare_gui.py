"""Integrated GTK comparison workbench. Snapshots live in memory only."""
from pathlib import Path
import csv
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, Pango
from desktop_style import styled,label,primary_button,secondary_button,metric_cards,focused_hero
from statement_compare import Snapshot,compare,filter_entries,export_comparison,STATUSES,scope_status,SCOPE_LABELS
from statement_toolkit import normalize,format_amount,source_location,origin_location
from suggestions_gui import SuggestionsPanel
ROOT=Path(__file__).resolve().parent
LIMIT=100

class ComparePanel(Gtk.Box):
    def __init__(self, current_snapshot, open_import):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.set_border_width(16)
        self.current_snapshot=current_snapshot
        self.slots={"a":None,"b":None}
        self.report=None;self.visible_entries=[]
        self.pack_start(focused_hero("Compare & reconcile","Inspect exact references and explainable candidates. Neither source is changed.","EVIDENCE / COMPARISON WORKBENCH"),False,False,0)
        self.source_panel=Gtk.Expander(label="01  Capture reviewed snapshots · A & B")
        self.source_panel.set_expanded(True);self.pack_start(self.source_panel,False,False,0)
        source_area=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6),"naija-panel")
        self.source_panel.add(source_area)
        slots=Gtk.Box(spacing=8,homogeneous=True);source_area.pack_start(slots,False,False,0)
        self.slot_labels={}
        self.capture_buttons=[]
        self.current_label=label("No current statement preview.","naija-muted",wrap=True)
        source_area.pack_start(self.current_label,False,False,0)
        source_area.reorder_child(self.current_label,0)
        for key,title in [("a","SOURCE A / BASELINE"),("b","SOURCE B / COMPARISON")]:
            card=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4),"naija-card")
            card.pack_start(label(title,"naija-card-label"),False,False,0)
            value=label("No snapshot captured","naija-section-title")
            value.set_ellipsize(Pango.EllipsizeMode.MIDDLE);value.set_max_width_chars(38);value.set_selectable(True)
            card.pack_start(value,False,False,0)
            meta=label("Review a statement, then capture it here.","naija-muted",wrap=True)
            card.pack_start(meta,False,False,0);self.slot_labels[key]=(value,meta)
            capture=secondary_button("Use current preview as "+key.upper(),lambda _,k=key:self.capture(k))
            card.pack_start(capture,False,False,0);self.capture_buttons.append(capture)
            slots.pack_start(card,True,True,0)
        controls=Gtk.Box(spacing=6);source_area.pack_start(controls,False,False,0)
        controls.pack_start(secondary_button("Import another statement",lambda _:open_import()),False,False,0)
        demo_menu=styled(Gtk.MenuButton(label="Fictional examples"),"naija-secondary")
        pop=Gtk.Popover.new(demo_menu);options=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);options.set_border_width(8)
        options.pack_start(secondary_button("Exact comparison",lambda b:(pop.popdown(),self.load_demo())),False,False,0)
        options.pack_start(secondary_button("Reconciliation candidates",lambda b:(pop.popdown(),self.load_suggestion_demo())),False,False,0)
        pop.add(options);options.show_all();demo_menu.set_popover(pop);controls.pack_start(demo_menu,False,False,0)
        controls.pack_start(secondary_button("Clear both",self.confirm_clear),False,False,0)
        self.confirm=Gtk.CheckButton(label="Both exports describe the same account, currency and debit/credit direction.")
        source_area.pack_start(self.confirm,False,False,0);self.confirm.connect("toggled",self.confirm_changed)
        self.scope_label=label("Capture both sources first.","naija-muted",wrap=True);source_area.pack_start(self.scope_label,False,False,0)
        self.run=primary_button("02  Compare snapshots",lambda _:self.preview());source_area.pack_start(self.run,False,False,0)
        self.status=label("Capture two statement previews. Wallet candidate totals are not accepted here.","naija-muted",wrap=True)
        self.status.set_selectable(True);self.pack_start(self.status,False,False,0)
        self.result_stack=Gtk.Stack();self.result_stack.set_hhomogeneous(False);self.result_stack.set_vhomogeneous(False)
        self.result_tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");self.result_tabs.set_stack(self.result_stack)
        self.result_tabs.set_halign(Gtk.Align.START);self.pack_start(self.result_tabs,False,False,0)
        self.pack_start(self.result_stack,True,True,0)
        exact=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        self.result_stack.add_titled(exact,"exact","Exact comparison")
        self.candidates=SuggestionsPanel()
        self.result_stack.add_titled(self.candidates,"suggestions","Match suggestions")
        self.result_stack.set_visible_child_name("exact")
        cards,self.metrics=metric_cards([("aligned","FIELDS ALIGN","Unique exact references","naija-net-card"),
            ("changed","FIELDS DIFFER","Compare money, date & evidence","naija-review-card"),
            ("only","ONLY IN ONE EXPORT","Check selected date coverage",""),
            ("ambiguous","UNPAIRED","Repeated or missing references","")],compact=True)
        exact.pack_start(cards,False,False,0)
        self.context=label("","naija-muted",wrap=True);exact.pack_start(self.context,False,False,0)
        toolbar=Gtk.Box(spacing=7);exact.pack_start(toolbar,False,False,0)
        toolbar.pack_start(label("03  Review results","naija-section-title"),False,False,0)
        self.search=Gtk.SearchEntry();self.search.set_placeholder_text("Search reference, date, source row")
        self.search.set_hexpand(True);toolbar.pack_start(self.search,True,True,0)
        self.filter=Gtk.ComboBoxText()
        for key,name in [("all","All entries"),("review","Needs review"),*STATUSES.items()]:
            self.filter.append(key,name)
        self.filter.set_active_id("all");toolbar.pack_start(self.filter,False,False,0)
        self.save=primary_button("Export comparison CSV",self.save_dialog);self.save.set_sensitive(False);toolbar.pack_end(self.save,False,False,0)
        self.store=Gtk.ListStore(*([str]*7))
        self.view=styled(Gtk.TreeView(model=self.store),"naija-table")
        for index,name in enumerate(["Finding","Reference","A row","A net","B row","B net","Evidence"]):
            r=Gtk.CellRendererText();r.set_property("ellipsize",Pango.EllipsizeMode.END);r.set_property("ypad",5)
            if index in (3,5):r.set_property("xalign",1.0)
            c=Gtk.TreeViewColumn(name,r,text=index);c.set_min_width([125,110,58,90,58,90,210][index]);c.set_resizable(True)
            if index==6:c.set_expand(True)
            self.view.append_column(c)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.set_min_content_height(100);scroll.add(self.view);exact.pack_start(scroll,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector")
        inspector.pack_start(label("SOURCE EVIDENCE","naija-eyebrow"),False,False,0)
        self.detail=label("Select a finding to inspect both source records.",wrap=True);self.detail.set_selectable(True)
        inspector.pack_start(self.detail,False,False,0);exact.pack_start(inspector,False,False,0)
        self.view.get_selection().connect("changed",self.inspect)
        self.search.connect("search-changed",self.render);self.filter.connect("changed",self.render)
        exact.pack_start(label("Reports retain every row from both snapshots; a pair is one report entry. No ledger updates, balance certification, currency conversion or duplicate deletion.","naija-muted",wrap=True),False,False,0)
        self.guide=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5),"naija-panel")
        self.guide.pack_start(label("How to compare reliably","naija-section-title"),False,False,0)
        guide_steps=Gtk.Box(spacing=8,homogeneous=True)
        for title,body in [("01  Review source A","Import and preview one export. Capture the validated rows as A."),
                           ("02  Review source B","Import the second export using explicit file mapping; capture B."),
                           ("03  Compare & inspect","Confirm the same account and currency. Review findings and export a new report.")]:
            step=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3)
            step.pack_start(label(title,"naija-section-title"),False,False,0)
            step.pack_start(label(body,"naija-muted",wrap=True),False,False,0)
            guide_steps.pack_start(step,True,True,0)
        self.guide.pack_start(guide_steps,False,False,0)

        self.pack_start(self.guide,False,False,0);self.reorder_child(self.guide,3)
        self.guide.show_all();self.guide.set_no_show_all(True)
        self.review_widgets=(self.result_tabs,self.result_stack)
        for widget in self.review_widgets:
            widget.show_all();widget.set_no_show_all(True);widget.hide()
        self.source_panel.connect("notify::expanded",self.update_layout)
        self.sync_slots();self.refresh_current()

    def update_layout(self,*_):
        show=self.report is not None and not self.source_panel.get_expanded()
        for widget in self.review_widgets:widget.set_visible(show)
        self.guide.set_visible(not show)

    def refresh_current(self):
        snapshot=self.current_snapshot()
        self.current_label.set_text(f"Ready to capture: {snapshot.source.name} · {snapshot.currency} · {len(snapshot.rows)} rows" if snapshot else "No current completed statement preview. Import and preview a statement first.")
        for button in self.capture_buttons:button.set_sensitive(snapshot is not None)

    def sync_slots(self):
        for key,snapshot in self.slots.items():
            title,meta=self.slot_labels[key]
            if snapshot:
                title.set_text(snapshot.source.name);start,end=snapshot.period
                meta.set_text(f"{snapshot.currency} · {len(snapshot.rows)} rows · {start} to {end}")
            else:
                title.set_text("No snapshot captured");meta.set_text("Review a statement, then capture it here.")
        scope=scope_status(self.slots["a"],self.slots["b"])
        self.scope_label.set_text(SCOPE_LABELS[scope])
        self.run.set_sensitive(all(self.slots.values()) and self.confirm.get_active() and scope!="source_metadata_differs")

    def invalidate(self):
        self.report=None;self.visible_entries=[];self.store.clear()
        self.candidates.set_report(None);self.result_stack.set_visible_child_name("exact")
        self.save.set_sensitive(False);self.save.set_label("Export comparison CSV")
        self.detail.set_text("Select a finding to inspect both source records.")
        self.context.set_text("")
        for v in self.metrics.values():v.set_text("—")
        self.sync_slots();self.update_layout()

    def confirm_changed(self,*_):
        self.invalidate()
        self.status.set_text("Confirm both snapshots, then compare." if self.confirm.get_active() else "Confirm the same account, currency and direction first.")
        self.source_panel.set_expanded(True)

    def capture(self,key):
        snapshot=self.current_snapshot()
        if snapshot is None:
            self.status.set_text("No completed statement preview. Import and preview a statement first.");return False
        if self.slots[key] is not None:
            dlg=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,
                 buttons=Gtk.ButtonsType.OK_CANCEL,text=f"Replace snapshot {key.upper()}?")
            dlg.format_secondary_text("The comparison result will be cleared. Your original files and current statement preview stay unchanged.")
            result=dlg.run();dlg.destroy()
            if result!=Gtk.ResponseType.OK:return False
        self.slots[key]=snapshot
        self.confirm.set_active(False);self.invalidate()
        self.source_panel.set_expanded(True);self.status.set_text(f"Snapshot {key.upper()} captured. Capture the other export and confirm its scope.")
        return True

    def confirm_clear(self,*_):
        if not any(self.slots.values()):return
        dlg=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,text="Clear the comparison?")
        dlg.format_secondary_text("Both in-memory snapshots and the comparison will be cleared. Original sources stay unchanged.")
        response=dlg.run();dlg.destroy()
        if response==Gtk.ResponseType.OK:self.clear()

    def clear(self):
        self.slots={"a":None,"b":None};self.confirm.set_active(False);self.invalidate()
        self.source_panel.set_expanded(True);self.status.set_text("Comparison cleared. Original files are unchanged.")

    def load_suggestion_demo(self):
        if not self.load_demo("suggest"):return False
        self.result_stack.set_visible_child_name("suggestions");return self.candidates.preview()

    def load_demo(self,scenario="compare"):
        # Demo replacement follows the same explicit guard for any captured real snapshot.
        if any(self.slots.values()):
            dlg=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,
                 buttons=Gtk.ButtonsType.OK_CANCEL,text="Replace captured snapshots with fictional examples?")
            dlg.format_secondary_text("The comparison result will be cleared. Source files are unchanged.")
            result=dlg.run();dlg.destroy()
            if result!=Gtk.ResponseType.OK:return False
        for key in ("a","b"):
            p=ROOT/"examples"/f"synthetic-{scenario}-{key}.csv"
            self.slots[key]=Snapshot.from_rows(p,normalize(p,"split","dmy"))
        self.confirm.set_active(True)
        return self.preview()

    def preview(self):
        self.invalidate()
        if not all(self.slots.values()):
            self.status.set_text("Capture both sources first.");return False
        try:self.report=compare(self.slots["a"],self.slots["b"],confirmed=self.confirm.get_active())
        except (ValueError,OSError) as exc:
            self.status.set_text(f"Cannot compare: {exc}");return False
        report=self.report;c=report.counts
        self.candidates.set_report(report)
        for key,value in [("aligned",c["aligned"]),("changed",c["changed"]),("only",c["only_a"]+c["only_b"]),("ambiguous",c["ambiguous"]+c["no_reference"])]:
            self.metrics[key].set_text(str(value))
        self.status.set_text(f"{report.a.currency} · A: {report.a.source.name} ({len(report.a.rows)} rows) · B: {report.b.source.name} ({len(report.b.rows)} rows)\n"+SCOPE_LABELS[report.account_scope_status])
        self.context.set_text(f"A: {report.a.period[0]} to {report.a.period[1]}  |  B: {report.b.period[0]} to {report.b.period[1]}  |  {len(report.entries)} total findings")
        self.filter.set_active_id("review");self.search.set_text("");self.render()
        self.save.set_label(f"Export all {len(report.entries)} entries");self.save.set_sensitive(True)
        self.source_panel.set_expanded(False);self.update_layout();return True

    def render(self,*_):
        self.store.clear();self.visible_entries=[]
        if self.report is None:return
        currency=self.report.a.currency
        self.visible_entries=filter_entries(self.report,self.filter.get_active_id(),self.search.get_text())[:LIMIT]
        def row(r):return str(r.source_row) if r else "—"
        def net(r):return format_amount(r.credit-r.debit,currency) if r else "—"
        for e in self.visible_entries:
            self.store.append([STATUSES[e.status],(e.a or e.b).reference[:100],row(e.a),net(e.a),row(e.b),net(e.b),e.reason])
        self.context.set_text(f"A: {self.report.a.period[0]} to {self.report.a.period[1]}  |  B: {self.report.b.period[0]} to {self.report.b.period[1]}  |  {len(self.visible_entries)} shown / {len(self.report.entries)} entries")

    def inspect(self,selection):
        model,itr=selection.get_selected()
        if itr is None:self.detail.set_text("Select a finding to inspect both source records.");return
        e=self.visible_entries[model.get_path(itr).get_indices()[0]]
        def text_for(r,side):
            if not r:return f"{side}: no paired row"
            return f"{side}: {source_location(r)}"+(f" / {origin_location(r)}" if origin_location(r) else "")+f" · {r.date} · debit {format_amount(r.debit,self.report.a.currency)} / credit {format_amount(r.credit,self.report.a.currency)}"
        self.detail.set_text(text_for(e.a,"A")+" | "+text_for(e.b,"B")+"\n"+e.reason)

    def export_preview(self,path):
        if self.report is None:raise ValueError("compare the snapshots first")
        export_comparison(self.report,path)

    def can_export(self):
        if self.source_panel.get_expanded():return False
        if self.result_stack.get_visible_child_name()=="suggestions":return self.candidates.save.get_sensitive()
        return self.save.get_sensitive()

    def save_dialog(self,*_):
        if self.result_stack.get_visible_child_name()=="suggestions":
            self.candidates.save_dialog();return
        if self.report is None:return
        dlg=Gtk.FileChooserDialog(title="Save complete comparison CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("statement-comparison.csv")
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:self.export_preview(Path(path))
            except (ValueError,OSError,csv.Error) as exc:self.status.set_text(f"Not saved: {exc}")
            else:self.status.set_text(f"Saved all {len(self.report.entries)} comparison entries to a new CSV.")
