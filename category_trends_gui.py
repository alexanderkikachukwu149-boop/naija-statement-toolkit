"""Monthly user-category trends and explicit two-month comparisons."""
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,metric_cards
from insights_gui import display_money
from category_trends import category_trends,compare_months,classification_fingerprint,export_trends,verify_current
from statement_categories import UNCATEGORIZED
from statement_toolkit import source_location,origin_location

LIMIT=200
class TrendsPanel(Gtk.Box):
    def __init__(self,on_change):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=6)
        self.on_change=on_change;self.session=None;self.report=None;self.comparison=None;self.query="";self._busy=False;self.month_items=[];self.compare_items=[]
        self.stack=Gtk.Stack();self.stack.set_hhomogeneous(False);self.stack.set_vhomogeneous(False)
        tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");tabs.set_stack(self.stack);tabs.set_halign(Gtk.Align.START)
        self.pack_start(tabs,False,False,0);self.pack_start(self.stack,True,True,0)
        monthly=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4);self.stack.add_titled(monthly,"monthly","Monthly detail")
        monthly.pack_start(label("Gross movement by user label and observed month. Missing months are not assumed to be zero.","naija-muted",wrap=True),False,False,0)
        self.month_store,self.month_view=self.table(("Month","Category","Rows","Money in","Money out","Net movement","Dup. hints"),(88,150,60,100,100,100,75))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(95);sc.add(self.month_view);monthly.pack_start(sc,True,True,0)
        comparing=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4);self.stack.add_titled(comparing,"compare","Compare months")
        controls=styled(Gtk.Box(spacing=6),"naija-panel");comparing.pack_start(controls,False,False,0)
        controls.pack_start(label("Month A"),False,False,0);self.a=Gtk.ComboBoxText();self.a.get_accessible().set_name("First observed month A");controls.pack_start(self.a,False,False,0)
        controls.pack_start(label("Month B"),False,False,0);self.b=Gtk.ComboBoxText();self.b.get_accessible().set_name("Second observed month B");controls.pack_start(self.b,False,False,0)
        self.compare_button=primary_button("Compare B − A",lambda _:self.calculate());controls.pack_start(self.compare_button,False,False,0)
        self.period_context=label("Select two different observed months. No full-month coverage is implied.","naija-muted",wrap=True);controls.pack_start(self.period_context,True,True,0)
        strip,self.metrics=metric_cards([("in","MONEY IN CHANGE","B minus A",None),("out","MONEY OUT CHANGE","B minus A",None),("net","NET CHANGE","Not profit or balance",None)],compact=True)
        comparing.pack_start(strip,False,False,0)
        self.compare_store,self.compare_view=self.table(("Category","A money in","B money in","Δ in","A money out","B money out","Δ out","A/B rows"),(145,90,90,85,90,90,85,70))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(90);sc.add(self.compare_view);comparing.pack_start(sc,True,True,0)
        comparing.pack_start(label("Zero in a category means no observed rows with that label in that selected month; it does not prove no actual spending.","naija-muted",wrap=True),False,False,0)
        e=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-panel");self.pack_start(e,False,False,0)
        e.pack_start(label("SOURCE TRANSACTIONS","naija-eyebrow"),False,False,0);self.evidence=label("Select a result to inspect source rows.","naija-muted",wrap=True);e.pack_start(self.evidence,False,False,0)
        self.evidence_store,self.evidence_view=self.table(("Period","Date","Source","Description","Money in","Money out"),(70,88,160,180,90,90))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(90);sc.set_max_content_height(110);sc.add(self.evidence_view);e.pack_start(sc,False,False,0)
        self.status=label("No category trends loaded.","naija-muted",wrap=True);self.pack_start(self.status,False,False,0)
        self.month_view.get_selection().connect("changed",self.selected,"monthly")
        self.compare_view.get_selection().connect("changed",self.selected,"compare")
        self.a.connect("changed",self.invalidate_comparison);self.b.connect("changed",self.invalidate_comparison)
        self.stack.set_visible_child_name("monthly");self.stack.connect("notify::visible-child-name",self.mode_changed)
    def table(self,heads,widths):
        store=Gtk.ListStore(*([str]*len(heads)));view=styled(Gtk.TreeView(model=store),"naija-table")
        for i,(head,width) in enumerate(zip(heads,widths)):
            cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END);cell.set_property("ypad",4)
            c=Gtk.TreeViewColumn(head,cell,text=i);c.set_min_width(width);c.set_resizable(True);c.set_expand(head in {"Category","Description"})
            if head in {"Rows","Dup. hints","A/B rows","Net movement"} or "Money" in head or "money" in head or head.startswith("Δ"):cell.set_property("xalign",1.0)
            view.append_column(c)
        return store,view
    def refresh(self,session):
        if session is None:return
        if self.report and self.report.snapshot_fingerprint==session.snapshot.fingerprint and self.report.classification_fingerprint==classification_fingerprint(session):
            self.session=session;self.populate();return
        old_a=self.a.get_active_id();old_b=self.b.get_active_id()
        same=self.report is not None and self.report.snapshot_fingerprint==session.snapshot.fingerprint
        self.session=session;self.report=category_trends(session);self.comparison=None
        months=[m.month for m in self.report.periods];self._busy=True
        self.a.remove_all();self.b.remove_all()
        for month in months:self.a.append(month,month);self.b.append(month,month)
        if len(months)>=2:
            self.a.set_active_id(old_a if same and old_a in months else months[-2])
            self.b.set_active_id(old_b if same and old_b in months else months[-1])
        elif months:self.a.set_active_id(months[0]);self.b.set_active_id(months[0])
        self._busy=False;self.invalidate_comparison();self.populate();self.on_change()
    def mode_changed(self,*_):
        self.populate();self.on_change()
    def filter(self,text):
        self.query=text.strip().casefold();self.populate()
    def invalidate_comparison(self,*_):
        if self._busy:return
        self.comparison=None;self.compare_items=[];self.compare_store.clear()
        for m in self.metrics.values():m.set_text("—")
        ready=self.report is not None and len(self.report.periods)>=2 and self.a.get_active_id()!=self.b.get_active_id()
        self.compare_button.set_sensitive(ready)
        self.period_context.set_text("Compare two observed months; coverage may differ." if ready else "Two distinct observed months are required. Missing months are not zero.")
        if self.stack.get_visible_child_name()=="compare":self.evidence_store.clear();self.evidence.set_text("Compare months first.");self.status.set_text("No current monthly comparison.")
        self.on_change()
    def calculate(self):
        if not self.session or not self.report:return False
        try:verify_current(self.session,self.report);self.comparison=compare_months(self.report,self.a.get_active_id(),self.b.get_active_id())
        except ValueError as exc:self.invalidate_comparison();self.period_context.set_text(str(exc));return False
        c=self.comparison;currency=self.report.currency
        def signed(n):return currency+" "+("+" if n>0 else "")+display_money(n,currency)
        for key,value in [("in",c.b.credits-c.a.credits),("out",c.b.debits-c.a.debits),("net",c.b.net-c.a.net)]:self.metrics[key].set_text(signed(value))
        self.period_context.set_text(f"A {c.a.first_date}–{c.a.last_date} · {c.a.rows} rows; B {c.b.first_date}–{c.b.last_date} · {c.b.rows} rows. Observed ranges only.")
        self.populate();self.on_change();return True
    def populate(self):
        if not self.report:return
        self.evidence_store.clear();currency=self.report.currency;money=lambda n:display_money(n,currency)
        mode=self.stack.get_visible_child_name()
        if mode=="monthly":
            all_items=[(m,b) for m in self.report.periods for b in m.groups]
            matched=[(m,b) for m,b in all_items if not self.query or self.query in (m.month+" "+(b.label or UNCATEGORIZED)).casefold()]
            self.month_items=matched[:LIMIT];self.month_store.clear()
            for m,g in self.month_items:self.month_store.append([m.month,g.label or UNCATEGORIZED,str(g.count),money(g.credits),money(g.debits),money(g.net),str(g.duplicate_hints)])
            self.status.set_text(f"{len(self.month_items)} of {len(matched)} matching month/category results; export includes all {len(all_items)}. Observed rows, not full-month certification.")
            sel=self.month_view.get_selection()
            if self.month_items:sel.select_path(Gtk.TreePath.new_from_string("0"));self.selected(sel,"monthly")
            else:self.evidence.set_text("No matching month/category results.")
        elif self.comparison is not None:
            all_items=self.comparison.changes;matched=[c for c in all_items if not self.query or self.query in (c.label or UNCATEGORIZED).casefold()]
            self.compare_items=matched[:LIMIT];self.compare_store.clear()
            for c in self.compare_items:self.compare_store.append([c.label or UNCATEGORIZED,money(c.a.credits),money(c.b.credits),money(c.credit_change),money(c.a.debits),money(c.b.debits),money(c.debit_change),f"{c.a.count} / {c.b.count}"])
            self.status.set_text(f"{len(self.compare_items)} of {len(matched)} matching categories; export includes all {len(all_items)}. Changes are B minus A, not forecasts.")
            sel=self.compare_view.get_selection()
            if self.compare_items:sel.select_path(Gtk.TreePath.new_from_string("0"));self.selected(sel,"compare")
            else:self.evidence.set_text("No matching categories in the comparison.")
        else:self.status.set_text("Compare selected months to see their category changes.");self.evidence.set_text("No comparison selected.")
    def selected(self,selection,mode):
        if mode!=self.stack.get_visible_child_name() or not self.report:return
        model,it=selection.get_selected();self.evidence_store.clear()
        if it is None:self.evidence.set_text("Select a result to inspect source rows.");return
        idx=model.get_path(it).get_indices()[0];currency=self.report.currency
        def append(period,rows):
            for r in rows:
                location=source_location(r)+(" · "+origin_location(r) if origin_location(r) else "")
                self.evidence_store.append([period,r.date,location,r.description,display_money(r.credit,currency),display_money(r.debit,currency)])
        if mode=="monthly":
            if idx>=len(self.month_items):return
            m,g=self.month_items[idx];append(m.month,g.rows[:100])
            self.evidence.set_text(f"{m.month} · {g.label or UNCATEGORIZED} · showing {min(g.count,100)} of {g.count} source rows; month observed from {m.first_date} to {m.last_date}.")
        else:
            if idx>=len(self.compare_items):return
            c=self.compare_items[idx];append("A",c.a.rows[:50]);append("B",c.b.rows[:50])
            self.evidence.set_text(f"{c.label or UNCATEGORIZED} · A {min(c.a.count,50)}/{c.a.count} rows · B {min(c.b.count,50)}/{c.b.count} rows.")
    def can_export(self):
        if not self.report or not self.session:return False
        try:verify_current(self.session,self.report)
        except ValueError:return False
        return self.stack.get_visible_child_name()=="monthly" or self.comparison is not None
    def export_preview(self,path):
        if not self.can_export():raise ValueError("Refresh trends or compare two observed months first")
        return export_trends(self.session,self.report,path,self.comparison if self.stack.get_visible_child_name()=="compare" else None)
