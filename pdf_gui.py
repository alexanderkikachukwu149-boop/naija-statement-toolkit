"""Guided local PDF text table extraction, integrated under Document import."""
from pathlib import Path
import csv,threading
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,GLib,Pango
from desktop_style import styled,label,primary_button,secondary_button,focused_hero
from pdf_import import extractor_available,extraction_status,read_page,suggest_starts,parse_starts,extract_table,export_table,validate_collection,export_collection,TRACE_PAGE,TRACE_LINE
ROOT=Path(__file__).resolve().parent
class PdfPanel(Gtk.Box):
    def __init__(self,on_continue):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=7)
        self.set_border_width(12);self.on_continue=on_continue
        self.page_snapshot=None;self.table=None;self.last_export=None;self.generation=0;self._busy=False;self.collection=()
        self.pack_start(focused_hero("Extract a PDF text table","Select explicit ranges from one or more readable pages. No OCR or automatic bank-format guessing.","SOURCE TOOLS / PDF EXTRACTION"),False,False,0)
        inputs=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5),"naija-panel");self.pack_start(inputs,False,False,0)
        row=Gtk.Box(spacing=7);inputs.pack_start(row,False,False,0)
        row.pack_start(label("PDF file"),False,False,0)
        self.file=Gtk.FileChooserButton(title="Choose local PDF",action=Gtk.FileChooserAction.OPEN)
        ff=Gtk.FileFilter();ff.set_name("PDF documents");ff.add_pattern("*.pdf");ff.add_pattern("*.PDF");self.file.add_filter(ff);self.file.set_hexpand(True);row.pack_start(self.file,True,True,0)
        row.pack_start(label("Page"),False,False,0);self.page=Gtk.SpinButton.new_with_range(1,500,1);row.pack_start(self.page,False,False,0)
        self.read_button=primary_button("Read page",lambda _:self.read_async());row.pack_start(self.read_button,False,False,0)
        self.demo_button=secondary_button("Fictional PDF",lambda _:self.load_demo());row.pack_start(self.demo_button,False,False,0)
        rangebar=Gtk.Box(spacing=6);inputs.pack_start(rangebar,False,False,0)
        rangebar.pack_start(label("Header line"),False,False,0);self.header=Gtk.SpinButton.new_with_range(1,10000,1);rangebar.pack_start(self.header,False,False,0)
        rangebar.pack_start(label("Last row"),False,False,0);self.last=Gtk.SpinButton.new_with_range(2,10000,1);rangebar.pack_start(self.last,False,False,0)
        self.starts=Gtk.Entry();self.starts.set_placeholder_text("Column starts (e.g. 1,14,39)");self.starts.set_hexpand(True);rangebar.pack_start(self.starts,True,True,0)
        self.suggest=secondary_button("Suggest starts",lambda _:self.suggest_columns());rangebar.pack_start(self.suggest,False,False,0)
        self.preview_button=primary_button("Preview table",lambda _:self.preview());rangebar.pack_end(self.preview_button,False,False,0)
        collectbar=Gtk.Box(spacing=6);inputs.pack_start(collectbar,False,False,0)
        self.collection_label=label("No collected pages","naija-muted",wrap=True);collectbar.pack_start(self.collection_label,True,True,0)
        self.add_page=secondary_button("Add previewed page",lambda _:self.collect_page());collectbar.pack_end(self.add_page,False,False,0)
        self.clear_pages=secondary_button("Clear pages",lambda _:self.clear_collection());collectbar.pack_end(self.clear_pages,False,False,0)
        self.status=label("Choose a text-based PDF. Extraction uses a restricted local process; file contents never uploaded." if extractor_available() else "PDF disabled: "+extraction_status()[1]+". CSV and XLSX remain available.","naija-muted",wrap=True);self.pack_start(self.status,False,False,0)
        self.tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");self.stack=Gtk.Stack();self.stack.set_vhomogeneous(False);self.stack.set_hhomogeneous(False)
        self.tabs.set_stack(self.stack);self.tabs.set_halign(Gtk.Align.START)
        actions=Gtk.Box(spacing=7);self.pack_start(actions,False,False,0);actions.pack_start(self.tabs,True,True,0)
        self.save=primary_button("Save extracted CSV",self.save_dialog);self.save.set_sensitive(False);actions.pack_end(self.save,False,False,0)
        self.continue_button=secondary_button("Review exported CSV",self.continue_to_review);self.continue_button.set_sensitive(False);actions.pack_end(self.continue_button,False,False,0)
        self.pack_start(self.stack,True,True,0)
        text_scroll=Gtk.ScrolledWindow();text_scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);text_scroll.set_min_content_height(100)
        self.text=Gtk.TextView();self.text.set_monospace(True);self.text.set_editable(False);self.text.set_wrap_mode(Gtk.WrapMode.NONE);text_scroll.add(self.text)
        self.stack.add_titled(text_scroll,"text","Page text")
        self.view=styled(Gtk.TreeView(),"naija-table");table_scroll=Gtk.ScrolledWindow();table_scroll.add(self.view);table_scroll.set_min_content_height(100)
        self.stack.add_titled(table_scroll,"table","Current page")
        self.collection_view=styled(Gtk.TreeView(),"naija-table");collection_scroll=Gtk.ScrolledWindow();collection_scroll.add(self.collection_view);collection_scroll.set_min_content_height(100)
        self.stack.add_titled(collection_scroll,"collected","Collected pages")
        self.stack.set_visible_child_name("text")
        self.pack_start(label("Column starts count characters in the extracted text (not pixels). Verify the selected rows against the original. Collected pages are not necessarily the entire statement. Save a private CSV, then map its columns; page/line evidence is retained.","naija-muted",wrap=True),False,False,0)
        self.file.connect("file-set",self.change_file);self.page.connect("value-changed",self.invalidate_source)
        for widget,signal in [(self.header,"value-changed"),(self.last,"value-changed"),(self.starts,"changed")]:widget.connect(signal,self.invalidate_table)
        self.sync()

    def sync(self):
        ready=self.page_snapshot is not None
        enabled=extractor_available() and not self._busy;self.read_button.set_sensitive(enabled);self.demo_button.set_sensitive(enabled)
        for w in (self.header,self.last,self.starts,self.suggest,self.preview_button):w.set_sensitive(ready)
        self.add_page.set_sensitive(self.table is not None and all(t.page!=self.table.page for t in self.collection))
        self.clear_pages.set_sensitive(bool(self.collection))
        self.collection_label.set_text("Collected pages: "+", ".join(str(t.page) for t in self.collection)+f" · {sum(len(t.rows) for t in self.collection)} rows" if self.collection else "No collected pages")
        self.save.set_sensitive(self.table is not None or bool(self.collection));self.continue_button.set_sensitive(self.last_export is not None)
        self.save.set_label(f"Save {sum(len(t.rows) for t in self.collection)} collected rows" if self.collection else f"Save {len(self.table.rows)} selected rows" if self.table else "Save extracted CSV")

    def invalidate_table(self,*_):
        self.table=None;self.last_export=None;self.view.set_model(None)
        for column in self.view.get_columns():self.view.remove_column(column)
        self.save.set_label("Save extracted CSV");self.stack.set_visible_child_name("text");self.sync()

    def change_file(self,*_):
        self.collection=();self.render_collection();self.invalidate_source()

    def render_table(self,view,headers,records):
        view.set_model(None)
        for c in view.get_columns():view.remove_column(c)
        headings=["PDF page","Text line",*headers[:20]]
        store=Gtk.ListStore(*([str]*len(headings)))
        for i,name in enumerate(headings):
            r=Gtk.CellRendererText();r.set_property("ellipsize",Pango.EllipsizeMode.END);r.set_property("ypad",5)
            c=Gtk.TreeViewColumn(name,r,text=i);c.set_min_width(75 if i<2 else 105);c.set_resizable(True);view.append_column(c)
        for page,number,values in records:store.append([str(page),str(number),*values[:20]])
        view.set_model(store)

    def render_collection(self):
        if not self.collection:
            self.collection_view.set_model(None)
            for c in self.collection_view.get_columns():self.collection_view.remove_column(c)
            return
        from itertools import islice
        records=((t.page,n,v) for t in self.collection for n,v in t.rows)
        self.render_table(self.collection_view,self.collection[0].headers,islice(records,100))


    def collect_page(self):
        if self.table is None:return False
        try:collected=validate_collection((*self.collection,self.table))
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.collection=collected;self.last_export=None;self.render_collection();self.stack.set_visible_child_name("collected")
        self.status.set_text("Page collected. Collected preview shows up to 100 rows / 20 columns; export includes all collected rows. Add another page or save.")
        self.sync();return True

    def clear_collection(self):
        self.collection=();self.last_export=None;self.render_collection();self.stack.set_visible_child_name("table" if self.table else "text");self.sync()
        self.status.set_text("Collection cleared. Current table preview is unchanged.")

    def invalidate_source(self,*_):
        self.generation+=1;self.page_snapshot=None;self.invalidate_table()
        self.text.get_buffer().set_text("");self.read_button.set_sensitive(extractor_available() and not self._busy)
        self.status.set_text("Read the selected PDF page before choosing a table." if extractor_available() else "PDF disabled: "+extraction_status()[1]+". CSV and XLSX remain available.")

    def show_page(self,page):
        self.page_snapshot=page;self.header.set_range(1,max(1,len(page.lines)-1));self.last.set_range(2,max(2,len(page.lines)))
        self.header.set_value(1);self.last.set_value(min(len(page.lines),2));self.starts.set_text("")
        ruler="".join(str((i//10)%10) if i%10==0 else "·" for i in range(1,121))
        units="".join(str(i%10) for i in range(1,121))
        self.text.get_buffer().set_text("       "+ruler+"\n       "+units+"\n"+"\n".join(f"{i:4d} | {line}" for i,line in enumerate(page.lines,1)))
        self.status.set_text(f"PDF page {page.page}: {len(page.lines)} extracted lines. Select exact header/last row, set column starts and preview.")
        self.sync()

    def read_sync(self):
        if self._busy:self.status.set_text("Wait for the current extraction to finish.");return False
        self.invalidate_source()
        if not extractor_available():return False
        name=self.file.get_filename()
        if not name:self.status.set_text("Choose a PDF first.");return False
        try:page=read_page(Path(name),self.page.get_value_as_int())
        except (ValueError,OSError) as exc:self.status.set_text(f"Cannot read: {exc}");return False
        self.show_page(page);return True

    def read_async(self):
        if self._busy:return
        self.invalidate_source();name=self.file.get_filename()
        if not extractor_available():return
        if not name:self.status.set_text("Choose a PDF first.");return
        generation=self.generation;number=self.page.get_value_as_int();self._busy=True;self.sync()
        self.status.set_text("Reading PDF page in the bounded local extraction process…")
        def finish(page,error):
            self._busy=False;self.sync()
            if generation!=self.generation:return False
            if error:self.status.set_text(f"Cannot read: {error}")
            else:self.show_page(page)
            return False
        def worker():
            try:page=read_page(Path(name),number);GLib.idle_add(finish,page,None)
            except (ValueError,OSError) as exc:GLib.idle_add(finish,None,str(exc))
        threading.Thread(target=worker,daemon=True).start()

    def suggest_columns(self):
        if self.page_snapshot is None:return False
        try:starts=suggest_starts(self.page_snapshot,self.header.get_value_as_int())
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.starts.set_text(",".join(str(x) for x in starts))
        self.status.set_text("Suggested from header gaps. Verify starts against data lines; no column meanings assumed.");return True

    def preview(self):
        self.invalidate_table()
        if self.page_snapshot is None:return False
        try:self.table=extract_table(self.page_snapshot,self.header.get_value_as_int(),self.last.get_value_as_int(),parse_starts(self.starts.get_text()))
        except ValueError as exc:self.status.set_text(f"Cannot extract table: {exc}");return False
        self.render_table(self.view,self.table.headers,((self.table.page,n,v) for n,v in self.table.rows[:100]))
        self.stack.set_visible_child_name("table")
        self.status.set_text(f"PDF page {self.table.page}, lines {self.table.header_line+1}–{self.table.last_line}: {len(self.table.rows)} data rows · {len(self.table.headers)} columns. Preview limited to 100 rows / 20 columns; export retains every selected cell and trace.")
        self.save.set_label(f"Save {len(self.table.rows)} selected rows");self.sync();return True

    def load_demo(self):
        self.collection=();self.render_collection();self.file.set_filename(str(ROOT/"examples"/"synthetic-statement.pdf"));self.page.set_value(1)
        if not self.read_sync():return False
        self.header.set_value(3);self.last.set_value(6)
        return self.suggest_columns() and self.preview()

    def export_preview(self,dest):
        if self.collection:export_collection(self.collection,dest)
        elif self.table is not None:export_table(self.table,dest)
        else:raise ValueError("preview the selected PDF table first")
        self.last_export=Path(dest).resolve();self.sync()

    def continue_to_review(self,*_):
        if self.last_export is not None:self.on_continue(self.last_export)

    def save_dialog(self,*_):
        if self.table is None and not self.collection:return
        dlg=Gtk.FileChooserDialog(title="Save selected PDF text as new private CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT);dlg.set_current_name("pdf-extracted-statement.csv")
        answer=dlg.run();filename=dlg.get_filename();dlg.destroy()
        if answer==Gtk.ResponseType.ACCEPT and filename:
            try:self.export_preview(Path(filename))
            except (OSError,ValueError,csv.Error) as exc:self.status.set_text(f"Not saved: {exc}")
            else:self.status.set_text("Saved selected rows. Review the exported CSV to map values and preserve PDF page/line provenance.")
