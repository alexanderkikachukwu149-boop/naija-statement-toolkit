"""Contextual statement insights with source-linked drilldowns and explicit report export."""
from pathlib import Path
import csv
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,secondary_button,focused_hero
from statement_toolkit import format_amount,source_location,origin_location
from statement_insights import insights,export_report

LIMIT=100
MODES={"months":"Monthly movements","outflows":"Money out by description","repeats":"Recurring candidates"}
def display_money(minor,currency):
    raw=format_amount(minor,currency);minus="-" if raw.startswith("-") else ""
    whole,dot,fraction=raw.lstrip("-").partition(".")
    return minus+format(int(whole),",")+(dot+fraction if dot else "")

class InsightsPanel(Gtk.Box):
    def __init__(self,current_snapshot,on_back,on_categories=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=6);self.set_border_width(10)
        self.current_snapshot=current_snapshot;self.report=None;self.views={};self.models={};self.items={};self.on_back=on_back
        self.pack_start(focused_hero("Understand your statement","Review observed money in/out and repeated debit patterns, without guessing income, expenses or subscriptions.","STATEMENT WORKSPACE / INSIGHTS"),False,False,0)
        cards=Gtk.Box(spacing=7,homogeneous=True);self.pack_start(cards,False,False,0);self.metrics={}
        for key,caption,note in [("in","MONEY IN","Gross credits"),("out","MONEY OUT","Gross debits"),("net","NET MOVEMENT","Not account balance"),("repeats","RECURRING CANDIDATES","Review before relying")]:
            card=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2),"naija-card","naija-compact")
            if key=="net":styled(card,"naija-net-card")
            card.pack_start(label(caption,"naija-card-label"),False,False,0);value=label("—","naija-card-value");value.set_selectable(True)
            card.pack_start(value,False,False,0);card.pack_start(label(note,"naija-card-note",wrap=True),False,False,0)
            cards.pack_start(card,True,True,0);self.metrics[key]=value
        self.context=label("Preview a statement first.","naija-muted",wrap=True);self.pack_start(self.context,False,False,0)
        self.stack=Gtk.Stack();self.stack.set_vhomogeneous(False);self.stack.set_hhomogeneous(False)
        tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");tabs.set_stack(self.stack);tabs.set_halign(Gtk.Align.START)
        actions=Gtk.Box(spacing=7);self.pack_start(actions,False,False,0);actions.pack_start(tabs,True,True,0)
        self.search=Gtk.SearchEntry();self.search.set_width_chars(14);self.search.set_placeholder_text("Filter results");self.search.get_accessible().set_name("Filter insight results");actions.pack_start(self.search,False,False,0);self.search.connect("search-changed",self.mode_changed)
        self.save=primary_button("Export monthly CSV",self.save_dialog);actions.pack_end(self.save,False,False,0)
        actions.pack_end(secondary_button("Categories",lambda _:on_categories()) if on_categories else secondary_button("Back to review",lambda _:self.on_back()),False,False,0)
        self.results_split=Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        self.results_split.get_accessible().set_name("Resize insight results and source transactions")
        self.results_split.pack1(self.stack,True,False)
        self.pack_start(self.results_split,True,True,0)
        for mode,columns in [("months",("Month","Money in","Money out","Net movement","Rows","Dup. hints")),
                             ("outflows",("Description","Money out","Rows","Dup. hints")),
                             ("repeats",("Description","Exact debit","Occurrences","First date","Last date"))]:
            page=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
            if mode=="months":
                graph=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-panel")
                graph.pack_start(label("Last 12 observed months · gross credits and debits","naija-section-title"),False,False,0)
                graph.pack_start(label("Teal = money in     Gold = money out     Missing months are not assumed to be zero.","naija-muted",wrap=True),False,False,0)
                self.chart=Gtk.DrawingArea();self.chart.set_size_request(-1,78);self.chart.get_accessible().set_name("Gross money in and money out in last twelve observed months; exact values are in the table");self.chart.connect("draw",self.draw_chart);graph.pack_start(self.chart,False,False,0)
                page.pack_start(graph,False,False,0)
            elif mode=="outflows":
                page.pack_start(label("Grouped by description (case and whitespace only). Not merchant identification or expense classification.","naija-muted",wrap=True),False,False,0)
            else:
                page.pack_start(label("Same description and debit-only amount, 3+ consecutive months, 25–35 day gaps; ambiguous repeats and flagged duplicates excluded. No next-payment prediction.","naija-muted",wrap=True),False,False,0)
            model=Gtk.ListStore(*([str]*len(columns)));view=styled(Gtk.TreeView(model=model),"naija-table")
            for i,title in enumerate(columns):
                cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END);cell.set_property("ypad",5)
                c=Gtk.TreeViewColumn(title,cell,text=i);c.set_resizable(True);c.set_min_width(180 if i==0 and mode!="months" else 90);c.set_expand(i==0 or (mode=="months" and i in (1,2,3)));view.append_column(c)
                if (mode=="months" and i in (1,2,3,4,5)) or (mode=="outflows" and i in (1,2,3)) or (mode=="repeats" and i in (1,2)):cell.set_property("xalign",1.0)
            view.get_selection().connect("changed",self.selected,mode)
            sc=Gtk.ScrolledWindow();sc.set_min_content_height(86 if mode=="months" else 75);sc.add(view);page.pack_start(sc,True,True,0)
            self.stack.add_titled(page,mode,MODES[mode]);self.models[mode]=model;self.views[mode]=view
        evidence=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4),"naija-panel")
        self.results_split.pack2(evidence,False,True)
        self.results_split.set_position(266)
        evidence.pack_start(label("SOURCE TRANSACTIONS","naija-eyebrow"),False,False,0)
        self.evidence_label=label("Select a result to see the original rows.","naija-muted",wrap=True);evidence.pack_start(self.evidence_label,False,False,0)
        self.evidence_store=Gtk.ListStore(str,str,str,str,str,str)
        view=styled(Gtk.TreeView(model=self.evidence_store),"naija-table")
        for i,title in enumerate(("Date","Original source","Description","Money out","Money in","Reference")):
            cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END)
            c=Gtk.TreeViewColumn(title,cell,text=i);c.set_resizable(True);c.set_min_width({0:88,1:170,2:170,3:85,4:85,5:95}[i]);c.set_expand(i==2);view.append_column(c)
            if i in (3,4):cell.set_property("xalign",1.0)
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(76);sc.add(view);evidence.pack_start(sc,True,True,0)
        self.status=label("Analyses include duplicate hints in gross totals. No transactions are modified or removed.","naija-muted",wrap=True);self.pack_start(self.status,False,False,0)
        self.stack.connect("notify::visible-child-name",self.mode_changed);self.stack.set_visible_child_name("months");self.save.set_sensitive(False)
    def refresh(self):
        snap=self.current_snapshot()
        if snap is None:
            self.report=None;self.items={}
            for model in self.models.values():model.clear()
            for val in self.metrics.values():val.set_text("—")
            self.context.set_text("Preview a statement before opening insights.");self.evidence_store.clear();self.chart.queue_draw();self.save.set_sensitive(False);return
        if self.report is not None and self.report.snapshot.fingerprint==snap.fingerprint and self.report.snapshot.source==snap.source:
            self.mode_changed();return
        self.report=insights(snap)
        r=self.report;currency=r.currency;money=lambda n:display_money(n,currency)
        for k,n in [("in",r.credits),("out",r.debits),("net",r.credits-r.debits)]:self.metrics[k].set_text(currency+" "+money(n))
        self.metrics["repeats"].set_text(str(len(r.repeats)))
        self.context.set_text(f"{currency} · {len(snap.rows)} selected rows · {len(r.months)} observed months · "+("Selected currency group only" if r.scope=="selected_currency_group" else "Full normalized snapshot (not current table filter)")+" · No completeness claim")
        self.search.set_text("")
        self.items={}
        for mode in MODES:self.populate(mode,"")
        self.chart.queue_draw();self.mode_changed()
    def populate(self,mode,query):
        if self.report is None:return 0
        currency=self.report.currency;money=lambda n:display_money(n,currency)
        groups=getattr(self.report,mode)
        query=query.casefold().strip()
        matches=[g for g in groups if not query or query in (g.key if mode=="months" else g.description).casefold()]
        self.items[mode]=matches[:LIMIT];model=self.models[mode];model.clear()
        for g in self.items[mode]:
            if mode=="months":model.append([g.key,money(g.credits),money(g.debits),money(g.net),str(len(g.rows)),str(g.duplicate_hints)])
            elif mode=="outflows":model.append([g.description,money(g.total),str(len(g.rows)),str(g.duplicate_hints)])
            else:model.append([g.description,money(g.amount),str(len(g.rows)),g.rows[0].date,g.rows[-1].date])
        return len(matches)
    def mode_changed(self,*_):
        mode=self.stack.get_visible_child_name()
        self.evidence_store.clear()
        if self.report is None or mode not in MODES:return
        matched=self.populate(mode,self.search.get_text());count=len(getattr(self.report,mode));shown=len(self.items[mode])
        self.status.set_text(f"{shown} of {matched} matching results shown ({count} total). Export includes all {count} groups; candidate exports include every occurrence. No transaction changes.")
        self.save.set_label({"months":"Export monthly CSV","outflows":"Export description CSV","repeats":"Export candidates CSV"}[mode])
        self.save.set_sensitive(self.can_export())
        sel=self.views[mode].get_selection()
        if shown:sel.select_path(Gtk.TreePath.new_from_string("0"));self.selected(sel,mode)
        else:self.evidence_label.set_text("No matching results in this selected snapshot.")
    def selected(self,selection,mode):
        if mode!=self.stack.get_visible_child_name() or self.report is None:return
        model,it=selection.get_selected();self.evidence_store.clear()
        if it is None:self.evidence_label.set_text("Select a result to inspect source rows.");return
        idx=model.get_path(it).get_indices()[0]
        if mode not in self.items or idx>=len(self.items[mode]):return
        g=self.items[mode][idx];currency=self.report.currency
        for r in g.rows[:LIMIT]:
            source=source_location(r)+(" · "+origin_location(r) if origin_location(r) else "")
            self.evidence_store.append([r.date,source,r.description,display_money(r.debit,currency),display_money(r.credit,currency),r.reference])
        self.evidence_label.set_text(f"Showing {min(len(g.rows),LIMIT)} of {len(g.rows)} source rows for this result. Original statement remains unchanged.")
    def can_export(self):
        snap=self.current_snapshot()
        return self.report is not None and snap is not None and self.report.snapshot.fingerprint==snap.fingerprint and self.report.snapshot.source==snap.source
    def export_preview(self,path):
        if not self.can_export():raise ValueError("Current snapshot changed; reopen insights")
        return export_report(self.report,self.stack.get_visible_child_name(),path)
    def save_dialog(self,*_):
        if not self.can_export():return
        mode=self.stack.get_visible_child_name()
        dialog=Gtk.FileChooserDialog(title="Save separate private insights CSV",parent=self.get_toplevel(),action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new CSV",Gtk.ResponseType.ACCEPT)
        dialog.set_current_name("statement-"+mode+".csv")
        warning="Aggregate monthly values can still be sensitive." if mode=="months" else "Descriptions and candidate references may contain private information. Review before sharing."
        dialog.set_extra_widget(label(warning,"naija-muted",wrap=True))
        result=dialog.run();name=dialog.get_filename();dialog.destroy()
        if result==Gtk.ResponseType.ACCEPT and name:
            try:self.export_preview(Path(name))
            except (OSError,ValueError,csv.Error) as exc:self.status.set_text(str(exc))
            else:self.status.set_text("Saved separate insights report; original data unchanged.")
    def draw_chart(self,widget,cr):
        if self.report is None:return False
        months=self.report.months[-12:]
        if not months:return False
        width=widget.get_allocated_width();height=widget.get_allocated_height()
        peak=max(max(m.credits,m.debits) for m in months) or 1
        left=96;base=height-24;top=17;usable=max(1,width-left-12);slot=usable/len(months);bar=min(57,max(3,slot/3))
        cr.select_font_face("Sans");cr.set_font_size(10)
        for frac in (0,.5,1):
            y=base-(base-top)*frac
            cr.set_source_rgb(.88,.91,.88);cr.move_to(left,y);cr.line_to(width-12,y);cr.stroke()
        cr.set_source_rgb(.30,.40,.34);cr.move_to(4,top+4);cr.show_text(display_money(peak,self.report.currency)[:18]);cr.move_to(4,base+4);cr.show_text("0")
        for i,m in enumerate(months):
            center=left+(i+.5)*slot
            for offset,n,color in [(-bar-1,m.credits,(.08,.46,.34)),(1,m.debits,(.79,.55,.21))]:
                h=(base-top)*(n/peak)
                cr.set_source_rgb(*color);cr.rectangle(center+offset,base-h,bar,h);cr.fill()
            cr.set_source_rgb(.25,.36,.31);text=m.key if slot>=90 else m.key[2:];ext=cr.text_extents(text);cr.move_to(center-ext[2]/2,base+15);cr.show_text(text)
        return False
