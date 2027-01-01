"""User-controlled statement categories, explicit rule preview and private session persistence."""
from pathlib import Path
import csv
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Pango
from desktop_style import styled,label,primary_button,secondary_button,focused_hero,metric_cards
from statement_toolkit import source_location,origin_location
from statement_categories import CategorySession,UNCATEGORIZED,direction,rule_key
from insights_gui import display_money

LIMIT=200
METHOD={"manual_override":"Manual label","manual_uncategorized":"Manual uncategorized","user_rule":"User rule","unclassified":"Unclassified"}
DIR={"in":"Money in","out":"Money out","both":"Both directions"}
class CategoryPanel(Gtk.Box):
    def __init__(self,current_snapshot,on_back):
        super().__init__(orientation=Gtk.Orientation.VERTICAL,spacing=7);self.set_border_width(12)
        self.current_snapshot=current_snapshot;self.on_back=on_back;self.session=None;self.rule_plan=None;self.selected_lines=[];self.summary_items=[];self.rule_items=[];self.all_summary_items=[];self.all_rule_items=[];self._updating=False
        self.pack_start(focused_hero("Organize your payments","Your labels and exact-match rules. No income, expense or tax classification is guessed.","STATEMENT WORKSPACE / USER CATEGORIES"),False,False,0)
        strip,self.metrics=metric_cards([("labeled","LABELED ROWS","Manual or user rule",None),("unlabeled","UNCATEGORIZED","Review when ready",None),("rules","USER RULES","Explicit exact matches",None),("out","GROSS MONEY OUT","All selected rows",None)],compact=True)
        self.metrics_strip=strip;self.pack_start(strip,False,False,0)
        self.context=label("Preview a statement first.","naija-muted",wrap=True);self.pack_start(self.context,False,False,0)
        self.stack=Gtk.Stack();self.stack.set_vhomogeneous(False);self.stack.set_hhomogeneous(False)
        tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");tabs.set_stack(self.stack);tabs.set_halign(Gtk.Align.START)
        actions=Gtk.Box(spacing=6);self.pack_start(actions,False,False,0);actions.pack_start(tabs,True,True,0)
        self.search=Gtk.SearchEntry();self.search.set_width_chars(12);self.search.set_placeholder_text("Find rows");actions.pack_start(self.search,False,False,0)
        self.save=primary_button("Export row labels",self.save_dialog);actions.pack_end(self.save,False,False,0)
        self.save_session_button=secondary_button("Save session",lambda _:self.save_session_dialog());actions.pack_end(self.save_session_button,False,False,0)
        menu=styled(Gtk.MenuButton(label="File actions"),"naija-secondary");actions.pack_end(menu,False,False,0)
        pop=Gtk.Popover.new(menu);opts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);opts.set_border_width(8)
        for title,method in [("Restore category session",self.restore_session_dialog),("Save reusable rules",self.save_rules_dialog),("Load and apply rules",self.load_rules_dialog),("Back to financial insights",self.on_back)]:
            opts.pack_start(secondary_button(title,lambda _,cb=method:(pop.popdown(),cb())),False,False,0)
        pop.add(opts);opts.show_all();menu.set_popover(pop)
        self.pack_start(self.stack,True,True,0)
        rows=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6);self.stack.add_titled(rows,"rows","Transactions")
        bar=Gtk.Box(spacing=6);rows.pack_start(bar,False,False,0)
        self.filter=Gtk.ComboBoxText();self.filter.append("all","All categories");self.filter.set_active_id("all");bar.pack_start(self.filter,False,False,0)
        self.row_context=label("Select a row to label it.","naija-muted",wrap=True);bar.pack_start(self.row_context,True,True,0)
        self.row_store,self.row_view=self.table(("Source","Date","Description","Money in","Money out","Category","Assignment"),(80,90,150,85,85,110,100))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(135);sc.add(self.row_view);rows.pack_start(sc,True,True,0)
        editor=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5),"naija-panel");rows.pack_start(editor,False,False,0)
        self.selected_context=label("Select a source row.","naija-muted",wrap=True);editor.pack_start(self.selected_context,False,False,0)
        erow=Gtk.Box(spacing=5);editor.pack_start(erow,False,False,0);erow.pack_start(label("Your category"),False,False,0)
        self.category=Gtk.Entry();self.category.set_placeholder_text("e.g. Food, transport, subscriptions");self.category.set_max_length(48);self.category.set_hexpand(True);self.category.get_accessible().set_name("Enter user category")
        self.completion_store=Gtk.ListStore(str);completion=Gtk.EntryCompletion();completion.set_model(self.completion_store);completion.set_text_column(0);completion.set_minimum_key_length(1);self.category.set_completion(completion)
        erow.pack_start(self.category,True,True,0)
        self.assign=primary_button("Label row",lambda _:self.assign_row());erow.pack_start(self.assign,False,False,0)
        self.uncategorize=secondary_button("Uncategorize",lambda _:self.uncategorize_row());erow.pack_start(self.uncategorize,False,False,0)
        self.clear_override_button=secondary_button("Clear override",lambda _:self.clear_override());erow.pack_start(self.clear_override_button,False,False,0)
        rulebar=Gtk.Box(spacing=5);editor.pack_start(rulebar,False,False,0)
        self.rule_hint=label("Rule matches the exact normalized description, movement direction and currency.","naija-muted",wrap=True);rulebar.pack_start(self.rule_hint,True,True,0)
        self.preview_rule_button=secondary_button("Preview rule",lambda _:self.preview_rule());rulebar.pack_start(self.preview_rule_button,False,False,0)
        self.apply_rule_button=primary_button("Apply rule",lambda _:self.apply_rule());rulebar.pack_start(self.apply_rule_button,False,False,0)
        summary=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);self.stack.add_titled(summary,"summary","Category totals")
        summary.pack_start(label("All selected rows, including uncategorized and duplicate hints. These labels do not establish accounting income or expenses.","naija-muted",wrap=True),False,False,0)
        self.summary_store,self.summary_view=self.table(("Category","Rows","Money in","Money out","Net movement","Manual","Rule"),(150,65,100,100,100,65,65))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(120);sc.add(self.summary_view);summary.pack_start(sc,True,True,0)
        self.view_category=secondary_button("View selected category rows",lambda _:self.show_category());summary.pack_start(self.view_category,False,False,0)
        rules=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);self.stack.add_titled(rules,"rules","Rules")
        rules.pack_start(label("Rules are user-authorized exact description/direction/currency matches. A manual row decision always takes priority. Templates may contain private descriptions.","naija-muted",wrap=True),False,False,0)
        self.rule_store,self.rule_view=self.table(("Currency","Direction","Exact normalized description","Category","Matches"),(75,105,220,150,80))
        sc=Gtk.ScrolledWindow();sc.set_min_content_height(120);sc.add(self.rule_view);rules.pack_start(sc,True,True,0)
        self.remove_button=secondary_button("Remove selected rule",lambda _:self.remove_rule());rules.pack_start(self.remove_button,False,False,0)
        from category_trends_gui import TrendsPanel
        self.trends=TrendsPanel(lambda:self.sync());self.stack.add_titled(self.trends,"trends","Monthly trends")
        self.status=label("Categories are local annotations, not changes to source transactions.","naija-muted",wrap=True);self.pack_start(self.status,False,False,0)
        self.stack.set_visible_child_name("rows");self.stack.connect("notify::visible-child-name",self.mode_changed)
        self.search.connect("search-changed",self.search_changed)
        self.filter.connect("changed",lambda _:self.render_rows() if not self._updating else None)
        self.row_view.get_selection().connect("changed",self.row_selected);self.category.connect("changed",lambda _:self.invalidate_rule())
        self.sync()
    def table(self,heads,widths):
        store=Gtk.ListStore(*([str]*len(heads)));view=styled(Gtk.TreeView(model=store),"naija-table")
        for i,(head,width) in enumerate(zip(heads,widths)):
            cell=Gtk.CellRendererText();cell.set_property("ellipsize",Pango.EllipsizeMode.END);cell.set_property("ypad",6)
            col=Gtk.TreeViewColumn(head,cell,text=i);col.set_min_width(width);col.set_resizable(True);col.set_expand("Description" in head or "description" in head or head=="Category")
            if head in ("Money in","Money out","Net movement","Rows","Matches","Manual","Rule"):cell.set_property("xalign",1.0)
            view.append_column(col)
        return store,view
    def can_export(self):
        snap=self.current_snapshot()
        return self.session is not None and snap is not None and snap.fingerprint==self.session.snapshot.fingerprint and snap.source==self.session.snapshot.source
    def refresh(self):
        snap=self.current_snapshot()
        if snap is None:return False
        if self.session is not None and self.session.snapshot.fingerprint==snap.fingerprint and self.session.snapshot.source==snap.source:
            self.render_all();return True
        if self.session is not None and self.session.dirty:
            dialog=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.NONE,text="Previous category session has unsaved changes")
            dialog.format_secondary_text("Save the previous snapshot's annotations before switching, or explicitly discard them.")
            dialog.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Discard changes",Gtk.ResponseType.REJECT,"Save previous session",Gtk.ResponseType.APPLY)
            response=dialog.run();dialog.destroy()
            if response==Gtk.ResponseType.APPLY:
                if not self.save_session_dialog(allow_stale=True):return False
            elif response!=Gtk.ResponseType.REJECT:return False
        self.session=CategorySession(snap);self._updating=True;self.search.set_text("");self.filter.set_active_id("all");self._updating=False
        self.render_all();return True
    def selected_line(self):
        model,it=self.row_view.get_selection().get_selected()
        if it is None:return None
        idx=model.get_path(it).get_indices()[0];return self.selected_lines[idx] if idx<len(self.selected_lines) else None
    def sync(self):
        active=self.session is not None and self.can_export()
        selected=active and self.selected_line() is not None
        for widget in (self.assign,self.uncategorize,self.clear_override_button,self.preview_rule_button):widget.set_sensitive(selected)
        self.apply_rule_button.set_sensitive(bool(selected and self.rule_plan))
        self.save_session_button.set_sensitive(active);self.save.set_sensitive(active)
        mode=self.stack.get_visible_child_name()
        self.save.set_label({"rows":"Export row labels","summary":"Export totals","rules":"Save rules JSON","trends":"Export trends CSV"}.get(mode,"Export"))
        if mode=="trends":self.save.set_sensitive(active and self.trends.can_export())
        self.metrics_strip.set_visible(mode!="trends");self.status.set_visible(mode!="trends")
        self.search.set_sensitive(active)
    def render_all(self):
        if not self.session:return
        s=self.session;totals=s.totals();scope="Selected currency group only" if s.scope=="selected_currency_group" else "All selected source rows"
        labeled=sum(len(g.rows) for g in totals if g.label is not None);unlabeled=len(s.rows)-labeled
        self.metrics["labeled"].set_text(str(labeled));self.metrics["unlabeled"].set_text(str(unlabeled));self.metrics["rules"].set_text(str(len(s.rules)))
        self.metrics["out"].set_text(s.snapshot.currency+" "+display_money(sum(r.debit for r in s.rows.values()),s.snapshot.currency))
        self.context.set_text(f"{s.snapshot.currency} · {len(s.rows)} rows · {scope} · "+("Unsaved category changes" if s.dirty else "No unsaved category changes"))
        current=self.filter.get_active_id();self._updating=True;self.filter.remove_all();self.filter.append("all","All categories");self.filter.append("none","Uncategorized")
        ids={"all","none"}
        for g in totals:
            if g.label is not None:ident="label:"+g.label;self.filter.append(ident,g.label);ids.add(ident)
        self.filter.set_active_id(current if current in ids else "all");self._updating=False
        self.completion_store.clear()
        for name in sorted({g.label for g in totals if g.label is not None}|{r.label for r in s.rules.values()},key=str.casefold):self.completion_store.append([name])
        self.all_summary_items=totals;self.all_rule_items=sorted(s.rules);self.render_group_views()
        self.render_rows()
        if self.stack.get_visible_child_name()=="trends":self.trends.refresh(s)
        self.sync()
    def render_group_views(self):
        if not self.session:return
        s=self.session;mode=self.stack.get_visible_child_name();q=self.search.get_text().casefold().strip()
        summary=[g for g in self.all_summary_items if mode!="summary" or not q or q in (g.label or UNCATEGORIZED).casefold()]
        rules=[k for k in self.all_rule_items if mode!="rules" or not q or q in " ".join((*k,s.rules[k].label)).casefold()]
        self.summary_items=summary[:LIMIT];self.summary_store.clear()
        for g in self.summary_items:self.summary_store.append([g.label or UNCATEGORIZED,str(len(g.rows)),display_money(g.credits,s.snapshot.currency),display_money(g.debits,s.snapshot.currency),display_money(g.credits-g.debits,s.snapshot.currency),str(g.manual_rows),str(g.rule_rows)])
        counts=s.rule_counts();self.rule_items=rules[:LIMIT];self.rule_store.clear()
        for key in self.rule_items:
            rule=s.rules[key];self.rule_store.append([rule.currency,DIR[rule.direction],rule.description_key,rule.label,str(counts.get(key,0))])
        if mode=="summary":self.status.set_text(f"{len(self.summary_items)} of {len(summary)} matching categories shown; export includes all {len(self.all_summary_items)} categories.")
        elif mode=="rules":self.status.set_text(f"{len(self.rule_items)} of {len(rules)} matching rules shown; reusable template contains all {len(self.all_rule_items)} rules.")
    def search_changed(self,*_):
        if self._updating:return
        mode=self.stack.get_visible_child_name()
        if mode=="rows":self.render_rows()
        elif mode=="trends":self.trends.filter(self.search.get_text())
        else:self.render_group_views()
    def render_rows(self):
        if not self.session or self._updating:return
        old=self.selected_line();query=self.search.get_text().casefold().strip();filter_id=self.filter.get_active_id();matches=[]
        for line,row in self.session.rows.items():
            a=self.session.assignment(line)
            if filter_id=="none" and a.label is not None:continue
            if filter_id and filter_id.startswith("label:") and a.label!=filter_id[6:]:continue
            if query and query not in f"{line} {row.date} {row.description} {row.reference} {a.label or UNCATEGORIZED}".casefold():continue
            matches.append((line,row,a))
        self.selected_lines=[line for line,_,_ in matches[:LIMIT]];self._updating=True;self.row_store.clear()
        currency=self.session.snapshot.currency
        for line,row,a in matches[:LIMIT]:
            self.row_store.append([source_location(row),row.date,row.description,display_money(row.credit,currency),display_money(row.debit,currency),a.label or UNCATEGORIZED,METHOD[a.method]])
        sel=self.row_view.get_selection()
        if self.selected_lines:sel.select_path(Gtk.TreePath.new_from_string(str(self.selected_lines.index(old) if old in self.selected_lines else 0)))
        self._updating=False;self.row_context.set_text(f"{min(len(matches),LIMIT)} of {len(matches)} matching rows · export covers all {len(self.session.rows)}")
        self.row_selected(sel)
    def row_selected(self,*_):
        if self._updating:return
        self.rule_plan=None;line=self.selected_line()
        if line is None or not self.session:
            self.selected_context.set_text("Select a row.");self.category.set_text("")
        else:
            row=self.session.row(line);a=self.session.assignment(line)
            location=source_location(row)+(" · "+origin_location(row) if origin_location(row) else "")
            self.selected_context.set_text(f"{location} · {DIR[direction(row)]} · {row.description} · {a.label or UNCATEGORIZED} ({METHOD[a.method]})")
            self.category.set_text(a.label or "")
        self.invalidate_rule();self.sync()
    def invalidate_rule(self):
        self.rule_plan=None;self.rule_hint.set_text("Rule matches exact normalized description, direction and currency; manual decisions take priority.");self.sync()
    def assign_row(self):
        try:
            if not self.can_export():raise ValueError("Reopen categories for the current statement")
            value=self.category.get_text()
            if not value.strip():raise ValueError("Enter a category or choose Uncategorize")
            self.session.set_override(self.selected_line(),value)
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.render_all();self.status.set_text("Manual label applied to the selected source row only.");return True
    def uncategorize_row(self):
        try:
            if not self.can_export():raise ValueError("Reopen categories for the current statement")
            self.session.set_override(self.selected_line(),None)
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.render_all();self.status.set_text("Selected row explicitly uncategorized; any rule remains overridden.");return True
    def clear_override(self):
        try:
            if not self.can_export():raise ValueError("Reopen categories for the current statement")
            self.session.clear_override(self.selected_line())
        except ValueError as exc:self.status.set_text(str(exc));return False
        self.render_all();self.status.set_text("Manual override cleared; an applicable user rule can now label this row.");return True
    def preview_rule(self):
        self.rule_plan=None
        try:
            if not self.can_export():raise ValueError("Reopen categories for the current statement")
            line=self.selected_line();rule,count,overrides=self.session.preview_rule(line,self.category.get_text())
            if rule.key in self.session.rules and self.session.rules[rule.key]!=rule:raise ValueError("Conflicting rule. Remove the old rule in Rules before replacing it.")
        except ValueError as exc:self.rule_hint.set_text(str(exc));self.sync();return False
        self.rule_plan=(line,rule,count,overrides)
        self.rule_hint.set_text(f"Exact match: {count} rows · {overrides} manual overrides kept · apply label “{rule.label}”")
        self.sync();return True
    def apply_rule(self):
        if not self.rule_plan or not self.can_export():return False
        line,rule,count,overrides=self.rule_plan
        if line!=self.selected_line():self.invalidate_rule();return False
        try:
            current=self.session.preview_rule(line,self.category.get_text())
            if current!=(rule,count,overrides):raise ValueError("Preview the rule again")
            self.session.add_rule(line,rule.label)
        except ValueError as exc:self.rule_hint.set_text(str(exc));return False
        self.render_all();self.status.set_text(f"Rule applied to matching rows; {overrides} manual overrides preserved. Source untouched.");return True
    def show_category(self):
        m,it=self.summary_view.get_selection().get_selected()
        if it is None:return
        idx=m.get_path(it).get_indices()[0];item=self.summary_items[idx]
        self.stack.set_visible_child_name("rows");self.search.set_text("");self.filter.set_active_id("none" if item.label is None else "label:"+item.label)
    def remove_rule(self):
        m,it=self.rule_view.get_selection().get_selected()
        if it is None or not self.can_export():return False
        key=self.rule_items[m.get_path(it).get_indices()[0]]
        self.session.remove_rule(key);self.render_all();self.status.set_text("Selected rule removed. Manual row labels remain.");return True
    def mode_changed(self,*_):
        self._updating=True;self.search.set_text("");self._updating=False
        mode=self.stack.get_visible_child_name();self.search.set_placeholder_text({"rows":"Find rows","summary":"Find category","rules":"Find rule","trends":"Filter trends"}.get(mode,"Find"))
        if mode=="trends":self.trends.refresh(self.session)
        self.invalidate_rule();self.search_changed();self.sync()
    def chooser(self,title,action,default=None):
        dlg=Gtk.FileChooserDialog(title=title,parent=self.get_toplevel(),action=action)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new file" if action==Gtk.FileChooserAction.SAVE else "Open",Gtk.ResponseType.ACCEPT)
        if default:dlg.set_current_name(default)
        response=dlg.run();name=dlg.get_filename();dlg.destroy()
        return Path(name) if response==Gtk.ResponseType.ACCEPT and name else None
    def save_session_dialog(self,allow_stale=False):
        if self.session is None or (not allow_stale and not self.can_export()):return False
        path=self.chooser("Save private category session (exact snapshot)",Gtk.FileChooserAction.SAVE,"statement-categories.json")
        if not path:return False
        try:self.session.save(path)
        except (OSError,ValueError) as exc:self.status.set_text(str(exc));return False
        self.render_all();self.status.set_text("Saved category session. Rule descriptions may contain private information.");return True
    def restore_session_dialog(self):
        if not self.can_export():return
        path=self.chooser("Restore category session",Gtk.FileChooserAction.OPEN)
        if path is None:return
        try:loaded=CategorySession.load(self.session.snapshot,path)
        except (OSError,ValueError) as exc:self.status.set_text(str(exc));return
        if self.session.dirty and not self.confirm_replace("Replace current unsaved labels and rules?","Save the current session first if you need these annotations. The original statement remains unchanged."):return
        self.session=loaded;self.render_all();self.status.set_text("Restored the exact snapshot's category annotations.")
    def confirm_replace(self,title,detail):
        dlg=Gtk.MessageDialog(transient_for=self.get_toplevel(),modal=True,message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.OK_CANCEL,text=title)
        dlg.format_secondary_text(detail);answer=dlg.run();dlg.destroy();return answer==Gtk.ResponseType.OK
    def save_rules_dialog(self):
        if not self.can_export():return
        path=self.chooser("Save reusable rule template (private descriptions)",Gtk.FileChooserAction.SAVE,"category-rules.json")
        if path is None:return
        try:self.session.save_rules(path)
        except (OSError,ValueError) as exc:self.status.set_text(str(exc))
        else:self.status.set_text("Saved reusable rule template, without row overrides.")
    def load_rules_dialog(self):
        if not self.can_export():return
        path=self.chooser("Load reusable rules",Gtk.FileChooserAction.OPEN)
        if path is None:return
        try:rules=self.session.read_rules(path)
        except (OSError,ValueError) as exc:self.status.set_text(str(exc));return
        counts=self.session.rule_counts();matches=sum(counts.get(k,0) for k in rules);overrides=sum(1 for i in self.session.overrides if rule_key(self.session.row(i)) in rules)
        if not self.confirm_replace(f"Apply {len(rules)} rules to this snapshot?",f"{matches} rows match; {overrides} matching rows have manual overrides that will remain. This replaces the currently loaded rule set, not the source."):return
        self.session.apply_rules(rules);self.render_all();self.status.set_text("Rule template explicitly applied to this snapshot.")
    def export_preview(self,path):
        if not self.can_export():raise ValueError("Current statement changed; reopen categories")
        mode=self.stack.get_visible_child_name()
        if mode=="trends":return self.trends.export_preview(path)
        return self.session.save_rules(path) if mode=="rules" else self.session.export("summary" if mode=="summary" else "labels",path)
    def save_dialog(self,*_):
        if not self.can_export():return
        mode=self.stack.get_visible_child_name()
        if mode=="rules":return self.save_rules_dialog()
        if mode=="trends" and not self.trends.can_export():return
        name="category-comparison.csv" if mode=="trends" and self.trends.stack.get_visible_child_name()=="compare" else "monthly-category-trends.csv" if mode=="trends" else "category-totals.csv" if mode=="summary" else "row-labels.csv"
        path=self.chooser("Save private category report",Gtk.FileChooserAction.SAVE,name)
        if path is None:return
        try:self.export_preview(path)
        except (OSError,ValueError,csv.Error) as exc:self.status.set_text(str(exc))
        else:self.status.set_text("Saved category report. Save the JSON session separately to restore annotations.")
