"""GTK workspace panel for explicit, non-destructive review annotations."""
from pathlib import Path
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,secondary_button,metric_cards,focused_hero
from review_journal import Journal,STATUSES,MAX_NOTE
from statement_toolkit import format_amount,source_location,source_row_kind,origin_location

LIMIT=100
class JournalPanel(Gtk.Box):
    def __init__(self,current_snapshot,open_import):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=8)
        self.set_border_width(16);self.current_snapshot=current_snapshot
        self.journal=None;self.current=None;self.visible_rows=[];self.saved=False;self.focus_line=None
        self.pack_start(focused_hero("Review journal","Annotate evidence without changing transaction amounts or clearing source flags.","EVIDENCE / REVIEW JOURNAL"),False,False,0)
        bind=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5),"naija-panel")
        self.pack_start(bind,False,False,0)
        self.source=label("No journal bound to a statement.","naija-section-title")
        self.source.set_ellipsize(Pango.EllipsizeMode.MIDDLE);self.source.set_max_width_chars(80)
        bind.pack_start(self.source,False,False,0)
        self.current_label=label("Import and preview a statement first.","naija-muted",wrap=True);bind.pack_start(self.current_label,False,False,0)
        action=Gtk.Box(spacing=6);bind.pack_start(action,False,False,0)
        self.bind_button=secondary_button("Use current preview",lambda _:self.bind_current());action.pack_start(self.bind_button,False,False,0)
        action.pack_start(secondary_button("Import another statement",lambda _:open_import()),False,False,0)
        self.save=primary_button("Save journal…",self.save_dialog);action.pack_end(self.save,False,False,0)
        evidence=styled(Gtk.MenuButton(label="Evidence actions"),"naija-secondary")
        pop=Gtk.Popover.new(evidence);options=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);options.set_border_width(8)
        self.load=secondary_button("Restore journal…",lambda b:(pop.popdown(),self.load_dialog(b)))
        self.pack_button=primary_button("Create evidence pack…",lambda b:(pop.popdown(),self.pack_dialog(b)))
        self.verify_button=secondary_button("Verify ZIP…",lambda b:(pop.popdown(),self.verify_dialog(b)))
        for widget in (self.load,self.pack_button,self.verify_button):options.pack_start(widget,False,False,0)
        pop.add(options);options.show_all();evidence.set_popover(pop);action.pack_end(evidence,False,False,0)
        self.progress=label("No saved journal file.","naija-muted",wrap=True);bind.pack_start(self.progress,False,False,0)
        cards,self.metrics=metric_cards([("flagged","SOURCE FLAGS","Never automatically cleared","naija-review-card"),
            ("reviewed","REVIEWED","User annotation only","naija-net-card"),
            ("follow_up","FOLLOW-UP","Still requires attention",""),
            ("unreviewed","NOT REVIEWED","Source rows without a disposition","")],compact=True)
        self.pack_start(cards,False,False,0)
        toolbar=Gtk.Box(spacing=6);self.pack_start(toolbar,False,False,0)
        toolbar.pack_start(label("Review decisions","naija-section-title"),False,False,0)
        self.search=Gtk.SearchEntry();self.search.set_placeholder_text("Search reference, description or note")
        self.search.set_hexpand(True);toolbar.pack_start(self.search,True,True,0)
        self.filter=Gtk.ComboBoxText()
        for key,name in [("flagged","Source flags"),("all","All rows"),("focused","Selected source row"),*STATUSES.items()]:self.filter.append(key,name)
        self.filter.set_active_id("flagged");toolbar.pack_start(self.filter,False,False,0)
        self.edit=primary_button("Edit decision…",self.edit_dialog);self.edit.set_sensitive(False)
        toolbar.pack_end(self.edit,False,False,0)
        self.details=label("Preview a statement to begin.","naija-muted");self.pack_start(self.details,False,False,0)
        self.store=Gtk.ListStore(*([str]*7));self.view=styled(Gtk.TreeView(model=self.store),"naija-table")
        for i,title in enumerate(["Line","Date","Description / reference","Net amount","Source issue","Disposition","Note"]):
            r=Gtk.CellRendererText();r.set_property("ellipsize",Pango.EllipsizeMode.END);r.set_property("ypad",5)
            if i==3:r.set_property("xalign",1.0)
            c=Gtk.TreeViewColumn(title,r,text=i);c.set_min_width([48,86,170,105,115,130,110][i]);c.set_resizable(True)
            if i==2:c.set_expand(True)
            self.view.append_column(c)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.set_min_content_height(105);scroll.add(self.view);self.pack_start(scroll,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector")
        inspector.pack_start(label("SOURCE EVIDENCE","naija-eyebrow"),False,False,0)
        self.detail=label("Select a source record to see its evidence and disposition.",wrap=True);self.detail.set_selectable(True)
        inspector.pack_start(self.detail,False,False,0);self.pack_start(inspector,False,False,0)
        self.view.get_selection().connect("changed",self.select)
        self.view.connect("row-activated",lambda *_:self.edit_dialog())
        self.search.connect("search-changed",self.render);self.filter.connect("changed",self.render)
        self.pack_start(label("Journal JSON is private but not encrypted. It contains notes, row pointers and import recipe, not raw transaction rows. Keep the original source separately. Evidence ZIPs contain transaction details and notes; neither format is encrypted.","naija-muted",wrap=True),False,False,0)
        self.review_widgets=(cards,toolbar,self.details,scroll,inspector)
        for widget in self.review_widgets:
            widget.show_all();widget.set_no_show_all(True);widget.hide()
        self.sync_controls()

    def sync_controls(self):
        ready=self.journal is not None
        self.save.set_sensitive(ready);self.load.set_sensitive(ready);self.pack_button.set_sensitive(ready)
        self.bind_button.set_sensitive(self.current is not None)
        for widget in self.review_widgets:widget.set_visible(ready)

    def refresh_current(self):
        self.current=self.current_snapshot()
        self.current_label.set_text(
            f"Current preview: {self.current.source.name} · {self.current.currency} · {len(self.current.rows)} rows"
            if self.current else "No completed current preview. Import and preview a statement first.")
        if self.journal is None and self.current is not None:
            self.bind_current()
        self.sync_controls()

    def confirm_replace(self,message):
        dlg=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,text=message)
        dlg.format_secondary_text("The in-memory journal will be replaced. Save the existing journal first if needed. Original records and financial flags remain unchanged.")
        response=dlg.run();dlg.destroy();return response==Gtk.ResponseType.OK

    def bind_current(self):
        if self.current is None:return False
        if self.journal is not None:
            if self.journal.snapshot.fingerprint==self.current.fingerprint:
                self.progress.set_text("This journal already matches the current normalized preview.");return True
            if self.journal.decisions and not self.confirm_replace("Switch to the current statement?"):return False
        self.journal=Journal(self.current);self.saved=False;self.focus_line=None
        self.source.set_text(f"{self.current.source.name} · {self.current.currency} · snapshot {self.current.fingerprint[:12]}")
        self.progress.set_text("New in-memory journal. Save explicitly to preserve annotations.")
        self.filter.set_active_id("flagged" if self.journal.flagged else "all");self.search.set_text("")
        self.sync_controls();self.render();return True

    def render(self,*_):
        if self.journal is None:return
        j=self.journal;selected=self.selected_line()
        self.view.get_columns()[0].set_title("OFX #" if source_row_kind(j.snapshot.rows[0])=="ofx_transaction_ordinal" else "Line")
        self.store.clear();self.visible_rows=[]
        for k,v in j.summary().items():
            if k in self.metrics:self.metrics[k].set_text(str(v))
        mode=self.filter.get_active_id()
        matched=j.filter("all" if mode=="focused" else mode,self.search.get_text())
        if mode=="focused":matched=[row for row in matched if row.source_row==self.focus_line]

        self.visible_rows=matched[:LIMIT]
        for row in self.visible_rows:
            d=j.decision(row.source_row)
            self.store.append([str(row.source_row),row.date,row.description[:90]+" · "+row.reference[:50],
                               format_amount(row.credit-row.debit,j.snapshot.currency),
                               "Needs review" if row.source_row in j.flagged else "No flag",
                               STATUSES[d.status],d.note[:100]])
        self.details.set_text(f"{len(self.visible_rows)} shown / {len(matched)} matched · {len(j.rows)} total · {j.summary()['flagged_reviewed']} flagged rows annotated reviewed")
        for i,r in enumerate(self.visible_rows):
            if r.source_row==selected:self.view.get_selection().select_path(Gtk.TreePath.new_from_indices([i]));break
        self.select(self.view.get_selection())

    def focus_source_row(self,line):
        """Navigate from the statement inspector without altering or auto-annotating a row."""
        if self.journal is None or line not in self.journal.rows:return False
        self.focus_line=line
        self.search.set_text("");self.filter.set_active_id("focused")
        self.render()
        if len(self.visible_rows)!=1 or self.visible_rows[0].source_row!=line:return False
        self.view.get_selection().select_path(Gtk.TreePath.new_from_indices([0]))
        self.view.grab_focus()
        return True

    def selected_line(self):
        model,itr=self.view.get_selection().get_selected()
        return int(model[itr][0]) if itr is not None else None

    def select(self,selection):
        line=self.selected_line();self.edit.set_sensitive(line is not None and self.journal is not None)
        if line is None or self.journal is None:
            self.detail.set_text("Select a source record to see its evidence and disposition.");return
        j=self.journal;r=j.rows[line];d=j.decision(line)
        where=source_location(r)+(f" · {origin_location(r)}" if origin_location(r) else "")
        self.detail.set_text(where+" · "+r.reference[:70]+" · "+j.evidence(line)+"\n"+STATUSES[d.status]+(" · "+d.note[:140] if d.note else " · No note"))

    def record_decision(self,line,status,note):
        if self.journal is None:raise ValueError("bind a statement preview")
        self.journal.record(line,status,note);self.saved=False
        self.progress.set_text("Unsaved annotations. Save a new private journal file when ready.")
        self.render()

    def edit_dialog(self,*_):
        line=self.selected_line()
        if line is None or self.journal is None:return
        d=self.journal.decision(line)
        dlg=Gtk.Dialog(title=f"Review decision · {source_location(self.journal.rows[line])}",transient_for=self.get_toplevel(),modal=True)
        dlg.set_default_size(520,300)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Apply annotation",Gtk.ResponseType.OK)
        area=dlg.get_content_area();area.set_border_width(12);area.set_spacing(8)
        area.pack_start(label(self.journal.evidence(line),"naija-muted",wrap=True),False,False,0)
        status=Gtk.ComboBoxText()
        for key,name in STATUSES.items():status.append(key,name)
        status.set_active_id(d.status);area.pack_start(status,False,False,0)
        area.pack_start(label("Optional note (up to 1,000 characters; unencrypted in a saved journal)","naija-muted",wrap=True),False,False,0)
        note=Gtk.TextView();note.set_wrap_mode(Gtk.WrapMode.WORD_CHAR);note.get_buffer().set_text(d.note)
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(110);sc.add(note);area.pack_start(sc,True,True,0)
        error=label("","naija-muted",wrap=True);area.pack_start(error,False,False,0)
        dlg.show_all()
        while dlg.run()==Gtk.ResponseType.OK:
            buf=note.get_buffer();value=buf.get_text(buf.get_start_iter(),buf.get_end_iter(),True)
            try:self.record_decision(line,status.get_active_id(),value)
            except ValueError as exc:error.set_text(str(exc));continue
            break
        dlg.destroy()

    def save_preview(self,path):
        if self.journal is None:raise ValueError("bind a statement preview")
        self.journal.save(path);self.saved=True
        self.progress.set_text(f"Saved {len(self.journal.decisions)} annotations to a new unencrypted JSON file.")

    def restore_preview(self,path,confirm=False):
        if self.journal is None:raise ValueError("bind the matching statement preview first")
        recovered=Journal.load(self.journal.snapshot,path)
        if confirm and self.journal.decisions and not self.confirm_replace("Replace the open journal with this saved copy?"):return False
        self.journal=recovered;self.saved=True
        self.progress.set_text(f"Restored {len(recovered.decisions)} annotations. Exact normalized snapshot fingerprint and recipe match.")
        self.render();return True

    def save_dialog(self,*_):
        if self.journal is None:return
        dlg=Gtk.FileChooserDialog(title="Save private, unencrypted journal JSON",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new file",Gtk.ResponseType.ACCEPT);dlg.set_current_name("statement-review.journal.json")
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:self.save_preview(Path(path))
            except (ValueError,OSError,UnicodeError) as exc:self.progress.set_text(f"Not saved: {exc}")

    def load_dialog(self,*_):
        if self.journal is None:return
        dlg=Gtk.FileChooserDialog(title="Restore journal for the bound preview",parent=self.get_toplevel(),action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Restore",Gtk.ResponseType.ACCEPT)
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:self.restore_preview(Path(path),confirm=True)
            except (ValueError,OSError,UnicodeError) as exc:self.progress.set_text(f"Not restored: {exc}")

    def export_pack_preview(self,path):
        from evidence_pack import export_pack
        if self.journal is None:raise ValueError("bind a statement preview first")
        manifest=export_pack(self.journal,path)
        self.progress.set_text("Saved and integrity-checked a new, unencrypted evidence package.")
        return manifest

    def pack_dialog(self,*_):
        if self.journal is None:return
        warning=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,text="Create a private evidence ZIP?")
        warning.format_secondary_text("Contains normalized transaction descriptions, references, amounts, source issue pointers, import mapping and your notes. It is not encrypted. The original file is not included. Only save in a private location.")
        response=warning.run();warning.destroy()
        if response!=Gtk.ResponseType.OK:return
        dlg=Gtk.FileChooserDialog(title="Save new evidence package",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save private ZIP",Gtk.ResponseType.ACCEPT);dlg.set_current_name("statement-evidence.zip")
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:self.export_pack_preview(Path(path))
            except (ValueError,OSError,UnicodeError) as exc:self.progress.set_text(f"Package not saved: {exc}")

    def verify_dialog(self,*_):
        from evidence_pack import verify_pack
        dlg=Gtk.FileChooserDialog(title="Verify a Naija evidence ZIP (no extraction)",parent=self.get_toplevel(),action=Gtk.FileChooserAction.OPEN)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Verify",Gtk.ResponseType.ACCEPT)
        response=dlg.run();path=dlg.get_filename();dlg.destroy()
        if response==Gtk.ResponseType.ACCEPT and path:
            try:manifest=verify_pack(Path(path))
            except (ValueError,OSError,UnicodeError) as exc:self.progress.set_text(f"Package not verified: {exc}")
            else:self.progress.set_text(f"All {len(manifest['files'])} file hashes match · {manifest['currency']} · {manifest['source_row_count']} rows. Integrity only, not authenticity.")
