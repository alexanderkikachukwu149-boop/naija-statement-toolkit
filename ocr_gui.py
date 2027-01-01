"""Separate optional, offline scan review; no automatic financial acceptance."""
from pathlib import Path
import csv,threading
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,GLib,GdkPixbuf,Pango
from desktop_style import styled,label,primary_button,secondary_button,focused_hero
from ocr_pdf import read_scan,suggest_starts,select_table,available,ocr_status

ROOT=Path(__file__).resolve().parent
class ScanPanel(Gtk.Box):
    def __init__(self,on_continue):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=7);self.set_border_width(12)
        self.on_continue=on_continue;self.scan=None;self.review=None;self.last_export=None;self._busy=False;self.generation=0;self.pixbuf=None
        self.pack_start(focused_hero("Review a scanned statement","Offline English OCR. Recognized values are guesses, not certified financial records.","SOURCE TOOLS / SCAN REVIEW"),False,False,0)
        card=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5),"naija-panel");self.pack_start(card,False,False,0)
        row=Gtk.Box(spacing=6);card.pack_start(row,False,False,0)
        row.pack_start(label("PDF file"),False,False,0)
        self.file=Gtk.FileChooserButton(title="Choose local scanned PDF",action=Gtk.FileChooserAction.OPEN)
        ff=Gtk.FileFilter();ff.set_name("PDF documents");ff.add_pattern("*.pdf");ff.add_pattern("*.PDF");self.file.add_filter(ff);row.pack_start(self.file,True,True,0)
        row.pack_start(label("Page"),False,False,0);self.page=Gtk.SpinButton.new_with_range(1,500,1);row.pack_start(self.page,False,False,0)
        self.read=primary_button("Recognize page",lambda _:self.read_async());row.pack_start(self.read,False,False,0)
        self.demo=secondary_button("Fictional scan",lambda _:self.load_demo());row.pack_start(self.demo,False,False,0)
        row=Gtk.Box(spacing=6);card.pack_start(row,False,False,0)
        row.pack_start(label("Header line"),False,False,0);self.header=Gtk.SpinButton.new_with_range(1,2000,1);row.pack_start(self.header,False,False,0)
        row.pack_start(label("Last row"),False,False,0);self.last=Gtk.SpinButton.new_with_range(2,2000,1);row.pack_start(self.last,False,False,0)
        self.starts=Gtk.Entry();self.starts.set_placeholder_text("Column starts in pixels");row.pack_start(self.starts,True,True,0)
        self.suggest=secondary_button("Suggest starts",lambda _:self.suggest_columns());row.pack_start(self.suggest,False,False,0)
        self.preview_button=primary_button("Review rows",lambda _:self.preview());row.pack_start(self.preview_button,False,False,0)
        self.status=label("Choose one PDF page; nothing is uploaded." if available() else "Scan OCR disabled: "+ocr_status()[1]+". CSV and XLSX remain available.","naija-muted",wrap=True);self.pack_start(self.status,False,False,0)
        self.stack=Gtk.Stack();self.stack.set_vhomogeneous(False);self.stack.set_hhomogeneous(False)
        tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");tabs.set_stack(self.stack);tabs.set_halign(Gtk.Align.START)
        actions=Gtk.Box(spacing=6);actions.pack_start(tabs,True,True,0);self.pack_start(actions,False,False,0)
        self.save=primary_button("Save reviewed CSV",self.save_dialog);actions.pack_end(self.save,False,False,0)
        self.continue_button=secondary_button("Review exported CSV",lambda _:self.continue_to_review());actions.pack_end(self.continue_button,False,False,0)
        self.pack_start(self.stack,True,True,0)
        src=Gtk.ScrolledWindow();src.set_min_content_height(140);self.image=Gtk.Image();self.image.set_halign(Gtk.Align.START);self.image.set_valign(Gtk.Align.START);src.add(self.image)
        self.stack.add_titled(src,"image","Original scan")
        textscroll=Gtk.ScrolledWindow();textscroll.set_min_content_height(140);self.text=Gtk.TextView();self.text.set_monospace(True);self.text.set_editable(False);textscroll.add(self.text)
        self.stack.add_titled(textscroll,"text","Recognized lines")
        reviewbox=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        self.crop=Gtk.Image();self.crop.set_halign(Gtk.Align.START);crop_sc=Gtk.ScrolledWindow();crop_sc.set_min_content_height(45);crop_sc.set_max_content_height(90);crop_sc.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);crop_sc.add(self.crop)
        reviewbox.pack_start(label("Selected original row (open Original scan for full-size detail)","naija-muted"),False,False,0);reviewbox.pack_start(crop_sc,False,False,0)
        self.view=styled(Gtk.TreeView(),"naija-table");sc=Gtk.ScrolledWindow();sc.set_min_content_height(120);sc.add(self.view);reviewbox.pack_start(sc,True,True,0)
        self.coverage=Gtk.CheckButton(label="I checked the original page: selected rows and column headings cover the intended data.");reviewbox.pack_start(self.coverage,False,False,0)
        self.stack.add_titled(reviewbox,"review","Verify & correct")
        self.pack_start(label("Inspect all figures, dates, signs and references against the scan. Double-click a cell to correct it; checking a row is your confirmation, not bank authentication. Unrecognized or omitted rows require manual checking.","naija-muted",wrap=True),False,False,0)
        self.file.connect("file-set",self.invalidate_source);self.page.connect("value-changed",self.invalidate_source)
        for widget,signal in [(self.header,"value-changed"),(self.last,"value-changed"),(self.starts,"changed")]:widget.connect(signal,self.invalidate_review)
        self.coverage.connect("toggled",self.coverage_changed);self.view.get_selection().connect("changed",self.show_crop)
        self.stack.set_visible_child_name("image");self.sync()
    def sync(self):
        has=self.scan is not None
        self.read.set_sensitive(available() and not self._busy);self.demo.set_sensitive(available() and not self._busy)
        for widget in (self.header,self.last,self.starts,self.suggest,self.preview_button):widget.set_sensitive(has)
        self.coverage.set_sensitive(self.review is not None)
        self.save.set_sensitive(self.review is not None and self.review.ready)
        self.save.set_label(f"Save {len(self.review.rows)} reviewed rows" if self.review else "Save reviewed CSV")
        self.continue_button.set_sensitive(self.last_export is not None)
    def invalidate_review(self,*_):
        self.review=None;self.last_export=None;self.view.set_model(None);self.crop.clear()
        for column in self.view.get_columns():self.view.remove_column(column)
        self.coverage.set_active(False);self.sync()
    def invalidate_source(self,*_):
        self.generation+=1;self.scan=None;self.pixbuf=None;self.image.clear();self.text.get_buffer().set_text("");self.invalidate_review();self.stack.set_visible_child_name("image")
        self.status.set_text("Read the selected page before reviewing recognized values." if available() else "Scan OCR disabled: "+ocr_status()[1]+". CSV and XLSX remain available.")
    def show_scan(self,page):
        self.scan=page
        rgb=bytearray(len(page.pixels)*3);rgb[0::3]=page.pixels;rgb[1::3]=page.pixels;rgb[2::3]=page.pixels
        self.pixbuf=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(rgb)),GdkPixbuf.Colorspace.RGB,False,8,page.width,page.height,page.width*3)
        self.image.set_from_pixbuf(self.pixbuf)
        self.header.set_range(1,max(1,len(page.lines)-1));self.last.set_range(2,max(2,len(page.lines)))
        self.header.set_value(1);self.last.set_value(2);self.starts.set_text("")
        self.text.get_buffer().set_text("\n".join(f"{i:3d} | "+"  ".join(f"[{w.x}] {w.text}" for w in line) for i,line in enumerate(page.lines,1)))
        self.stack.set_visible_child_name("text");self.status.set_text(f"Page {page.page}: {len(page.lines)} recognized lines. Numbers in brackets are pixel positions; choose the exact header and data range.");self.sync()
    def read_async(self,demo=False):
        if self._busy:return
        self.invalidate_source();name=self.file.get_filename()
        if not available():return
        if not name:self.status.set_text("Choose a local PDF first.");return
        number=self.page.get_value_as_int();generation=self.generation;self._busy=True;self.sync();self.status.set_text("Recognizing page locally. This may take up to one minute…")
        def done(scan,error):
            self._busy=False;self.sync()
            if generation!=self.generation:return False
            if error:self.status.set_text(error)
            else:
                self.show_scan(scan)
                if demo:
                    self.header.set_value(3);self.last.set_value(6)
                    if self.suggest_columns():self.preview()
            return False
        def worker():
            try:scan=read_scan(Path(name),number);GLib.idle_add(done,scan,None)
            except (OSError,ValueError) as exc:GLib.idle_add(done,None,str(exc))
        threading.Thread(target=worker,daemon=True).start()
    def read_sync(self):
        if self._busy:return False
        self.invalidate_source();name=self.file.get_filename()
        if not available() or not name:return False
        try:page=read_scan(Path(name),self.page.get_value_as_int())
        except (OSError,ValueError) as exc:self.status.set_text(str(exc));return False
        self.show_scan(page);return True
    def load_demo(self):
        self.file.set_filename(str(ROOT/"examples"/"synthetic-scanned.pdf"));self.page.set_value(1);self.read_async(demo=True)
    def suggest_columns(self):
        if self.scan is None:return False
        try:starts=suggest_starts(self.scan,self.header.get_value_as_int())
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.starts.set_text(",".join(map(str,starts)));return True
    def preview(self):
        self.invalidate_review()
        if self.scan is None:return False
        try:self.review=select_table(self.scan,self.header.get_value_as_int(),self.last.get_value_as_int(),tuple(int(x.strip()) for x in self.starts.get_text().split(",")))
        except ValueError as exc:self.status.set_text(f"Cannot create review: {exc}");return False
        model=Gtk.ListStore(bool,str,str,*([str]*len(self.review.headers)))
        toggle=Gtk.CellRendererToggle();toggle.connect("toggled",self.toggle_row);self.view.append_column(Gtk.TreeViewColumn("Checked",toggle,active=0))
        for i,title in enumerate(("OCR line","Min confidence",*self.review.headers),1):
            cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END);cell.set_property("ypad",5)
            if i>=3:cell.set_property("editable",True);cell.connect("edited",self.edit_cell,i-3)
            col=Gtk.TreeViewColumn(title,cell,text=i);col.set_resizable(True);col.set_min_width(72 if i<=2 else 100);self.view.append_column(col)
        for n,values,conf in self.review.rows:model.append([False,str(n),f"{conf:.0f}%",*values])
        self.view.set_model(model);self.stack.set_visible_child_name("review");self.view.get_selection().select_path(Gtk.TreePath.new_from_string("0"));self.update_status();return True
    def update_status(self):
        if self.review:self.status.set_text(f"{len(self.review.confirmed)}/{len(self.review.rows)} rows checked. Confidence is a recognition estimate, not proof of accuracy. Confirm coverage before saving.")
        self.sync()
    def toggle_row(self,_,path):
        if self.review is None:return
        index=int(path);checked=index not in self.review.confirmed;self.review.confirm(index,checked);self.view.get_model()[index][0]=checked;self.last_export=None;self.view.get_selection().select_path(Gtk.TreePath.new_from_string(path));self.update_status()
    def edit_cell(self,_,path,value,column):
        if self.review is None:return
        index=int(path)
        try:self.review.edit(index,column,value)
        except ValueError as exc:self.status.set_text(str(exc));return
        self.view.get_model()[index][column+3]=value.strip();self.view.get_model()[index][0]=False;self.coverage.set_active(False);self.last_export=None;self.update_status()
    def show_crop(self,selection):
        model,it=selection.get_selected()
        if it is None or self.review is None or self.pixbuf is None:self.crop.clear();return
        number=int(model[it][1]);words=self.scan.lines[number-1]
        y=max(0,min(w.y for w in words)-16);bottom=min(self.scan.height,max(w.y+w.h for w in words)+16)
        crop=self.pixbuf.new_subpixbuf(0,y,self.scan.width,bottom-y)
        if crop.get_width()>1000:
            crop=crop.scale_simple(1000,max(1,round(crop.get_height()*1000/crop.get_width())),GdkPixbuf.InterpType.BILINEAR)
        self.crop.set_from_pixbuf(crop)
    def coverage_changed(self,*_):
        if self.review:self.review.confirm_coverage(self.coverage.get_active());self.last_export=None;self.update_status()
    def export_preview(self,dest):
        if self.review is None:raise ValueError("Preview scan rows first")
        self.review.export(dest);self.last_export=Path(dest).resolve();self.sync()
    def continue_to_review(self):
        if self.last_export is not None:self.on_continue(self.last_export)
    def save_dialog(self,*_):
        if self.review is None or not self.review.ready:return
        dlg=Gtk.FileChooserDialog(title="Save user-reviewed OCR rows as new CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT);dlg.set_current_name("reviewed-scan.csv")
        answer=dlg.run();name=dlg.get_filename();dlg.destroy()
        if answer==Gtk.ResponseType.ACCEPT and name:
            try:self.export_preview(Path(name))
            except (ValueError,OSError,csv.Error) as exc:self.status.set_text(str(exc))
            else:self.status.set_text("Saved user-reviewed rows with the OCR provenance marker. Map the new CSV in Statement Review.")
