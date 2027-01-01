#!/usr/bin/env python3
"""Optional Linux GTK 3 preview of local CSV statements. No network or new runtime packages."""
import argparse
import csv
import sys
import tempfile
from pathlib import Path

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, Pango

from desktop_style import ICON, apply_theme, styled, label, header_bar, rail_button, primary_button, secondary_button

from statement_toolkit import (normalize, check_balances, summarize, export, ngn,
                              read_headers, validate_mapping, load_mapping, CURRENCY_DECIMALS, format_amount,
                              summary_report, export_summary, filter_rows, save_mapping, export_issues, source_location, source_row_kind, origin_location, normalize_custom)

ROOT = Path(__file__).resolve().parent
PREVIEW_LIMIT = 100

class ToolkitWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title="Naija Statement Toolkit — Review workspace")
        self.set_default_size(1180, 650)
        self.rows = self.checks = self.source = None
        self.coverage_report=None
        self.mapping,self.mapping_source=None,None
        self.currency_groups=None;self.group_currency=None;self._group_changing=False
        apply_theme(self)
        header=header_bar("Naija Statement Toolkit","Private statement review")
        nav_toggle=styled(Gtk.ToggleButton(label="Navigation"),"naija-secondary")
        nav_toggle.set_active(True);header.pack_start(nav_toggle);self.nav_toggle=nav_toggle
        self.set_titlebar(header);self.header=header
        self.active_page="statement"
        self.back_button=secondary_button("Back to statement",lambda _:self.set_module("statement"))
        self.back_button.set_no_show_all(True);header.pack_end(self.back_button)
        root=Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,spacing=0);self.add(root)
        self.sidebar=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=6),"naija-sidebar")
        self.sidebar.set_size_request(200,-1);root.pack_start(self.sidebar,False,False,0)
        brand=Gtk.Box(spacing=9)
        if ICON.is_file():brand.pack_start(Gtk.Image.new_from_file(str(ICON)),False,False,0)
        brand_text=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1)
        brand_text.pack_start(label("NAIJA","naija-brand"),False,False,0)
        brand_text.pack_start(label("STATEMENT TOOLKIT","naija-rail-caption"),False,False,0)
        brand.pack_start(brand_text,True,True,0);self.sidebar.pack_start(brand,False,False,5)
        self.sidebar.pack_start(label("WORKSPACE","naija-rail-caption"),False,False,4)
        self.nav_overview=rail_button("Statement workspace","view-list-symbolic",lambda _:self.set_module("statement"),True)
        self.sidebar.pack_start(self.nav_overview,False,False,0)
        self.nav_compare=rail_button("Compare & reconcile","view-compare-symbolic",self.open_compare)
        self.nav_compare.set_tooltip_text("Ctrl+6");self.sidebar.pack_start(self.nav_compare,False,False,0)
        self.nav_journal=rail_button("Review journal","document-edit-symbolic",self.open_journal)
        self.nav_journal.set_tooltip_text("Ctrl+7");self.sidebar.pack_start(self.nav_journal,False,False,0)
        self.sidebar.pack_start(label("SOURCE TOOLS","naija-rail-caption"),False,False,4)
        self.nav_xlsx=rail_button("Document import","x-office-spreadsheet-symbolic",self.open_documents)
        self.sidebar.pack_start(self.nav_xlsx,False,False,0)
        self.nav_wallet=rail_button("Wallet transfers","go-jump-symbolic",self.open_wallet_review)
        self.sidebar.pack_start(self.nav_wallet,False,False,0)
        for button,key in [(self.nav_overview,"2"),(self.nav_xlsx,"4"),(self.nav_wallet,"5")]:
            button.set_tooltip_text("Ctrl+"+key)
        utilities=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5)
        utilities.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,4)
        find=rail_button("Find actions","system-search-symbolic",self.command_palette)
        find.set_tooltip_text("Ctrl+K");utilities.pack_start(find,False,False,0)
        utilities.pack_start(rail_button("Help & privacy","dialog-information-symbolic",self.show_privacy),False,False,0)
        utilities.pack_start(label("LOCAL ONLY  ·  DEV 0.1.0","naija-rail-foot",wrap=True),False,False,4)
        self.sidebar.pack_end(utilities,False,False,4)
        nav_toggle.connect("toggled",lambda b:self.sidebar.set_visible(b.get_active()))

        self.workspace=Gtk.Stack()
        self.workspace.set_hhomogeneous(False);self.workspace.set_vhomogeneous(False)
        self.workspace.set_transition_type(Gtk.StackTransitionType.NONE)
        root.pack_start(self.workspace,True,True,0)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);box.set_border_width(16)
        self.workspace.add_named(box,"statement")
        self.pages={}
        self.connect("key-press-event",self.workspace_keys)
        self.connect("delete-event",self.confirm_close)
        hero=Gtk.Box(spacing=12);box.pack_start(hero,False,False,0)
        hero_text=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
        hero_text.pack_start(label("STATEMENT INTELLIGENCE / WORKSPACE","naija-eyebrow"),False,False,0)
        self.hero_title=label("Import a statement","naija-title");hero_text.pack_start(self.hero_title,False,False,0)
        self.source_context=label("Select a local file, or try an example.","naija-subtitle",wrap=True)
        self.source_context.set_line_wrap(False);self.source_context.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.source_context.set_max_width_chars(70)
        hero_text.pack_start(self.source_context,False,False,0);hero.pack_start(hero_text,True,True,0)
        chip=label("●  OFFLINE","naija-chip");chip.set_valign(Gtk.Align.START);hero.pack_end(chip,False,False,0)

        # One workflow bar; each step invokes the same action as the navigation.
        self.workflow=styled(Gtk.Box(spacing=6),"naija-workflow")
        self.step_source=secondary_button("01  Import",self.nav_import)
        self.step_review=secondary_button("02  Review",self.nav_review)
        self.step_issues=secondary_button("03  Check issues",self.nav_flagged)
        self.step_insights=secondary_button("Insights",self.open_insights)
        self.step_export=styled(Gtk.MenuButton(label="04  Export"),"naija-primary")
        for step in (self.step_source,self.step_review,self.step_issues,self.step_insights,self.step_export):
            self.workflow.pack_start(step,True,True,0)
        box.pack_start(self.workflow,False,False,0)
        self.group_bar=styled(Gtk.Box(spacing=8),"naija-panel")
        self.group_bar.pack_start(label("Currency groups","naija-section-title"),False,False,0)
        self.group_select=Gtk.ComboBoxText();self.group_select.get_accessible().set_name("Choose currency group")
        self.group_bar.pack_start(self.group_select,False,False,0)
        self.group_context=label("","naija-muted",wrap=True);self.group_bar.pack_start(self.group_context,True,True,0)
        self.group_select.connect("changed",self.switch_currency_group)
        self.group_bar.set_no_show_all(True);box.pack_start(self.group_bar,False,False,0)
        self.import_panel=Gtk.Expander(label="Import settings  ·  source, format & currency")
        self.import_panel.set_expanded(False);box.pack_start(self.import_panel,False,False,0)
        inputs=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7),"naija-panel");self.import_panel.add(inputs)
        grid=Gtk.Grid(column_spacing=8,row_spacing=6);inputs.pack_start(grid,False,False,0)
        self.file=Gtk.FileChooserButton(title="Choose a local statement",action=Gtk.FileChooserAction.OPEN)
        ff=Gtk.FileFilter();ff.set_name("CSV / OFX / QFX statements")
        for pattern in ("*.csv","*.CSV","*.ofx","*.OFX","*.qfx","*.QFX"):ff.add_pattern(pattern)
        self.file.add_filter(ff);self.file.set_hexpand(True)
        self.profile=Gtk.ComboBoxText()
        for key,txt in [("split","Split debit/credit · NGN"),("signed","Signed amount · NGN"),("bankstract","Bankstract CSV · NGN"),("custom","Custom mapping · 14 currencies"),("ofx","OFX / QFX · posted bank movements")]:self.profile.append(key,txt)
        self.profile.set_active_id("split")
        self.date_format=Gtk.ComboBoxText()
        for key,txt in [("dmy","DD/MM/YYYY"),("mdy","MM/DD/YYYY"),("iso","ISO date / timestamp")]:self.date_format.append(key,txt)
        self.date_format.set_active_id("dmy")
        self.order=Gtk.ComboBoxText()
        for key,txt in [("none","No balance checks"),("oldest-first","Oldest first (continuous)"),("newest-first","Newest first (continuous)")]:self.order.append(key,txt)
        self.order.set_active_id("none");self.order.set_sensitive(False)
        self.delimiter=Gtk.ComboBoxText()
        for key,txt in [("comma","Comma (,)"),("semicolon","Semicolon (;)"),("tab","Tab")]:self.delimiter.append(key,txt)
        self.delimiter.set_active_id("comma");self.delimiter.set_sensitive(False)
        for n,(name,widget) in enumerate([("Source file",self.file),("Format",self.profile),("Date format",self.date_format),("Balance check",self.order),("Delimiter",self.delimiter)]):
            lab=label(name);lab.set_mnemonic_widget(widget);widget.get_accessible().set_name(name)
            grid.attach(lab,(n%2)*2,n//2,1,1);grid.attach(widget,(n%2)*2+1,n//2,1,1)
        self.mapping_label=label("Fixed format: no custom mapping needed.","naija-muted",wrap=True);inputs.pack_start(self.mapping_label,False,False,0)
        controls=Gtk.Box(spacing=6);inputs.pack_start(controls,False,False,0)
        sample_menu=styled(Gtk.MenuButton(label="Fictional examples"),"naija-secondary")
        pop=Gtk.Popover.new(sample_menu);sample_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4);sample_box.set_border_width(8)
        for name,method in [("NGN — balance review",self.load_demo),("NGN — custom map",self.load_custom_demo),("USD — repeated record",self.load_intl_demo),("EUR — regional format",self.load_eur_demo),("USD — XML OFX",self.load_ofx_demo),("EUR — legacy QFX",self.load_qfx_demo),("Mixed currencies — grouped view",self.load_group_demo),("NGN — missing rows / coverage",self.load_coverage_demo),("NGN — monthly insights",self.load_insights_demo)]:
            def choose(_,action=method):
                pop.popdown();self.choose_sample(action)
            sample_box.pack_start(secondary_button(name,choose),False,False,0)
        pop.add(sample_box);sample_box.show_all();sample_menu.set_popover(pop);controls.pack_start(sample_menu,False,False,0)
        self.map_button=secondary_button("Map columns…",self.map_columns);self.map_button.set_sensitive(False);controls.pack_start(self.map_button,False,False,0)
        self.template_load=secondary_button("Load template…",self.load_template);self.template_load.set_sensitive(False);controls.pack_start(self.template_load,False,False,0)
        self.template_save=secondary_button("Save template…",self.save_template);self.template_save.set_sensitive(False);controls.pack_start(self.template_save,False,False,0)
        preview=primary_button("Preview",lambda _:self.preview());controls.pack_start(preview,False,False,0)
        self.group_button=secondary_button("Group currencies",self.preview_currency_groups)
        self.group_button.set_no_show_all(True);controls.pack_start(self.group_button,False,False,0)
        controls.pack_start(secondary_button("Clear",lambda _:self.clear()),False,False,0)

        cards=Gtk.Box(spacing=8,homogeneous=True);box.pack_start(cards,False,False,0)
        self.metric_labels={};self.metric_notes={}
        for key,caption,note in [("credits","MONEY IN","All source rows"),("debits","MONEY OUT","All source rows"),("net_movement","NET MOVEMENT","Not an account balance"),("flagged_rows","REVIEW QUEUE","Check source evidence")]:
            card=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-card")
            if key=="flagged_rows":styled(card,"naija-review-card")
            if key=="net_movement":styled(card,"naija-net-card")
            card.pack_start(label(caption,"naija-card-label"),False,False,0)
            val=label("—","naija-card-value");val.set_selectable(True);card.pack_start(val,False,False,0)
            note_label=label(note,"naija-card-note",wrap=True);card.pack_start(note_label,False,False,0);self.metric_notes[key]=note_label
            cards.pack_start(card,True,True,0);self.metric_labels[key]=val

        table_head=Gtk.Box(spacing=8);box.pack_start(table_head,False,False,0)
        table_head.pack_start(label("Transactions","naija-section-title"),False,False,0)
        self.details=label("Preview a file to view its rows.","naija-muted",wrap=True);self.details.set_selectable(True);table_head.pack_start(self.details,True,True,0)
        self.coverage_badge=label("Coverage not checked","naija-muted");table_head.pack_start(self.coverage_badge,False,False,0)
        self.coverage_button=secondary_button("Check coverage",self.open_coverage);self.coverage_button.set_tooltip_text("Compare independent source counts, gross totals and PDF pages");table_head.pack_end(self.coverage_button,False,False,0)

        extra=Gtk.Popover.new(self.step_export);opts=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=5);opts.set_border_width(8)
        opts.pack_start(label("NORMALIZED STATEMENT","naija-export-heading"),False,False,0)
        self.save=primary_button("Export all rows",lambda b:(extra.popdown(),self.save_dialog(b)));self.save.set_sensitive(False)
        opts.pack_start(self.save,False,False,0)
        opts.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,2)
        opts.pack_start(label("REVIEW REPORTS","naija-export-heading"),False,False,0)
        self.save_summary=secondary_button("Totals only (CSV / JSON)",lambda b:(extra.popdown(),self.summary_dialog(b)));self.save_summary.set_sensitive(False);opts.pack_start(self.save_summary,False,False,0)
        self.save_issues=secondary_button("Issue list (CSV)",lambda b:(extra.popdown(),self.issues_dialog(b)));self.save_issues.set_sensitive(False);opts.pack_start(self.save_issues,False,False,0)
        opts.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL),False,False,2)
        opts.pack_start(label("DOWNSTREAM IMPORT","naija-export-heading"),False,False,0)
        self.save_accounting=secondary_button("Accounting import bundle (ZIP)",lambda b:(extra.popdown(),self.accounting_export_dialog(b)))
        self.save_accounting.set_sensitive(False);opts.pack_start(self.save_accounting,False,False,0)
        extra.add(opts);opts.show_all();self.step_export.set_popover(extra)
        review_bar=Gtk.Box(spacing=8);box.pack_start(review_bar,False,False,0)
        self.search=Gtk.SearchEntry();self.search.set_placeholder_text("Search description, reference, date or row");self.search.set_hexpand(True)
        self.search.get_accessible().set_name("Search reviewed transactions");review_bar.pack_start(self.search,True,True,0)
        self.review_filter=Gtk.ComboBoxText()
        for key,txt in [("all","All transactions"),("flagged","Needs review"),("duplicates","Possible duplicates"),("mismatch","Balance mismatches"),("debits","Money out"),("credits","Money in")]:self.review_filter.append(key,txt)
        self.review_filter.set_active_id("all");self.review_filter.get_accessible().set_name("Filter reviewed transactions");review_bar.pack_start(self.review_filter,False,False,0)
        self.detailed_columns=Gtk.CheckButton(label="Details");self.detailed_columns.set_tooltip_text("Show time, duplicate, balance difference and original worksheet columns if present")
        review_bar.pack_start(self.detailed_columns,False,False,0)

        self.status=label("Choose a local file or load a fictional example.","naija-muted","naija-notice",wrap=True)
        self.status.set_selectable(True);box.pack_start(self.status,False,False,0)
        self.store=Gtk.ListStore(*([str]*13));self.view=styled(Gtk.TreeView(model=self.store),"naija-table");self.columns=[]
        for idx,txt in enumerate(["Line","Date","Time","Description","Reference","Debit","Credit","Reported balance","Duplicate?","Balance status","Difference","Original sheet row","Review"]):
            renderer=Gtk.CellRendererText();renderer.set_property("ellipsize",3);renderer.set_property("ypad",5)
            if idx in {5,6,7,10}:renderer.set_property("xalign",1.0)
            column=Gtk.TreeViewColumn(txt,renderer,text=idx);column.set_resizable(True)
            column.set_min_width({0:48,1:87,2:75,3:175,4:100,5:82,6:82,7:105,8:68,9:100,10:90,11:85,12:135}[idx])
            if idx==3:column.set_expand(True)
            if idx==12:column.set_cell_data_func(renderer,self.review_cell)
            self.view.append_column(column);self.columns.append(column)
        for idx in [2,8,9,10,11]:self.columns[idx].set_visible(False)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC);scroll.set_min_content_height(125);scroll.add(self.view)
        self.table_stack=Gtk.Stack()
        self.table_stack.set_hhomogeneous(False);self.table_stack.set_vhomogeneous(False)
        self.table_stack.add_named(scroll,"table")
        empty=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8),"naija-empty")
        empty.set_valign(Gtk.Align.FILL)
        center=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10);center.set_valign(Gtk.Align.CENTER);center.set_halign(Gtk.Align.CENTER)
        if ICON.is_file():center.pack_start(Gtk.Image.new_from_file(str(ICON)),False,False,0)
        self.empty_kicker=label("PRIVATE BY DESIGN  /  LOCAL WORKSPACE","naija-welcome-kicker");self.empty_kicker.set_xalign(.5);center.pack_start(self.empty_kicker,False,False,0)
        self.empty_title=label("Start with a statement","naija-empty-title");self.empty_title.set_xalign(.5)
        self.empty_text=label("Open a local CSV, OFX or QFX file, or try a fictional example.","naija-muted",wrap=True);self.empty_text.set_xalign(.5);self.empty_text.set_max_width_chars(58)
        center.pack_start(self.empty_title,False,False,0);center.pack_start(self.empty_text,False,False,0)
        welcome_controls=Gtk.Box(spacing=8);welcome_controls.set_halign(Gtk.Align.CENTER)
        self.empty_action=primary_button("Choose statement",self.empty_clicked);welcome_controls.pack_start(self.empty_action,False,False,0)
        self.empty_demo=secondary_button("Try fictional example",lambda _:self.choose_sample(self.load_insights_demo))
        self.empty_demo.get_accessible().set_name("Try fictional statement example");welcome_controls.pack_start(self.empty_demo,False,False,0)
        center.pack_start(welcome_controls,False,False,0)
        self.welcome_steps=Gtk.Box(spacing=7,homogeneous=True)
        for heading,caption in [("01  IMPORT","Choose known format"),("02  REVIEW","Inspect source rows"),("03  EXPORT","Keep original evidence")]:
            tile=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-welcome-step")
            tile.pack_start(label(heading,"naija-welcome-step-label"),False,False,0)
            tile.pack_start(label(caption,"naija-muted",wrap=True),False,False,0)
            self.welcome_steps.pack_start(tile,True,True,0)
        center.pack_start(self.welcome_steps,False,False,6)
        self.empty_documents=secondary_button("Open document import (XLSX / PDF)",self.open_documents)
        center.pack_start(self.empty_documents,False,False,0)
        empty.pack_start(center,True,True,0);self.table_stack.add_named(empty,"empty")
        scroll.show_all();empty.show_all()
        self.table_stack.set_visible_child_name("empty");box.pack_start(self.table_stack,True,True,0)
        inspector=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-inspector");box.pack_start(inspector,False,False,0)
        evidence_head=Gtk.Box(spacing=8)
        evidence_head.pack_start(label("SOURCE EVIDENCE","naija-eyebrow"),True,True,0)
        self.annotate_selected=secondary_button("Annotate selected row",self.open_selected_journal)
        self.annotate_selected.set_sensitive(False)
        evidence_head.pack_end(self.annotate_selected,False,False,0)
        inspector.pack_start(evidence_head,False,False,0)
        self.row_detail=label("Select a transaction to see its source row and review reason.",wrap=True)
        self.row_detail.set_selectable(True);inspector.pack_start(self.row_detail,False,False,0)
        self.view.get_selection().connect("changed",self.select_row)
        self.footer=label("Review hints are not proof of fraud · Exports cover all source rows unless explicitly issue-only.","naija-muted",wrap=True)
        box.pack_start(self.footer,False,False,0)
        self.file.connect("file-set",self.file_changed);self.profile.connect("changed",self.profile_changed)
        self.date_format.connect("changed",self.date_changed);self.order.connect("changed",self.invalidate);self.delimiter.connect("changed",self.delimiter_changed)
        self.search.connect("search-changed",self.render_rows);self.review_filter.connect("changed",self.render_rows)
        self.detailed_columns.connect("toggled",self.render_rows)
        self.review_widgets=(cards,table_head,review_bar,inspector)
        for widget in self.review_widgets:
            widget.show_all();widget.set_no_show_all(True)
        self.table_stack.set_no_show_all(True)
        self.import_panel.connect("notify::expanded",self.update_review_layout)
        self.update_review_layout()
        self.workspace.set_visible_child_name("statement")

    def confirm_close(self,*_):
        category=self.pages.get("categories")
        if category is not None and category.session is not None and category.session.dirty:
            dlg=Gtk.MessageDialog(transient_for=self,modal=True,message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.OK_CANCEL,text="Close with unsaved category annotations?")
            dlg.format_secondary_text("Cancel to save the category session first. The original statement and saved reports are unchanged.")
            result=dlg.run();dlg.destroy()
            if result!=Gtk.ResponseType.OK:return True
        panel=self.pages.get("journal")
        if panel is None or panel.journal is None or not panel.journal.decisions or panel.saved:return False
        dlg=Gtk.MessageDialog(transient_for=self,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,text="Close with unsaved review annotations?")
        dlg.format_secondary_text("Cancel to save your journal first. Closing discards unsaved annotations; original files and any already saved reports remain unchanged.")
        result=dlg.run();dlg.destroy()
        return result!=Gtk.ResponseType.OK

    def set_module(self,name):
        self.active_page=name
        self.back_button.set_visible(name!="statement")
        self.workspace.set_visible_child_name(name)
        self.header.set_subtitle({"statement":"Statement workspace","xlsx":"Document import","wallet":"Wallet transfers","compare":"Compare exports","journal":"Review journal","insights":"Financial insights","categories":"User categories"}[name])
        self.sync_navigation()

    def sync_navigation(self):
        current=self.active_page
        ready=self.rows is not None
        editing=not ready or self.import_panel.get_expanded()
        flagged=self.review_filter.get_active_id()=="flagged"
        buttons=[(self.nav_overview,current in {"statement","insights","categories"}),
                 (self.nav_xlsx,current=="xlsx"),(self.nav_wallet,current=="wallet"),(self.nav_compare,current=="compare"),(self.nav_journal,current=="journal")]
        for button,on in buttons:
            ctx=button.get_style_context()
            if on:ctx.add_class("naija-rail-active")
            else:ctx.remove_class("naija-rail-active")
        for button,on in [(self.step_source,editing),(self.step_review,not editing and not flagged),(self.step_issues,not editing and flagged)]:
            ctx=button.get_style_context()
            if on:ctx.add_class("naija-step-active")
            else:ctx.remove_class("naija-step-active")
        self.hero_title.set_text("Import a statement" if editing else "Review issues" if flagged else "Statement overview")
        self.step_export.set_label((f"04  Export {self.group_currency} · {len(self.rows)} rows" if self.group_currency else f"04  Export · {len(self.rows)} rows") if ready else "04  Export")
        for button in (self.step_review,self.step_issues,self.step_insights):button.set_sensitive(ready)
        self.step_export.set_sensitive(ready and not editing)
        self.save_accounting.set_sensitive(ready and not editing)

    def workspace_keys(self,_,event):
        if not event.state & Gdk.ModifierType.CONTROL_MASK:return False
        key=Gdk.keyval_name(event.keyval).lower()
        actions={"1":self.nav_import,"2":self.nav_review,"3":self.nav_flagged,
                 "4":self.open_documents,"5":self.open_wallet_review,"6":self.open_compare,"7":self.open_journal,
                 "k":self.command_palette,"e":self.export_current,"b":lambda:self.nav_toggle.set_active(not self.nav_toggle.get_active())}
        if key not in actions:return False
        actions[key]();return True

    def can_export_current(self):
        if self.active_page=="statement":return self.rows is not None and not self.import_panel.get_expanded()
        page=self.pages.get(self.active_page)
        if self.active_page=="xlsx" and self.document_stack.get_visible_child_name() in {"pdf","ocr"}:page=self.pages[self.document_stack.get_visible_child_name()]
        if page is not None and hasattr(page,"can_export"):return page.can_export()
        return page is not None and page.save.get_sensitive()

    def export_current(self,*_):
        if not self.can_export_current():return
        if self.active_page=="statement":self.save_dialog()
        elif self.active_page=="xlsx" and self.document_stack.get_visible_child_name() in {"pdf","ocr"}:self.pages[self.document_stack.get_visible_child_name()].save_dialog()
        else:self.pages[self.active_page].save_dialog()

    def command_palette(self,*_):
        dlg=Gtk.Dialog(title="Find an action",transient_for=self,modal=True)
        dlg.set_default_size(460,340)
        dlg.add_button("Cancel",Gtk.ResponseType.CANCEL)
        area=dlg.get_content_area();area.set_border_width(12);area.set_spacing(6)
        area.pack_start(label("WORKSPACE ACTIONS","naija-eyebrow"),False,False,0)
        query=Gtk.SearchEntry();query.set_placeholder_text("Search actions");area.pack_start(query,False,False,0)
        entries=[]
        actions=[("Import statement   Ctrl+1",self.nav_import),("Statement review   Ctrl+2",self.nav_review),
                 ("Check issues   Ctrl+3",self.nav_flagged),("Document import   Ctrl+4",self.open_documents),("Extract PDF table",self.open_pdf_import),("Check statement coverage",self.open_coverage),("Financial insights",self.open_insights),("User categories",self.open_categories),
                 ("Wallet transfers   Ctrl+5",self.open_wallet_review),("Compare & reconcile   Ctrl+6",self.open_compare),("Review journal   Ctrl+7",self.open_journal),("Export active view   Ctrl+E",self.export_current),
                 ("Try fictional statement",lambda:self.choose_sample(self.load_eur_demo)),("Help & privacy",self.show_privacy)]
        selected=[]
        for caption,action in actions:
            def pick(_,cb=action):selected.append(cb);dlg.response(Gtk.ResponseType.OK)
            b=secondary_button(caption,pick);area.pack_start(b,False,False,0)
            if action==self.export_current:b.set_sensitive(self.can_export_current())
            entries.append((caption,b))
        def filter_actions(*_):
            for name,b in entries:b.set_visible(query.get_text().casefold() in name.casefold())
        def activate(*_):
            for _,b in entries:
                if b.get_visible() and b.get_sensitive():b.clicked();break
        query.connect("search-changed",filter_actions);query.connect("activate",activate)
        dlg.show_all();query.grab_focus();dlg.run();dlg.destroy()
        if selected:selected[0]()

    def update_review_layout(self,*_):
        reviewed=self.rows is not None
        editing=self.import_panel.get_expanded()
        show_review=reviewed and not editing
        for widget in self.review_widgets:widget.set_visible(show_review)
        self.group_bar.set_visible(show_review and self.currency_groups is not None)
        self.table_stack.set_visible(not (reviewed and editing))
        self.sync_navigation()
        if reviewed and editing:
            self.status.set_text("Import settings open. Collapse this panel to return to the reviewed snapshot, or preview new settings.")
        elif show_review:
            self.render_rows()

    def nav_review(self,*_):
        self.set_module("statement")
        if self.rows is not None:self.import_panel.set_expanded(False)
        self.review_filter.set_active_id("all")
        self.search.set_text("")
        self.render_rows()
        if self.rows is None:self.import_panel.set_expanded(True)

    def nav_flagged(self,*_):
        self.set_module("statement")
        if self.rows is not None:self.import_panel.set_expanded(False)
        self.search.set_text("");self.review_filter.set_active_id("flagged");self.render_rows()
        if self.rows is None:
            self.import_panel.set_expanded(True)
            self.status.set_text("Preview a statement before opening its review queue.")
            self.file.grab_focus()

    def nav_import(self,*_):
        self.set_module("statement")
        self.import_panel.set_expanded(True);self.file.grab_focus()

    def choose_sample(self,action):
        if self.rows is not None and self.source and self.source.parent!=ROOT/"examples":
            dlg=Gtk.MessageDialog(transient_for=self,modal=True,message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL,text="Switch to a fictional sample?")
            dlg.format_secondary_text("The current reviewed snapshot will be cleared. Export it first if needed. The original statement remains unchanged.")
            result=dlg.run();dlg.destroy()
            if result!=Gtk.ResponseType.OK:return
        self.set_module("statement")
        action()

    def show_privacy(self,*_):
        dlg=Gtk.MessageDialog(transient_for=self,modal=True,message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.CLOSE,text="Your records stay on this computer")
        dlg.format_secondary_text("1. Choose a local CSV, OFX/QFX or extract an XLSX table.\n2. Explicitly map the format and currency, then preview.\n3. Inspect review flags and their source rows.\n4. Export all rows, totals, or a separate issue list to a new file.\n\nCtrl+1–7 changes workspace view. Ctrl+K opens actions; Ctrl+B toggles navigation; Ctrl+E exports the active view.\n\nTotals are not a verified balance; no automatic deletion, currency conversion, bank login or upload.")
        dlg.run();dlg.destroy()

    def review_cell(self,column,renderer,model,itr,_=None):
        status=model[itr][12]
        renderer.set_property("text",status)
        if status in {"Dup + mismatch","Possible duplicate","Balance mismatch","Missing balance evidence"}:
            renderer.set_property("foreground","#945813");renderer.set_property("weight",700)
        elif status=="Balance match":
            renderer.set_property("foreground","#276348");renderer.set_property("weight",500)
        else:
            renderer.set_property("foreground","#58665e");renderer.set_property("weight",400)

    def current_review_snapshot(self):
        from review_journal import ReviewSnapshot
        if self.rows is None or self.source is None or self.import_panel.get_expanded():return None
        if getattr(self,"_journal_snapshot",None) is None:
            recipe={"profile":self.profile.get_active_id(),"date_format":self.date_format.get_active_id(),
                    "balance_order":self.order.get_active_id(),"delimiter":self.delimiter.get_active_id(),
                    "mapping":self.mapping if self.profile.get_active_id()=="custom" else None}
            if getattr(self,"ofx_meta",None) is not None:recipe["ofx_metadata"]=self.ofx_meta
            if self.group_currency is not None:recipe["group_scope"]=self.group_metadata()
            self._journal_snapshot=ReviewSnapshot.capture(self.source,self.rows,self.checks,recipe)
        return self._journal_snapshot

    def set_coverage_report(self,report):
        if report is not None:
            snap=self.current_review_snapshot()
            if snap is None or snap.fingerprint!=report["snapshot_fingerprint"]:return
        self.coverage_report=report
        status={"differences_found":"Coverage differences","limited_checks_agree":"Limited checks agree","supplied_coverage_controls_agree":"Coverage controls agree"}
        self.coverage_badge.set_text(status[report["status"]] if report else "Coverage not checked")

    def coverage_dialog(self):
        from coverage_gui import CoverageDialog
        snapshot=self.current_review_snapshot()
        if snapshot is None:return None
        return CoverageDialog(self,snapshot,self.coverage_report,self.set_coverage_report)

    def open_coverage(self,*_):
        if self.rows is None:
            self.status.set_text("Preview a statement before checking coverage.");return
        self.set_module("statement");self.import_panel.set_expanded(False)
        dlg=self.coverage_dialog()
        if dlg is not None:dlg.run();dlg.destroy()

    def open_insights(self,*_):
        if self.rows is None:
            self.nav_import();self.status.set_text("Preview a statement before opening insights.");return
        self.import_panel.set_expanded(False)
        from insights_gui import InsightsPanel
        if "insights" not in self.pages:
            page=InsightsPanel(self.current_review_snapshot,lambda:self.set_module("statement"),self.open_categories)
            self.pages["insights"]=page;self.workspace.add_named(page,"insights");page.show_all()
        self.pages["insights"].refresh();self.set_module("insights")

    def open_categories(self,*_):
        if self.rows is None:
            self.nav_import();self.status.set_text("Preview a statement before categorizing.");return
        self.import_panel.set_expanded(False)
        from categories_gui import CategoryPanel
        if "categories" not in self.pages:
            page=CategoryPanel(self.current_review_snapshot,self.open_insights)
            self.pages["categories"]=page;self.workspace.add_named(page,"categories");page.show_all()
        if self.pages["categories"].refresh():self.set_module("categories")

    def open_journal(self,*_):
        from journal_gui import JournalPanel
        if "journal" not in self.pages:
            page=JournalPanel(self.current_review_snapshot,self.nav_import)
            self.pages["journal"]=page;self.workspace.add_named(page,"journal");page.show_all()
        self.pages["journal"].refresh_current()
        self.set_module("journal")

    def current_snapshot(self):
        from statement_compare import Snapshot
        if self.rows is None or self.source is None or self.import_panel.get_expanded():return None
        return Snapshot.from_rows(self.source,self.rows,account_scope=getattr(self,"_ofx_scope",None))

    def open_compare(self,*_):
        from compare_gui import ComparePanel
        if "compare" not in self.pages:
            page=ComparePanel(self.current_snapshot,self.nav_import)
            self.pages["compare"]=page;self.workspace.add_named(page,"compare");page.show_all()
        self.pages["compare"].refresh_current()
        self.set_module("compare")

    def open_documents(self,*_):
        from xlsx_import_gui import XlsxPanel
        from pdf_gui import PdfPanel
        from ocr_gui import ScanPanel
        if "xlsx" not in self.pages:
            outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0)
            self.document_stack=Gtk.Stack();self.document_stack.set_hhomogeneous(False);self.document_stack.set_vhomogeneous(False)
            tabs=styled(Gtk.StackSwitcher(),"naija-subtabs");tabs.set_stack(self.document_stack);tabs.set_halign(Gtk.Align.START);tabs.set_margin_start(12);tabs.set_margin_top(10)
            outer.pack_start(tabs,False,False,0);outer.pack_start(self.document_stack,True,True,0)
            self.pages["xlsx"]=XlsxPanel(on_continue=self.review_extracted)
            self.pages["pdf"]=PdfPanel(on_continue=lambda path:self.review_extracted(path,"pdf"))
            self.document_stack.add_titled(self.pages["xlsx"],"spreadsheet","Spreadsheet")
            self.document_stack.add_titled(self.pages["pdf"],"pdf","PDF table")
            self.pages["ocr"]=ScanPanel(on_continue=lambda path:self.review_extracted(path,"ocr"))
            self.document_stack.add_titled(self.pages["ocr"],"ocr","Scan OCR")
            self.workspace.add_named(outer,"xlsx");outer.show_all();self.document_stack.set_visible_child_name("spreadsheet")
        self.set_module("xlsx")

    def open_xlsx_import(self,*_):
        self.open_documents();self.document_stack.set_visible_child_name("spreadsheet")

    def open_pdf_import(self,*_):
        self.open_documents();self.document_stack.set_visible_child_name("pdf")

    def open_ocr_import(self,*_):
        self.open_documents();self.document_stack.set_visible_child_name("ocr")

    def review_extracted(self,path,origin_kind="xlsx"):
        if not path.is_file():
            target=self.pages[origin_kind].status if origin_kind in {"pdf","ocr"} else self.pages["xlsx"].details
            target.set_text("The exported CSV is no longer available. Export it again.")
            return False
        if self.rows is not None:
            dlg=Gtk.MessageDialog(transient_for=self,modal=True,message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL,text="Open this extracted CSV?")
            dlg.format_secondary_text("Opening it replaces the current statement preview, not the original file. Export your current preview first if needed.")
            response=dlg.run();dlg.destroy()
            if response!=Gtk.ResponseType.OK:return False
        self.nav_import()
        self.profile.set_active_id("custom")
        self.date_format.set_active_id("iso")
        self.delimiter.set_active_id("comma")
        self.order.set_active_id("none")
        self.file.set_filename(str(path))
        self.file_changed()
        self.status.set_text("Extracted CSV ready. Map columns and confirm currency. Include both PDF page and line provenance." if origin_kind in {"pdf","ocr"} else "Extracted CSV ready. Map the columns and explicitly confirm the currency. Include the worksheet-row trace.")
        self.map_button.grab_focus()
        return True

    def open_wallet_review(self, *_):
        from wallet_review_gui import WalletReviewPanel
        if "wallet" not in self.pages:
            page=WalletReviewPanel()
            self.pages["wallet"]=page;self.workspace.add_named(page,"wallet");page.show_all()
        self.set_module("wallet")

    def invalidate(self, *_):
        self.rows, self.checks, self.source = None, None, None
        self._journal_snapshot=None
        self.set_coverage_report(None)
        self.ofx_meta=None
        self._ofx_scope=None
        self.currency_groups=None;self.group_currency=None
        self.group_bar.hide()
        self.store.clear()
        self.save.set_label("Export all rows");self.save.set_sensitive(False)
        self.save_summary.set_sensitive(False)
        self.save_issues.set_sensitive(False)
        for value in self.metric_labels.values():value.set_text("—")
        self.search.set_text("");self.review_filter.set_active_id("all")
        self.source_context.set_text("Select the file and confirm its import rules.")
        self.set_empty(False)
        self.update_review_layout()
        self.status.get_style_context().remove_class("naija-notice-warning")
        self.status.set_text("Settings changed. Preview the selected source before saving.")
        self.details.set_text("")

    def profile_changed(self, *_):
        profile = self.profile.get_active_id()
        self.order.set_sensitive(profile in {"bankstract", "custom"})
        self.date_format.set_sensitive(profile!="ofx")
        self.delimiter.set_sensitive(profile=="custom")
        if profile!="custom":self.delimiter.set_active_id("comma")
        if profile in {"bankstract","ofx"}:
            self.date_format.set_active_id("iso")
            if profile=="ofx":self.order.set_active_id("none")
        elif profile != "custom":
            self.order.set_active_id("none")
        self.mapping, self.mapping_source = None, None
        self.invalidate()
        self.refresh_mapping_label()

    def file_changed(self, *_):
        filename=self.file.get_filename()
        if filename and Path(filename).suffix.lower() in {".ofx",".qfx"}:self.profile.set_active_id("ofx")
        elif filename and self.profile.get_active_id()=="ofx":self.profile.set_active_id("split")
        self.mapping, self.mapping_source = None, None
        self.invalidate()
        self.refresh_mapping_label()
        if filename:self.import_panel.set_expanded(True)

    def refresh_mapping_label(self):
        custom = self.profile.get_active_id() == "custom"
        self.map_button.set_sensitive(custom)
        self.template_load.set_sensitive(custom)
        self.template_save.set_sensitive(custom and self.mapping is not None)
        self.group_button.set_visible(custom and self.mapping is not None and "currency" in self.mapping)
        self.mapping_label.set_text(
            f"Mapping confirmed · {self.mapping.get('statement_currency','NGN')} · {self.mapping.get('decimal_style','period')} decimal · {len(self.mapping['ignore'])} columns explicitly ignored."
            if custom and self.mapping is not None else
            ("Choose a CSV, then Map columns." if custom else
              "OFX/QFX: one booked bank account; explicit file currency. No FX, corrections or per-transaction balance check." if self.profile.get_active_id()=="ofx" else "Fixed format: no custom mapping needed."))

    def clear(self):
        self.file.unselect_all()
        self.file_changed()
        self.import_panel.set_expanded(True)

    def delimiter_changed(self,*_):
        self.mapping,self.mapping_source=None,None
        self.invalidate()
        self.refresh_mapping_label()

    def date_changed(self,*_):
        if self.mapping is not None:
            self.mapping={**self.mapping,"date_format":self.date_format.get_active_id()}
        self.invalidate()
        self.refresh_mapping_label()

    def load_insights_demo(self):
        self.profile.set_active_id("custom")
        self.file.set_filename(str(ROOT/"examples"/"synthetic-insights.csv"));self.file_changed()
        self.order.set_active_id("none");self.apply_template(ROOT/"examples"/"synthetic-insights-mapping.json")
        return self.preview()

    def load_coverage_demo(self):
        self.profile.set_active_id("custom")
        self.file.set_filename(str(ROOT/"examples"/"synthetic-coverage-missing.csv"));self.file_changed()
        self.order.set_active_id("none")
        self.apply_template(ROOT/"examples"/"synthetic-pdf-mapping.json")
        return self.preview()

    def load_group_demo(self):
        self.profile.set_active_id("custom")
        self.file.set_filename(str(ROOT/"examples"/"synthetic-mixed.csv"))
        self.file_changed()
        self.apply_template(ROOT/"examples"/"synthetic-mixed-mapping.json")
        return self.preview_currency_groups()

    def load_ofx_demo(self):
        return self.load_ofx_sample("synthetic-bank.ofx")

    def load_qfx_demo(self):
        return self.load_ofx_sample("synthetic-bank.qfx")

    def load_ofx_sample(self,name):
        self.profile.set_active_id("ofx")
        self.file.set_filename(str(ROOT/"examples"/name))
        self.file_changed()
        return self.preview()

    def load_eur_demo(self):
        self.profile.set_active_id("custom")
        self.date_format.set_active_id("dmy")
        self.delimiter.set_active_id("semicolon")
        self.order.set_active_id("oldest-first")
        file=ROOT/"examples"/"synthetic-eur.csv"
        self.file.set_filename(str(file))
        self.mapping=validate_mapping(load_mapping(ROOT/"examples"/"synthetic-eur-mapping.json"),read_headers(file,"semicolon"))
        self.mapping_source=str(file)
        self.refresh_mapping_label()
        return self.preview()

    def save_template(self,*_):
        if self.mapping is None or self.mapping_source!=self.file.get_filename():
            self.status.set_text("Confirm a mapping for the selected file first.");return
        dialog=Gtk.FileChooserDialog(title="Save reusable mapping (column names only)",parent=self,action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new mapping",Gtk.ResponseType.ACCEPT)
        dialog.set_current_name("statement.mapping.json")
        result=dialog.run();path=dialog.get_filename();dialog.destroy()
        if result==Gtk.ResponseType.ACCEPT and path:
            try:
                mapping={**self.mapping,"date_format":self.date_format.get_active_id(),"delimiter":self.delimiter.get_active_id()}
                save_mapping(mapping,read_headers(Path(self.mapping_source),mapping["delimiter"]),Path(path))
            except (OSError,ValueError,csv.Error,UnicodeError) as exc:self.status.set_text(f"Mapping not saved: {exc}")
            else:self.status.set_text("Saved a template containing only column choices and conventions; no transaction values.")

    def apply_template(self,path):
        source=self.file.get_filename()
        if self.profile.get_active_id()!="custom" or not source:
            raise ValueError("Select Custom mapping and a source CSV first.")
        mapping=load_mapping(path)
        if not isinstance(mapping,dict):raise ValueError("mapping must be an object")
        delimiter=mapping.get("delimiter","comma")
        checked=validate_mapping(mapping,read_headers(Path(source),delimiter))
        self.delimiter.set_active_id(delimiter)
        self.date_format.set_active_id(checked.get("date_format",self.date_format.get_active_id()))
        self.mapping,self.mapping_source=checked,source
        self.invalidate();self.refresh_mapping_label()
        return True

    def load_template(self,*_):
        if not self.file.get_filename():
            self.status.set_text("Choose the local CSV before loading its mapping.");return
        dialog=Gtk.FileChooserDialog(title="Load a compatible local mapping",parent=self,action=Gtk.FileChooserAction.OPEN)
        dialog.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Load mapping",Gtk.ResponseType.OK)
        result=dialog.run();path=dialog.get_filename();dialog.destroy()
        if result==Gtk.ResponseType.OK and path:
            try:self.apply_template(Path(path))
            except (OSError,ValueError,csv.Error,UnicodeError) as exc:self.status.set_text(f"Mapping not loaded: {exc}")
            else:self.status.set_text("Template loaded and validated against selected headers. Review the import rules, then preview.")

    def load_intl_demo(self):
        self.profile.set_active_id("custom")
        self.date_format.set_active_id("mdy")
        self.delimiter.set_active_id("comma")
        self.order.set_active_id("oldest-first")
        file=ROOT/"examples"/"synthetic-usd.csv"
        self.file.set_filename(str(file))
        self.mapping=validate_mapping(load_mapping(ROOT/"examples"/"synthetic-usd-mapping.json"),read_headers(file))
        self.mapping_source=str(file)
        self.refresh_mapping_label()
        return self.preview()

    def open_selected_journal(self,*_):
        snapshot=self.current_review_snapshot()
        model,itr=self.view.get_selection().get_selected()
        if snapshot is None or itr is None:return
        line=int(model[itr][0])
        self.open_journal()
        page=self.pages["journal"]
        if page.journal is None or page.journal.snapshot.fingerprint!=snapshot.fingerprint:
            if not page.bind_current():
                self.set_module("statement")
                self.details.set_text("Journal unchanged; selected source row was not rebound.")
                return
        if not page.focus_source_row(line):
            self.set_module("statement");self.details.set_text("Selected source row could not be located in this journal.")

    def select_row(self,selection):
        model,itr=selection.get_selected()
        self.annotate_selected.set_sensitive(itr is not None and self.rows is not None)
        if itr is None:
            self.row_detail.set_text("Select a transaction to see its source row and review reason.");return
        line,origin,status,duplicate=model[itr][0],model[itr][11],model[itr][9],model[itr][8]
        row=next((r for r in (self.rows or []) if str(r.source_row)==line),None)
        where=(source_location(row) if row else f"Source row {line}")+(f" · {origin_location(row)}" if row and origin_location(row) else "")
        reason="Possible repeated record; compare against source. " if duplicate=="yes" else ""
        reason+=({"mismatch":"Reported balance differs from the expected adjacent balance.","missing_balance":"Reported balance is missing.","missing_previous":"Previous reported balance is missing.","no_previous":"First chronological row; no preceding balance to check.","match":"Adjacent balance movement matches."}.get(status,"No balance check requested."))
        detail=(f" · {row.reference} · {row.description[:140]}" if row else "")
        self.row_detail.set_text(where+detail+"\n"+reason)

    def set_empty(self,filtered):
        self.table_stack.set_visible_child_name("empty")
        self.empty_title.set_text("No matching transactions" if filtered else "Start with a statement")
        self.empty_text.set_text("Your full snapshot is unchanged. Clear the filters to see all records." if filtered else "Open a local CSV, OFX or QFX file, or try a fictional example.")
        self.empty_action.set_label("Clear filters" if filtered else "Choose statement")
        for item in (self.empty_demo,self.empty_documents,self.empty_kicker,self.welcome_steps):
            item.set_visible(not filtered)


    def empty_clicked(self,*_):
        if self.rows is not None:
            self.nav_review()
        else:
            self.nav_import()
            dialog=Gtk.FileChooserDialog(title="Choose a local statement",parent=self,action=Gtk.FileChooserAction.OPEN)
            dialog.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Open statement",Gtk.ResponseType.ACCEPT)
            csv_filter=Gtk.FileFilter();csv_filter.set_name("CSV / OFX / QFX statements")
            for pattern in ("*.csv","*.CSV","*.ofx","*.OFX","*.qfx","*.QFX"):csv_filter.add_pattern(pattern)
            dialog.add_filter(csv_filter)
            response=dialog.run();filename=dialog.get_filename();dialog.destroy()
            if response==Gtk.ResponseType.ACCEPT and filename:
                self.file.set_filename(filename)
                self.file_changed()
                self.status.set_text("Source selected. Confirm its format and currency before Preview.")

    def display_money(self,text):
        sign="-" if text.startswith("-") else ""
        whole,sep,frac=text.lstrip("-").partition(".")
        return sign+format(int(whole),",")+(sep+frac if sep else "")

    def render_rows(self,*_):
        self.store.clear()
        self.sync_navigation()
        if self.rows is None:return
        rows=filter_rows(self.rows,self.checks,self.search.get_text(),self.review_filter.get_active_id())
        if rows:self.table_stack.set_visible_child_name("table")
        else:self.set_empty(True)
        currency=self.rows[0].currency
        self.columns[0].set_title("OFX #" if source_row_kind(self.rows[0])=="ofx_transaction_ordinal" else "Line")
        detailed=self.detailed_columns.get_active()
        self.columns[2].set_visible(detailed and any(r.has_time for r in self.rows))
        self.columns[7].set_visible(any(r.reported_balance is not None for r in self.rows))
        self.columns[8].set_visible(detailed)
        self.columns[9].set_visible(detailed and self.checks is not None)
        self.columns[10].set_visible(detailed and self.checks is not None)
        self.columns[11].set_visible(detailed and any(r.origin_row is not None for r in self.rows))
        self.columns[11].set_title("PDF page:line" if any(r.origin_page is not None for r in self.rows) else "Original sheet row")
        money=lambda amount:format_amount(amount,currency)
        for i,txt in [(5,"Debit ("+currency+")"),(6,"Credit ("+currency+")"),(7,"Reported balance ("+currency+")"),(10,"Difference ("+currency+")")]:
            self.columns[i].set_title(txt)
        for r in rows[:PREVIEW_LIMIT]:
            c=(self.checks or {}).get(r.source_row)
            state=c.status if c else "not_requested"
            reason=("Dup + mismatch" if r.possible_duplicate and state=="mismatch" else
                    "Possible duplicate" if r.possible_duplicate else "Balance mismatch" if state=="mismatch" else
                    "Missing balance evidence" if state in {"missing_balance","missing_previous"} else
                    "Balance match" if state=="match" else "First row" if state=="no_previous" else "Not checked")
            self.store.append([str(r.source_row),r.date,r.time or "",r.description[:300],r.reference[:200],
                               money(r.debit),money(r.credit),"" if r.reported_balance is None else money(r.reported_balance),
                               "yes" if r.possible_duplicate else "no",c.status if c else "not checked",
                               "" if c is None or c.difference is None else money(c.difference),
                               (f"{r.origin_page}:{r.origin_row}"+(" OCR" if r.origin_method else "") if r.origin_page is not None else str(r.origin_row) if r.origin_row is not None else ""),reason])
        self.details.set_text(f"{min(len(rows),PREVIEW_LIMIT)} shown / {len(rows)} matched · {len(self.rows)} "+("currency-group rows" if self.group_currency else "total"))
        evidence=[]
        duplicates=sum(r.possible_duplicate for r in self.rows)
        if duplicates:evidence.append(f"{duplicates} possible duplicate rows (retained)")
        if self.checks is not None:
            counts={status:sum(c.status==status for c in self.checks.values()) for status in ("match","mismatch")}
            evidence.append(f"Balance checks: {counts['match']} match · {counts['mismatch']} mismatch · {len(self.checks)-sum(counts.values())} not checkable")
        meta=getattr(self,"ofx_meta",None)
        if meta is not None:
            evidence.append(meta["syntax"])
            if meta["reported_ledger_balance"] is not None:evidence.append(f"Reported ledger {currency} {meta['reported_ledger_balance']} ({meta['ledger_date']})")
            if meta["reported_available_balance"] is not None:evidence.append(f"Available {currency} {meta['reported_available_balance']} ({meta['available_date']})")
            evidence.append("Balances not verified.")
        self.status.set_text("REVIEW  ·  "+"  ·  ".join(evidence) if evidence else "REVIEW  ·  No current source flags. No balance certification.")
        warning=bool(duplicates or (self.checks and any(c.status=="mismatch" for c in self.checks.values())))
        ctx=self.status.get_style_context()
        if warning:ctx.add_class("naija-notice-warning")
        else:ctx.remove_class("naija-notice-warning")

        if self.group_currency:self.status.set_text(f"{self.group_currency} group only · no cross-currency total or balance check. "+self.status.get_text())

    def group_metadata(self):
        if self.group_currency is None or self.currency_groups is None:return None
        return {"review_scope":"selected_currency_group","group_currency":self.group_currency,
                "source_currency_group_count":len(self.currency_groups),
                "source_total_rows":sum(len(rows) for rows in self.currency_groups.values())}

    def export_summary_preview(self,path):
        if self.rows is None:raise ValueError("Preview a statement first.")
        if path.resolve()==self.source.resolve():raise ValueError("Choose a destination different from the source.")
        export_summary(self.rows,path,self.checks,source_metadata=self.group_metadata() or getattr(self,"ofx_meta",None))

    def accounting_plan(self,style):
        from accounting_export import prepare
        snapshot=self.current_review_snapshot()
        if snapshot is None:raise ValueError("Preview and review a statement first.")
        if self.coverage_report and self.coverage_report.get("status")=="differences_found":
            raise ValueError("Independent coverage differences need review before accounting export.")
        return prepare(snapshot,style,snapshot.currency)

    def export_accounting_preview(self,path,style,confirm_bank,ack_duplicates):
        from accounting_export import export_bundle
        plan=self.accounting_plan(style)
        return export_bundle(plan,path,confirm_bank_account=confirm_bank,ack_duplicate_hints=ack_duplicates)

    def accounting_export_dialog(self,*_):
        # Direction is fixed to the documented signed layout. Date order and the
        # destination account/currency must be confirmed separately by the user.
        try:plan=self.accounting_plan("dmy")
        except (ValueError,OSError) as exc:
            self.details.set_text(f"Accounting export refused: {exc}");return
        r=plan.report
        dlg=Gtk.Dialog(title="Prepare accounting import bundle",transient_for=self,modal=True)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Choose new ZIP",Gtk.ResponseType.OK)
        dlg.set_default_size(550,-1)
        area=dlg.get_content_area();area.set_border_width(14);area.set_spacing(10)
        area.pack_start(label("QuickBooks-style signed CSV","naija-section-title"),False,False,0)
        area.pack_start(label(f"{r['source_row_count']} selected rows · {r['currency']} · Money in {r['gross_in']} · Money out {r['gross_out']} · net {r['net']}","naija-muted",wrap=True),False,False,0)
        area.pack_start(label("All selected rows, not just current filters. Positive means money in; negative means money out. Unencrypted ZIP contains transactions.csv and a separate source-row reconciliation report. Actual QuickBooks import is not independently verified.","naija-muted",wrap=True),False,False,0)
        dates=Gtk.ComboBoxText();dates.append("dmy","DD/MM/YYYY");dates.append("mdy","MM/DD/YYYY")
        dates.get_accessible().set_name("Confirm destination date order")
        area.pack_start(label("Choose date order in the destination account:"),False,False,0);area.pack_start(dates,False,False,0)
        confirm=Gtk.CheckButton(label=f"Destination is a bank account in {r['currency']}, not a credit card")
        area.pack_start(confirm,False,False,0)
        duplicates=Gtk.CheckButton(label=f"I reviewed the {r['duplicate_hints_retained']} possible duplicates; retain them all")
        if r["duplicate_hints_retained"]:area.pack_start(duplicates,False,False,0)
        def update(*_):
            dlg.set_response_sensitive(Gtk.ResponseType.OK,confirm.get_active() and dates.get_active_id() is not None and (not r["duplicate_hints_retained"] or duplicates.get_active()))
        dates.connect("changed",update);confirm.connect("toggled",update);duplicates.connect("toggled",update);update()
        dlg.show_all();response=dlg.run();style=dates.get_active_id();bank=confirm.get_active();ack=duplicates.get_active();dlg.destroy()
        if response!=Gtk.ResponseType.OK:return
        chooser=Gtk.FileChooserDialog(title="Save private accounting export bundle",parent=self,action=Gtk.FileChooserAction.SAVE)
        chooser.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new ZIP",Gtk.ResponseType.ACCEPT)
        chooser.set_current_name("accounting-import.zip")
        response=chooser.run();filename=chooser.get_filename();chooser.destroy()
        if response==Gtk.ResponseType.ACCEPT and filename:
            try:
                r=self.export_accounting_preview(Path(filename),style,bank,ack)
                self.details.set_text(f"Saved {r['export_row_count']} source rows in a private unencrypted ZIP. Verify the target account before importing.")
            except (ValueError,OSError,csv.Error) as exc:self.details.set_text(f"Accounting export refused: {exc}")

    def summary_dialog(self,*_):
        if self.rows is None:return
        dlg=Gtk.FileChooserDialog(title="Save totals only (no transaction descriptions or references)",parent=self,action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new summary",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("statement-totals.csv")
        result=dlg.run();path=dlg.get_filename();dlg.destroy()
        if result==Gtk.ResponseType.ACCEPT and path:
            try:self.export_summary_preview(Path(path))
            except (OSError,ValueError,csv.Error) as exc:self.details.set_text(f"Not saved: {exc}")
            else:self.details.set_text("Saved full-statement aggregate totals; financial sums may still be private.")

    def export_issues_preview(self,path):
        if self.rows is None:raise ValueError("Preview a statement first.")
        if path.resolve()==self.source.resolve():raise ValueError("Choose a different destination.")
        export_issues(self.rows,path,self.checks)

    def issues_dialog(self,*_):
        if self.rows is None:return
        dlg=Gtk.FileChooserDialog(title="Save separate issue list (not the full statement)",parent=self,action=Gtk.FileChooserAction.SAVE)
        dlg.add_buttons("Cancel",Gtk.ResponseType.CANCEL,"Save new issues CSV",Gtk.ResponseType.ACCEPT)
        dlg.set_current_name("statement-review-issues.csv")
        result=dlg.run();path=dlg.get_filename();dlg.destroy()
        if result==Gtk.ResponseType.ACCEPT and path:
            try:self.export_issues_preview(Path(path))
            except (OSError,ValueError,csv.Error) as exc:self.details.set_text(f"Not saved: {exc}")
            else:self.details.set_text("Saved flagged row pointers and reasons only. This is not the complete statement or proof of fraud.")

    def load_custom_demo(self):
        self.profile.set_active_id("custom")
        self.date_format.set_active_id("dmy")
        self.delimiter.set_active_id("comma")
        self.order.set_active_id("oldest-first")
        file = ROOT / "examples" / "synthetic-custom.csv"
        self.file.set_filename(str(file))
        self.mapping = validate_mapping(load_mapping(ROOT/"examples"/"synthetic-custom-mapping.json"), read_headers(file))
        self.mapping_source = str(file)
        self.refresh_mapping_label()
        return self.preview()

    def map_columns(self, *_):
        name = self.file.get_filename()
        if not name:
            self.status.set_text("Choose a CSV file before mapping its columns.")
            return
        try:
            headers = read_headers(Path(name),self.delimiter.get_active_id())
        except (OSError, ValueError, csv.Error, UnicodeError) as exc:
            self.status.set_text(f"Cannot read column names: {exc}")
            return
        dialog = Gtk.Dialog(title="Explicit column mapping", transient_for=self, modal=True)
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Review mapping", Gtk.ResponseType.OK)
        dialog.set_default_size(690, 650)
        area = dialog.get_content_area()
        area.set_border_width(12)
        info = Gtk.Label(label="Assign only known meanings. Choose either debit + credit or a signed amount with its direction. No transaction values are shown here.")
        info.set_xalign(0); info.set_line_wrap(True)
        area.pack_start(info, False, False, 8)
        grid = Gtk.Grid(column_spacing=10,row_spacing=7)
        area.pack_start(grid, True, True, 0)
        widgets = {}
        selected = self.mapping or ({"origin_row":"__pdf_line","origin_page":"__pdf_page",**({"origin_method":"__pdf_method"} if "__pdf_method" in headers else {})} if "__pdf_line" in headers and "__pdf_page" in headers else {})
        for row, (role, label) in enumerate([
            ("date","Date (required)"),("description","Description (required)"),
            ("reference","Reference (optional)"),("debit","Debit / money out"),
            ("credit","Credit / money in"),("amount","Signed amount (alternative)"),
            ("balance","Reported balance (optional)"),("currency","Currency column (or confirm whole file)"),
            ("origin_row","Original row / PDF extracted line (optional)")
        ]+([("origin_page","Original PDF page")] if "__pdf_page" in headers else [])+([("origin_method","OCR verification method")] if "__pdf_method" in headers else [])):
            box = Gtk.ComboBoxText()
            box.append("none", "(not mapped)")
            for index, header in enumerate(headers):
                box.append(str(index), header)
            box.set_active_id(str(headers.index(selected[role])) if selected.get(role) in headers else "none")
            box.set_hexpand(True)
            lab = Gtk.Label(label=label); lab.set_xalign(0); lab.set_mnemonic_widget(box)
            box.get_accessible().set_name(label)
            grid.attach(lab,0,row,1,1); grid.attach(box,1,row,1,1)
            widgets[role]=box
        sign = Gtk.ComboBoxText()
        sign.append("none","Choose for signed amounts")
        sign.append("credit","Positive means money in")
        sign.append("debit","Positive means money out")
        sign.set_active_id(selected.get("positive_means","none"))
        label = Gtk.Label(label="Signed amount direction"); label.set_xalign(0)
        extra_row=len(widgets)
        grid.attach(label,0,extra_row,1,1); grid.attach(sign,1,extra_row,1,1)
        currency_code=Gtk.ComboBoxText()
        for code in CURRENCY_DECIMALS:currency_code.append(code,code+f" ({CURRENCY_DECIMALS[code]} decimal places)")
        currency_code.set_active_id(selected.get("statement_currency","NGN"))
        cap=Gtk.Label(label="Statement currency");cap.set_xalign(0);cap.set_mnemonic_widget(currency_code)
        grid.attach(cap,0,extra_row+1,1,1);grid.attach(currency_code,1,extra_row+1,1,1)
        decimal_style=Gtk.ComboBoxText()
        decimal_style.append("period","1,234.56 — period decimal")
        decimal_style.append("comma","1.234,56 — comma decimal")
        decimal_style.set_active_id(selected.get("decimal_style","period"))
        cap=Gtk.Label(label="Number convention");cap.set_xalign(0);cap.set_mnemonic_widget(decimal_style)
        grid.attach(cap,0,extra_row+2,1,1);grid.attach(decimal_style,1,extra_row+2,1,1)
        assume = Gtk.CheckButton(label="I confirm all amounts use the selected currency (no currency column mapped)")
        assume.set_active(selected.get("assume_ngn",False) or selected.get("confirm_currency",False))
        area.pack_start(assume,False,False,8)
        error = Gtk.Label(label="")
        error.set_xalign(0); error.set_line_wrap(True)
        area.pack_start(error,False,False,2)
        dialog.show_all()
        while dialog.run() == Gtk.ResponseType.OK:
            mapping = {role: headers[int(box.get_active_id())] for role,box in widgets.items()
                       if box.get_active_id() != "none"}
            if sign.get_active_id() != "none":
                mapping["positive_means"] = sign.get_active_id()
            mapping["delimiter"]=self.delimiter.get_active_id()
            mapping["date_format"]=self.date_format.get_active_id()
            mapping["statement_currency"]=currency_code.get_active_id()
            mapping["decimal_style"]=decimal_style.get_active_id()
            if assume.get_active():
                mapping["confirm_currency"] = True
            used = {mapping[role] for role in widgets if role in mapping}
            mapping["ignore"] = [header for header in headers if header not in used]
            try:
                validate_mapping(mapping,headers)
            except ValueError as exc:
                error.set_text(str(exc)); continue
            if mapping["ignore"] and not self.confirm_ignored(mapping["ignore"]):
                error.set_text("Review or adjust the unmapped columns before confirming."); continue
            self.mapping, self.mapping_source = mapping, name
            self.invalidate()
            self.refresh_mapping_label()
            break
        dialog.destroy()

    def confirm_ignored(self, headers):
        dialog = Gtk.Dialog(title="Confirm unmapped columns",transient_for=self,modal=True)
        dialog.add_buttons("Go back",Gtk.ResponseType.CANCEL,"Ignore these columns in report",Gtk.ResponseType.OK)
        dialog.set_default_size(500,330)
        area = dialog.get_content_area(); area.set_border_width(12)
        label = Gtk.Label(label="These columns will not appear in the normalized output. Your original CSV remains unchanged. Review them before proceeding.")
        label.set_xalign(0); label.set_line_wrap(True)
        area.pack_start(label,False,False,8)
        sc = Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.AUTOMATIC,Gtk.PolicyType.AUTOMATIC)
        listing=Gtk.TextView(editable=False,cursor_visible=False)
        listing.get_buffer().set_text("\n".join(headers))
        listing.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sc.add(listing); area.pack_start(sc,True,True,0)
        dialog.show_all()
        confirmed=dialog.run()==Gtk.ResponseType.OK
        dialog.destroy()
        return confirmed

    def load_demo(self):
        self.profile.set_active_id("bankstract")
        self.date_format.set_active_id("iso")
        self.order.set_active_id("oldest-first")
        self.file.set_filename(str(ROOT / "examples" / "synthetic-bankstract.csv"))
        return self.preview()

    def preview_currency_groups(self,*_):
        name=self.file.get_filename()
        mapping=self.mapping
        if not name or self.profile.get_active_id()!="custom" or mapping is None or self.mapping_source!=name or "currency" not in mapping:
            self.status.set_text("Map an explicit currency column before grouping.");return False
        # Grouped rows may not be chronologically continuous within an account.
        # No balance checks or exchange rates are inferred.
        self.order.set_active_id("none")
        self.invalidate()
        try:
            groups=normalize_custom(Path(name),self.date_format.get_active_id(),mapping,group_currencies=True)
        except (OSError,ValueError,csv.Error,UnicodeError) as exc:
            self.status.set_text(f"Cannot group currencies: {exc}");return False
        self.currency_groups=groups
        self._group_source=Path(name)
        self._group_changing=True
        self.group_select.remove_all()
        for code,rows in groups.items():self.group_select.append(code,f"{code} · {len(rows)} rows")
        self.group_select.set_active(0);self._group_changing=False
        self.group_context.set_text(f"{len(groups)} currency groups · {sum(len(rows) for rows in groups.values())} original rows · export selected group only")
        self.switch_currency_group()
        return True

    def switch_currency_group(self,*_):
        if self._group_changing or self.currency_groups is None:return
        code=self.group_select.get_active_id()
        if code not in self.currency_groups:return
        self.group_currency=code;self._journal_snapshot=None;self.set_coverage_report(None)
        self.search.set_text("");self.review_filter.set_active_id("all")
        self.display_preview(list(self.currency_groups[code]),None,self._group_source)

    def preview(self):
        self.invalidate()
        name = self.file.get_filename()
        if not name:
            self.status.set_text("Choose a statement file first.")
            return False
        try:
            source = Path(name)
            profile = self.profile.get_active_id()
            mapping = self.mapping if profile == "custom" else None
            if profile == "custom" and (mapping is None or self.mapping_source != name):
                raise ValueError("Confirm the selected file’s custom column mapping first.")
            if profile=="ofx":
                from ofx_import import read_ofx,metadata
                result=read_ofx(source);rows=list(result.rows);self.ofx_meta=metadata(result);self._ofx_scope=result.account_scope
            else:rows = normalize(source, profile, self.date_format.get_active_id(), mapping)
            order = self.order.get_active_id()
            if order != "none" and mapping is not None and "balance" not in mapping:
                raise ValueError("Balance checks require a mapped balance column.")
            checks = check_balances(rows, order) if order != "none" else None
        except (OSError, ValueError, csv.Error, UnicodeError) as exc:
            self.status.set_text(f"Cannot preview: {exc}")
            return False
        return self.display_preview(rows,checks,source)

    def display_preview(self,rows,checks,source):
        self.rows, self.checks, self.source = rows, checks, source
        self.status.set_text(summarize(rows, checks))
        report=summary_report(rows,checks)
        self.source_context.set_text(f"{source.name}  ·  {report['currency']}{' group only' if self.group_currency else ''}  ·  {report['period_start']} to {report['period_end']}")
        for key in ("credits","debits","net_movement"):
            self.metric_labels[key].set_text(report["currency"]+" "+self.display_money(report[key]))
        self.metric_labels["flagged_rows"].set_text(str(report["flagged_rows"]))
        for key in ("credits","debits"):self.metric_notes[key].set_text("Selected currency group" if self.group_currency else "All source rows")
        self.footer.set_text("Exports cover this selected currency group only. No conversion or combined total." if self.group_currency else "Review hints are not proof of fraud · Exports cover all source rows unless explicitly issue-only.")
        self.render_rows()
        self.save.set_label(f"Export {self.group_currency} group · {len(rows)} rows" if self.group_currency else f"Export all {len(rows)} rows");self.save.set_sensitive(True)
        self.save_summary.set_sensitive(True)
        self.save_issues.set_sensitive(bool(report["flagged_rows"]))
        self.import_panel.set_expanded(False)
        self.update_review_layout()
        return True

    def export_preview(self, path):
        if self.rows is None:
            raise ValueError("Preview a statement first.")
        if path.resolve() == self.source.resolve():
            raise ValueError("Choose a destination different from the source.")
        export(self.rows, path, self.checks)

    def save_dialog(self, *_):
        if self.rows is None:
            return
        dialog = Gtk.FileChooserDialog(title="Save a new reviewed CSV", parent=self,
                 action=Gtk.FileChooserAction.SAVE)
        dialog.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Save new file", Gtk.ResponseType.ACCEPT)
        dialog.set_current_name(f"reviewed-{self.group_currency}-group.csv" if self.group_currency else "reviewed-statement.csv")
        dialog.set_do_overwrite_confirmation(False)  # The export refuses existing paths.
        result = dialog.run()
        path = dialog.get_filename()
        dialog.destroy()
        if result == Gtk.ResponseType.ACCEPT and path:
            try:
                self.export_preview(Path(path))
            except (OSError, ValueError, csv.Error) as exc:
                self.details.set_text(f"Not saved: {exc}")
            else:
                self.details.set_text(f"Saved {len(self.rows)} reviewed rows to a new file: {path}")

def self_test():
    win = ToolkitWindow()
    try:
        assert win.load_demo()
        assert win.rows is not None and len(win.rows) == 6
        assert len(win.store) == 6 and win.save.get_sensitive()
        assert "1 mismatch" in win.status.get_text()
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"reviewed.csv"
            win.export_preview(target)
            with target.open(newline="",encoding="utf-8") as f:
                records = list(csv.DictReader(f))
            assert len(records) == 6 and records[4]["balance_difference_ngn"] == "0.01"
            try:
                win.export_preview(target)
            except FileExistsError:
                pass
            else:
                raise AssertionError("Existing destination overwritten")
        win.profile.set_active_id("signed")
        assert win.rows is None and not win.save.get_sensitive()
        assert win.load_custom_demo()
        assert win.rows is not None and len(win.rows) == 4 and len(win.store) == 4
        assert "783.10" in win.metric_labels["net_movement"].get_text()
        assert "1 columns" in win.mapping_label.get_text()
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"mapped.csv"
            win.export_preview(target)
            with target.open(newline="",encoding="utf-8") as f: records=list(csv.DictReader(f))
            assert len(records) == 4 and records[2]["debit_ngn"] == "20.00" and records[0]["currency_basis"] == "mapped_column"
        assert win.load_intl_demo()
        assert "USD 865.46" in win.metric_labels["net_movement"].get_text()
        win.review_filter.set_active_id("flagged")
        assert len(win.store)==1
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"all.csv";win.export_preview(path)
            with path.open(newline="",encoding="utf-8") as f: assert len(list(csv.DictReader(f)))==4
            summary=Path(d)/"summary.csv";win.export_summary_preview(summary)
            assert "865.46" in summary.read_text() and "USD-DEMO" not in summary.read_text()
            issues=Path(d)/"issues.csv";win.export_issues_preview(issues)
            with issues.open(newline="",encoding="utf-8") as f:issue_rows=list(csv.DictReader(f))
            assert len(issue_rows)==1 and issue_rows[0]["source_row"]=="5" and "USD-DEMO" not in issues.read_text()
        win.search.set_text("does not exist");win.render_rows();assert len(win.store)==0
        assert win.load_eur_demo()
        assert "EUR 107.00" in win.metric_labels["net_movement"].get_text()
        assert len(win.store)==4 and win.delimiter.get_active_id()=="semicolon"
        with tempfile.TemporaryDirectory() as d:
            template=Path(d)/"test.mapping.json"
            save_mapping(win.mapping,read_headers(win.source,"semicolon"),template)
            win.file_changed()
            assert win.apply_template(template) and win.preview()
            assert len(win.store)==4
        win.file_changed()
        assert win.mapping is None and not win.save.get_sensitive()
        print("GTK dashboard self-test passed: NGN/USD/EUR previews, filters, whole-row and summary exports, reusable mapping, no overwrite, invalidation.")
    finally:
        win.destroy()

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--demo", action="store_true", help="Open with fictional demo, never personal records")
    p.add_argument("--custom-demo",action="store_true",help="Open the fictional custom mapping example")
    p.add_argument("--intl-demo",action="store_true",help="Open fictional USD example")
    p.add_argument("--eur-demo",action="store_true",help="Open fictional EUR semicolon example")
    p.add_argument("--self-test", action="store_true", help="Run synthetic GTK smoke check")
    a = p.parse_args(argv)
    if a.self_test:
        self_test()
        return 0
    win = ToolkitWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    if a.eur_demo:
        win.load_eur_demo()
    elif a.intl_demo:
        win.load_intl_demo()
    elif a.custom_demo:
        win.load_custom_demo()
    elif a.demo:
        win.load_demo()
    Gtk.main()
    return 0

if __name__ == "__main__":
    sys.exit(main())
