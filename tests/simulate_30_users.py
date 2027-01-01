#!/usr/bin/env python3
"""30 isolated fictional user acceptance scenarios, not human/customer feedback.

Runs actual GTK window/components and CLI using temporary synthetic files only.
Each case gets a fresh process, window and temp directory. No real accounts/data,
no network, no automated claims of screen-reader or real-world bank certification.
"""
from pathlib import Path
import argparse,csv,json,os,resource,subprocess,sys,tempfile,time,traceback,zipfile
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from statement_toolkit import normalize,summary_report,read_headers,save_mapping,load_mapping
from statement_compare import Snapshot,compare
from evidence_pack import verify_pack
from ofx_import import read_ofx
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,GLib,Gdk
from toolkit_gui import ToolkitWindow

CASES={
1:("Chidi","Nigerian student","Find allowance spending and repeated debit","GTK"),
2:("Ada","Wallet user","Separate successful movements from failed/pending/repeated transfers","GTK"),
3:("Léa","French student","Import ambiguous regional dates and comma decimals","GTK"),
4:("Daniel","Campus freelancer","Map expense-positive amounts and explicitly ignore category","GTK"),
5:("Musa","Cross-border contractor","Prevent a combined mixed-currency total","GTK"),
6:("Hana","Exchange student","Import whole-yen movements; refuse invalid precision","GTK"),
7:("Adaeze","Charity treasurer","Compare overlapping same-account statement exports","GTK"),
8:("Amaka","Small-business bookkeeper","Trace changed receipt and posting date","GTK"),
9:("Femi","Inventory clerk","Withhold multiple repeated-reference rows","GTK"),
10:("Zara","Independent contractor","Resolve amount/date candidates without ambiguous pairing","GTK"),
11:("Chidi II","Travel reimbursement clerk","Reject false opposite-direction matches and mixed-currency comparison","GTK"),
12:("Tola","Audit trainee","Refuse accidentally comparing same source file","GTK"),
13:("Maya","US freelancer","Import XML OFX and identify repeat FITIDs with preserved timestamp","GTK"),
14:("Elias","German nonprofit treasurer","Import legacy QFX with Windows-1252 characters","GTK"),
15:("Nneka","School finance assistant","Extract XLSX table and preserve worksheet trace","GTK"),
16:("Tomas","Multi-account auditor","Protect account scope and avoid asserting global FITID identity","GTK + core"),
17:("Nora","PDF-only cardholder","Import a bank statement supplied only as PDF","GTK"),
18:("Salma","Kuwaiti merchant","Preserve three-decimal KWD amounts, refuse invalid JPY precision","GTK"),
19:("Amara","Internal-controls assistant","Record review disposition without changing flags or totals","GTK"),
20:("Ngozi","Nonprofit treasurer","Save and restore a journal in a fresh session","GTK"),
21:("Tariq","Compliance reviewer","Refuse restoring journal for a different source","GTK"),
22:("Lina","Accountant","Export all rows while reviewing a filtered issue list","GTK"),
23:("Dayo","Evidence reviewer","Create evidence ZIP and detect altered contained report","GTK + verifier"),
24:("Aisha","Office administrator","Refuse overwrites, preserve source, verify private file mode","GTK"),
25:("Ife","First-time laptop user","Navigate with shortcuts, preserve selected issue and fit screen","GTK scripted"),
26:("Marisol","European freelancer","Save and reload a mapping template; reject wrong header","GTK + mapping API"),
27:("Chinedu","Office assistant","Reject bad dates and contradictory debit/credit, recover safely","GTK"),
28:("Nia","Integration developer","Run deterministic CLI candidate export and no-overwrite","CLI"),
29:("Elena","Privacy-conscious treasurer","Safe CSV text and minimized totals report","GTK"),
30:("Kofi","Low-RAM developer","Count crowded match candidates without materializing all edges","GTK stress"),
}
def eq(actual,expected,label):
    if actual!=expected:raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")
def yes(condition,label):
    if not condition:raise AssertionError(label)
def expect_error(callback,kind=ValueError,contains=None):
    try:callback()
    except kind as e:
        if contains and contains.casefold() not in str(e).casefold():raise AssertionError(f"Unexpected error: {e}") from e
        return str(e)
    raise AssertionError("operation unexpectedly succeeded")
def csvrows(p):
    with p.open(newline="",encoding="utf-8") as f:return list(csv.DictReader(f))
def write(p,text):
    p.write_text(text,encoding="utf-8");return p
def split(p,records):
    with p.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(["Date","Description","Debit","Credit","Reference"]);w.writerows(records)
    return p
def fresh():
    w=ToolkitWindow();w.show_all()
    while Gtk.events_pending():Gtk.main_iteration_do(False)
    return w
def load(w,path,profile="split",date="dmy",mapping=None):
    w.nav_import();w.profile.set_active_id(profile);w.date_format.set_active_id(date)
    w.file.set_filename(str(path));w.file_changed()
    if mapping is not None:w.apply_template(mapping)
    return w.preview()
def fixture(w,name):
    return getattr(w,name)()
def stat(w,key,expected):eq(w.metric_labels[key].get_text(),expected,key)
def mapfile(d,m,name="fixture"):
    return write(d/(name+".mapping.json"),json.dumps(m))
def signed_map(currency,**kw):
    return {"date":"Day","description":"Text","amount":"Value","reference":"Ref","currency":"Ccy","statement_currency":currency,"positive_means":"credit","ignore":[],"date_format":"iso",**kw}
def select_first(view):view.get_selection().select_path(Gtk.TreePath.new_from_string("0"))
def output_all(w,d,name="review.csv"):
    p=d/name;w.export_preview(p);return csvrows(p)
def confirm(answer=Gtk.ResponseType.OK):
    def step():
        for win in Gtk.Window.list_toplevels():
            if isinstance(win,Gtk.MessageDialog) and win.get_visible():win.response(answer)
        return False
    GLib.timeout_add(120,step)
def compare_files(w,a,b,confirm_scope=True):
    yes(load(w,a),"A preview");w.open_compare();p=w.pages["compare"];yes(p.capture("a"),"capture A")
    yes(load(w,b),"B preview");w.open_compare();yes(p.capture("b"),"capture B")
    yes(not p.preview(),"comparison must require explicit scope")
    if confirm_scope:p.confirm.set_active(True)
    return p
def full_compare(p,d,a_count,b_count,entries):
    target=d/"compare.csv";p.export_preview(target);rows=csvrows(target)
    eq(len(rows),entries,"comparison entries")
    eq(sum(bool(r["a_source_row"]) for r in rows),a_count,"A rows preserved")
    eq(sum(bool(r["b_source_row"]) for r in rows),b_count,"B rows preserved")
def suggest_ui(p,days):
    p.result_stack.set_visible_child_name("suggestions");q=p.candidates;q.window.set_value(days)
    yes(q.preview(),"suggestion run");return q
def note(w,status="follow_up",text="Fictional follow-up"):
    yes(w.load_intl_demo(),"USD demo import");original=summary_report(w.rows,w.checks)
    w.open_journal();p=w.pages["journal"];select_first(p.view);eq(p.selected_line(),5,"source row")
    p.record_decision(5,status,text);eq(summary_report(w.rows,w.checks),original,"financial values unchanged")
    return p,original

def case_1(w,d):
    p=split(d/"student.csv",[["2027-01-01","Allowance","","20000","ALW"],["2027-01-02","Meal","1500","","MEAL"],["2027-01-02","Meal","1500","","MEAL"],["2027-01-03","Transport","2500","","RIDE"]])
    before=p.read_bytes();yes(load(w,p,date="iso"),"preview");stat(w,"net_movement","NGN 14,500.00")
    eq(sum(r.possible_duplicate for r in w.rows),1,"duplicate hints")
    w.nav_flagged();eq(len(w.store),1,"issue view");eq(len(output_all(w,d)),4,"all rows exported");eq(p.read_bytes(),before,"source unchanged")
    w.open_insights();panel=w.pages["insights"];eq(panel.metrics["net"].get_text(),"NGN 14,500.00","insights exact full snapshot")
    eq(panel.report.months[0].duplicate_hints,1,"duplicate hints retained")
    eq(len(panel.report.outflows),2,"separate description groups")
    target=d/"monthly-insights.csv";panel.export_preview(target);eq(len(csvrows(target)),1,"monthly export")
    yes("MEAL" not in target.read_text(),"monthly aggregates do not include references")
    eq(p.read_bytes(),before,"source unchanged")
    w.open_categories();categories=w.pages["categories"]
    categories.row_view.get_selection().select_path(Gtk.TreePath.new_from_string("1"))
    categories.category.set_text("Meals")
    yes(categories.preview_rule() and categories.apply_rule(),"explicit user rule")
    eq(categories.metrics["labeled"].get_text(),"2","both duplicate-hinted meal records retained")
    categories.stack.set_visible_child_name("summary");dest=d/"category-totals.csv";categories.export_preview(dest)
    details=csvrows(dest);eq(sum(int(r["row_count"]) for r in details),4,"all category rows retained")
    categories.stack.set_visible_child_name("trends");trends=categories.trends
    eq(len(trends.report.periods),1,"one observed month only")
    eq(sum(g.count for g in trends.report.periods[0].groups),4,"monthly category rows retained")
    target=d/"category-monthly.csv";categories.export_preview(target);eq(len(csvrows(target)),2,"monthly category aggregate export")
    trends.stack.set_visible_child_name("compare");yes(not trends.can_export() and not trends.compare_button.get_sensitive(),"one observed month cannot be compared")
    categories.session.save(d/"category-session.json");eq(p.read_bytes(),before,"original unchanged by labels")
    return "PASS","₦20,000 in, ₦5,500 out, ₦14,500 net; one duplicate hint, 4 records retained; monthly insight, private aggregate export, explicit meal label rule and observed-month category trends verified."
def case_2(w,d):
    p=d/"wallet.csv";rows=[["IN","2027-01-01","FAMILY","0007","15000","SUCCESS","Allowance"],["OUT","2027-01-02","0007","SHOP","3200","SUCCESS","Food"],["FAIL","2027-01-03","0007","SHOP","1200","FAILED","Failed"],["PEND","2027-01-03","0007","SHOP","500","PENDING","Pending"],["DUP","2027-01-04","FAMILY","0007","2500","SUCCESS","Topup"]]*1
    rows+=[rows[-1][:],["CONF","2027-01-05","0007","SHOP","1800","SUCCESS","Conflict"],["CONF","2027-01-05","0007","SHOP","1800","FAILED","Conflict"],["SELF","2027-01-06","0007","0007","100","SUCCESS","Self"],["OTHER","2027-01-07","FAMILY","SHOP","300","SUCCESS","Other"]]
    with p.open("w",newline="") as f:c=csv.writer(f);c.writerow(["TransactionRef","Date","DebitAccount","CreditAccount","Amount","Status","Narration"]);c.writerows(rows)
    w.open_wallet_review();v=w.pages["wallet"];v.file.set_filename(str(p));v.account.set_text("0007");v.confirm.set_active(True);yes(v.preview(),"wallet review")
    eq(v.metrics["candidate"].get_text(),"2","candidate movements");eq(v.metrics["withheld"].get_text(),"8","withheld")
    eq(v.metrics["net"].get_text(),"NGN 11800.00","candidate net")
    out=d/"wallet-review.csv";v.export_preview(out);items=csvrows(out);eq(len(items),10,"wallet rows")
    yes(all(not i["candidate_debit_ngn"] and not i["candidate_credit_ngn"] for i in items if i["review_status"]!="candidate_success"),"withheld amounts not counted")
    yes("0007" not in out.read_text(),"dedicated account ID omitted")
    v.account.set_text("7");yes(v.preview(),"wrong-account report");yes("WARNING" in v.status.get_text(),"wrong-account warning")
    v.confirm.set_active(False);yes(not v.preview(),"currency confirmation required")
    return "PASS","2 candidate transfers, 8 withheld, ₦11,800 candidate net; all 10 preserved; wrong wallet warned and unconfirmed currency refused."
def case_3(w,d):
    p=write(d/"regional.csv","Day;Memo;Debit;Credit;Ref;Ccy\n03/04/2027;Grant;;1.000,50;A;EUR\n04/05/2027;Materials;12,34;;B;EUR\n13/05/2027;Refund;;10,00;C;EUR\n")
    m={"date":"Day","description":"Memo","debit":"Debit","credit":"Credit","reference":"Ref","currency":"Ccy","statement_currency":"EUR","delimiter":"semicolon","decimal_style":"comma","date_format":"dmy","ignore":[]}
    yes(load(w,p,"custom","dmy",mapfile(d,m)),"regional preview");stat(w,"net_movement","EUR 998.16")
    eq([r.date for r in w.rows],["2027-04-03","2027-05-04","2027-05-13"],"explicit date convention")
    eq(len(output_all(w,d)),3,"export")
    w.nav_import();w.date_format.set_active_id("mdy");yes(not w.preview() and not w.save.get_sensitive(),"invalid MDY refused")
    return "PASS","EUR 998.16, three actual DMY dates; wrong MDY rejected on invalid date. Ambiguous dates alone require user choice."
def case_4(w,d):
    p=write(d/"expenses.csv","Day,Text,Value,Ref,Ccy,Category\n2027-01-01,Meal,2000,M1,NGN,Food\n2027-01-02,Allowance,-10000,A1,NGN,Income\n2027-01-03,Data,500,D1,NGN,Utilities\n")
    m=signed_map("NGN",positive_means="debit",ignore=["Category"])
    yes(load(w,p,"custom","iso",mapfile(d,m)),"explicit sign mapping");stat(w,"net_movement","NGN 7,500.00")
    eq(sum(r.debit for r in w.rows),250000,"debit in minor units");eq(sum(r.credit for r in w.rows),1000000,"credit")
    eq(len(output_all(w,d)),3,"export")
    invalid={k:v for k,v in m.items() if k!="positive_means"}
    expect_error(lambda:load(w,p,"custom","iso",mapfile(d,invalid,"bad")),contains="positive_means")
    return "PASS","Expense-positive mapping produces ₦7,500 net; missing direction refused. Category explicitly ignored, not silently inferred."
def case_5(w,d):
    p=write(d/"mixed.csv","Day,Text,Value,Ref,Ccy\n2027-01-02,Local job,5000,N1,NGN\n2027-01-03,Remote job,25,U1,USD\n")
    yes(not load(w,p,"custom","iso",mapfile(d,signed_map("NGN"))),"mixed currency reject NGN")
    yes(not load(w,p,"custom","iso",mapfile(d,signed_map("USD"),"usd")),"mixed currency reject USD")
    for c,value in (("NGN","5000"),("USD","25")):
        f=write(d/(c+".csv"),f"Day,Text,Value,Ref,Ccy\n2027-01-02,Fictional job,{value},REF,{c}\n")
        yes(load(w,f,"custom","iso",mapfile(d,signed_map(c),c)),"single currency")
        eq(len(output_all(w,d,c+"-out.csv")),1,"one source row")
    yes(not load(w,p,"custom","iso",mapfile(d,signed_map("NGN"),"group")),"mixed single-group preview refused")
    yes(w.preview_currency_groups(),"group mixed source")
    eq(set(w.currency_groups),{"NGN","USD"},"preserved independent currencies")
    w.group_select.set_active_id("NGN");stat(w,"net_movement","NGN 5,000.00");eq(len(output_all(w,d,"group-ngn.csv")),1,"NGN group export")
    w.group_select.set_active_id("USD");stat(w,"net_movement","USD 25.00");eq(len(output_all(w,d,"group-usd.csv")),1,"USD group export")
    eq(w.rows[0].source_row,3,"original source line")
    return "PASS","Mixed file grouped directly using mapped currency column; NGN 5,000.00 and USD 25.00 remain separate, each exported with original row trace. No combined total or FX."

def case_6(w,d):
    p=write(d/"yen.csv","Day,Text,Value,Ref,Ccy\n2027-01-03,Allowance,1200,J1,JPY\n2027-01-04,Train,-450,J2,JPY\n")
    m=mapfile(d,signed_map("JPY"));yes(load(w,p,"custom","iso",m),"JPY import");stat(w,"net_movement","JPY 750")
    eq(len(output_all(w,d)),2,"JPY export")
    bad=write(d/"bad-yen.csv",p.read_text().replace("-450,","-450.01,"))
    yes(not load(w,bad,"custom","iso",m) and not w.can_export_current(),"fraction refused")
    return "PASS","JPY 750 with no decimals; fractional yen refused instead of rounding."
def case_7(w,d):
    a=split(d/"a.csv",[["01/01/2027","Donation","","5000","R1"],["02/01/2027","Supply","2000","","R2"]])
    b=split(d/"b.csv",[["01/01/2027","Donation","","5000","R1"],["03/01/2027","Receipt","","1000","R3"]])
    p=compare_files(w,a,b);yes(p.preview(),"compare");eq(dict(p.report.counts),{"aligned":1,"only_a":1,"only_b":1},"exact results")
    full_compare(p,d,2,2,3);q=suggest_ui(p,1);eq(q.result.counts["none"],2,"no false match")
    return "PASS","One aligned, one only A, one only B; 4 source rows in 3 findings; no false match."
def case_8(w,d):
    a=split(d/"a.csv",[["01/01/2027","Receipt","","12000","S1"],["02/01/2027","Supply","1000","","S2"]])
    b=split(d/"b.csv",[["01/01/2027","Receipt","","11750","S1"],["03/01/2027","Supply","1000","","S2"]])
    p=compare_files(w,a,b);yes(p.preview(),"compare");eq(p.report.counts["changed"],2,"changed")
    yes("credit" in p.report.entries[0].reason and "date" in p.report.entries[1].reason,"source changes explained")
    full_compare(p,d,2,2,2);eq(len(suggest_ui(p,1).result.results),0,"paired refs not reconsidered")
    return "PASS","₦250 credit difference and shifted date each flagged precisely; no fee assumption."
def case_9(w,d):
    a=split(d/"a.csv",[["01/01/2027","Stock","6000","","DUP1"]]*2);b=split(d/"b.csv",[["01/01/2027","Stock","6000","","DUP1"]])
    p=compare_files(w,a,b);yes(p.preview(),"compare");eq(p.report.counts["ambiguous"],3,"repeated group")
    full_compare(p,d,2,1,3);eq(suggest_ui(p,1).result.counts["withheld"],3,"withheld suggestions")
    return "PASS","All three repeated-reference source rows retained and withheld from suggestions; no deletion."
def case_10(w,d):
    a=split(d/"a.csv",[["02/01/2027","Dispatch","1500","",""],["03/01/2027","Stock 1","2500","","A1"],["03/01/2027","Stock 2","2500","","A2"]])
    b=split(d/"b.csv",[["03/01/2027","Dispatch","1500","","B1"],["03/01/2027","Stock","2500","","B2"]])
    p=compare_files(w,a,b);yes(p.preview(),"compare");q=suggest_ui(p,1);eq(dict(q.result.counts),{"candidate":2,"ambiguous":3},"one reciprocal pair and competition")
    q.window.set_value(0);yes(q.preview(),"zero window");eq(dict(q.result.counts),{"none":2,"ambiguous":3},"zero-day result")
    return "PASS","±1 day finds one mutually unique reciprocal pair, 3 ambiguities; ±0 removes the date-shifted candidate."
def case_11(w,d):
    a=split(d/"a.csv",[["02/01/2027","Outflow","7000","","A1"]]);b=split(d/"b.csv",[["02/01/2027","Inflow","","7000","B1"]])
    p=compare_files(w,a,b);yes(p.preview(),"compare");eq(suggest_ui(p,7).result.counts["none"],2,"opposite directions fail")
    p.clear();yes(load(w,a),"A");w.open_compare();yes(p.capture("a"),"capture NGN")
    yes(w.load_intl_demo(),"USD");w.open_compare();yes(p.capture("b"),"capture USD");p.confirm.set_active(True)
    yes(not p.preview() and not p.can_export(),"mixed currency refuse")
    return "PASS","Opposite directions not suggested; mixed currencies refused, no export."
def case_12(w,d):
    a=split(d/"a.csv",[["01/01/2027","Receipt","","1000","R1"]]);original=a.read_bytes()
    p=compare_files(w,a,a);yes(not p.preview() and not p.can_export(),"same source refused")
    yes("different source" in p.status.get_text(),"clear refusal")
    alias=d/"alias.csv";os.link(a,alias);p.clear();p=compare_files(w,a,alias)
    yes(not p.preview(),"same underlying file refused");eq(a.read_bytes(),original,"source unchanged")
    return "PASS","Same path and hard-linked same file both rejected."
def case_13(w,d):
    yes(w.load_ofx_demo(),"XML OFX import");stat(w,"net_movement","USD 485.66")
    eq([r.possible_duplicate for r in w.rows],[False,True,True],"repeat IDs")
    eq(w.rows[0].time,"12:30:00.000[-5:EST]","timestamp retained");eq(w.rows[1].time,None,"no invented midnight")
    w.nav_flagged();eq(len(w.store),2,"flagged rows");select_first(w.view);yes("OFX transaction #2" in w.row_detail.get_text(),"ordinal")
    out=d/"full.csv";w.export_preview(out);eq(len(csvrows(out)),3,"all source rows");yes("FICTIONAL-ACCOUNT-DO-NOT-EXPORT" not in out.read_text(),"account identifier omitted")
    yes("Balances not verified" in w.status.get_text(),"balance caveat")
    return "PASS","USD 485.66; two repeated FITIDs flagged, all three rows retained, timezone text and ordinal preserved."
def case_14(w,d):
    src=ROOT/"examples/synthetic-bank.qfx";p=d/"legacy.qfx";p.write_bytes(src.read_bytes().replace(b"Fictional purchase","Fictional café".encode("cp1252")))
    yes(load(w,p,"ofx","iso"),"QFX legacy import");stat(w,"net_movement","EUR 90.55")
    eq(w.rows[1].description,"Fictional café","accent preserved");eq(len(output_all(w,d)),2,"export")
    return "PASS","Legacy EUR QFX imported with intact Windows-1252 accent; EUR 90.55, two rows."
def case_15(w,d):
    w.open_xlsx_import();x=w.pages["xlsx"];yes(x.load_demo(),"XLSX extraction")
    src=x.source.read_bytes();out=d/"extracted.csv";x.export_preview(out);x.continue_button.clicked()
    yes(w.apply_template(ROOT/"examples/synthetic-workbook-mapping.json"),"map extracted")
    w.order.set_active_id("oldest-first");yes(w.preview(),"mapped preview");stat(w,"net_movement","NGN 487.67")
    eq([r.origin_row for r in w.rows],[3,4,5],"worksheet trace");eq(x.source.read_bytes(),src,"workbook unchanged")
    eq(len(output_all(w,d)),3,"export")
    return "PASS","Three XLSX rows become NGN 487.67; worksheet rows 3/4/5 survive. Explicit extraction and mapping required."
def case_16(w,d):
    base=(ROOT/"examples/synthetic-bank.ofx").read_bytes()
    for filename,data in [("multi.ofx",base.replace(b"</BANKMSGSRSV1>",b"<STMTTRNRS/></BANKMSGSRSV1>")),("pending.ofx",base.replace(b"</STMTRS>",b"<BANKTRANLISTP/></STMTRS>"))]:
        p=d/filename;p.write_bytes(data);yes(not load(w,p,"ofx","iso") and not w.can_export_current(),"unsupported source safe refusal")
    a=d/"a.ofx";b=d/"b.ofx";a.write_bytes(base);b.write_bytes(base.replace(b"FICTIONAL-ACCOUNT-DO-NOT-EXPORT",b"OTHER-FICTIONAL-ACCOUNT"))
    sa,sb=[Snapshot.from_ofx(p) for p in (a,b)]
    expect_error(lambda:compare(sa,sb),contains="confirm")
    expect_error(lambda:compare(sa,sb,confirmed=True),contains="metadata differs")
    same=d/"same.ofx";same.write_bytes(base)
    yes(compare(sa,Snapshot.from_ofx(same),confirmed=True).account_scope_status=="source_metadata_agrees","same source account metadata agrees")
    otherbank=d/"otherbank.ofx";otherbank.write_bytes(base.replace(b"DEMO-FI",b"OTHER-FI"))
    expect_error(lambda:compare(sa,Snapshot.from_ofx(otherbank),confirmed=True),contains="metadata differs")
    return "PASS","Multi-statement and pending OFX refused; different account/institution metadata blocked despite explicit confirmation, same metadata allowed. No identity token exported."

def case_17(w,d):
    from pdf_import import extractor_available,extraction_status
    if not extractor_available():return "PARTIAL","Optional isolated PDF unavailable in this environment: "+extraction_status()[1]+". No unsafe fallback."
    # Valid minimal one-page synthetic PDF, not a real bank statement or copyrighted content.
    text=b"BT /F1 12 Tf 30 100 Td (Fictional bank statement: 100.00 credit) Tj ET"
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",f"<< /Length {len(text)} >>\nstream\n".encode()+text+b"\nendstream"]
    buf=bytearray(b"%PDF-1.4\n");offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(buf));buf.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref=len(buf);buf.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for off in offsets[1:]:buf.extend(f"{off:010d} 00000 n \n".encode())
    buf.extend(f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    p=d/"fictional.pdf";p.write_bytes(buf)
    yes(not load(w,p,"split","dmy") and not w.can_export_current(),"PDF not imported as CSV")
    w.open_pdf_import();panel=w.pages["pdf"]
    panel.file.set_filename(str(p));panel.page.set_value(1);yes(panel.read_sync(),"read prose PDF locally")
    yes(not panel.suggest_columns(),"prose not guessed as a table")
    yes(panel.load_demo(),"fictional text-table PDF import");dest=d/"pdf-extracted.csv";panel.export_preview(dest);panel.continue_button.clicked()
    yes(w.apply_template(ROOT/"examples/synthetic-pdf-mapping.json"),"explicit PDF column mapping");yes(w.preview(),"PDF statement review")
    stat(w,"net_movement","NGN 92.66");eq([(r.origin_page,r.origin_row) for r in w.rows],[(1,4),(1,5),(1,6)],"page and line trace")
    from ocr_pdf import available
    if not available():return "PARTIAL","Text-table PDF passed; optional OCR engine unavailable; irregular/prose unsupported."
    w.open_ocr_import();scan=w.pages["ocr"];scan.file.set_filename(str(ROOT/"examples/synthetic-scanned.pdf"));yes(scan.read_sync(),"actual image-only OCR")
    scan.header.set_value(3);scan.last.set_value(6);yes(scan.suggest_columns() and scan.preview(),"scan table preview")
    yes(not scan.save.get_sensitive(),"unreviewed OCR withheld")
    for i in range(3):scan.toggle_row(None,str(i))
    yes(not scan.save.get_sensitive(),"coverage unconfirmed")
    scan.coverage.set_active(True);yes(scan.save.get_sensitive(),"all synthetic rows and coverage reviewed")
    dest=d/"reviewed-scan.csv";scan.export_preview(dest);w.invalidate();scan.continue_to_review()
    yes(w.apply_template(ROOT/"examples/synthetic-ocr-mapping.json") and w.preview(),"OCR mapping")
    stat(w,"net_movement","NGN 92.66");eq([r.origin_method for r in w.rows],["ocr_reviewed"]*3,"OCR provenance")
    dialog=w.coverage_dialog();yes(dialog is not None,"coverage control review")
    try:
        dialog.set_inputs({"row_count":"3","gross_credits":"105.00","gross_debits":"12.34","pdf_pages":"1"})
        yes(dialog.calculate(),"independent fictional source controls")
        eq(dialog.report["status"],"supplied_coverage_controls_agree","coverage controls agree but not a certificate")
    finally:dialog.destroy()
    return "PARTIAL","Readable text tables and a clean image-only English scan import with exact tested amounts, explicit review/provenance gates and independently entered coverage controls. Arbitrary irregular/prose or poor-quality images still require manual handling."

def case_18(w,d):
    b=(ROOT/"examples/synthetic-bank.ofx").read_bytes()
    p=d/"kwd.ofx";p.write_bytes(b.replace(b"<CURDEF>USD",b"<CURDEF>KWD"));yes(load(w,p,"ofx","iso"),"KWD import")
    stat(w,"net_movement","KWD 485.660");eq(w.rows[1].debit,12340,"three decimal minor units")
    eq(len(output_all(w,d)),3,"export")
    bad=d/"jpy.ofx";bad.write_bytes(b.replace(b"<CURDEF>USD",b"<CURDEF>JPY"));yes(not load(w,bad,"ofx","iso"),"fractional JPY refused")
    return "PASS","KWD 485.660 exactly; unsupported fractional JPY rejected rather than rounded."
def case_19(w,d):
    p,orig=note(w,"reviewed","Fictional receipt checked; discrepancy still open")
    eq(p.metrics["reviewed"].get_text(),"1","reviewed count");eq(p.metrics["flagged"].get_text(),"1","flag unchanged")
    w.back_button.clicked();eq(summary_report(w.rows,w.checks),orig,"totals unchanged")
    return "PASS","Reviewed annotation retained; source issue still flagged and USD 865.46 net unchanged."
def case_20(w,d):
    p,_=note(w,text="Fictional follow-up across session");target=d/"private.journal.json";p.save_preview(target)
    another=fresh()
    try:
        yes(another.load_intl_demo(),"fresh session");another.open_journal();q=another.pages["journal"];yes(q.restore_preview(target),"restore")
        eq(q.journal.decision(5).note,"Fictional follow-up across session","restored note")
    finally:another.destroy()
    yes("rows" not in json.loads(target.read_text()),"raw rows excluded")
    return "PASS","Saved journal restored in fresh actual window with exact fingerprint/recipe; notes restored without raw rows."
def case_21(w,d):
    p,_=note(w,text="Fictional USD note");target=d/"usd.journal.json";p.save_preview(target)
    w.back_button.clicked();yes(w.load_eur_demo(),"EUR");w.open_journal();confirm();yes(p.bind_current(),"bind different source")
    old=p.journal;expect_error(lambda:p.restore_preview(target),contains="does not match")
    yes(p.journal is old and old.snapshot.currency=="EUR","prior journal untouched")
    w.back_button.clicked();yes(w.load_intl_demo(),"back to USD");w.open_journal();yes(p.bind_current(),"bind original");yes(p.restore_preview(target),"original restore")
    return "PASS","USD journal refused for EUR snapshot; matching original successfully restored."
def case_22(w,d):
    yes(w.load_intl_demo(),"import");w.nav_flagged();eq(len(w.store),1,"visible flagged")
    eq(len(output_all(w,d)),4,"full export");f=d/"issues.csv";w.export_issues_preview(f)
    eq(len(csvrows(f)),1,"issue export");eq(csvrows(f)[0]["source_row"],"5","trace")
    s=d/"totals.json";w.export_summary_preview(s);eq(json.loads(s.read_text())["net_movement"],"865.46","USD totals")
    return "PASS","One visible issue, four full-export rows, one issue-only row and USD 865.46 totals."
def case_23(w,d):
    p,_=note(w,text="Fictional audit evidence");pack=d/"evidence.zip";manifest=p.export_pack_preview(pack);eq(verify_pack(pack),manifest,"verify")
    bad=d/"changed.zip"
    with zipfile.ZipFile(pack) as z,zipfile.ZipFile(bad,"w") as out:
        for name in z.namelist():
            payload=z.read(name)
            if name=="transactions.csv":payload=bytes([payload[0]^1])+payload[1:]
            out.writestr(name,payload)
    expect_error(lambda:verify_pack(bad),contains="checksum")
    return "PASS","Six-part ZIP verified; modified report rejected. Integrity is not authentication; ZIP unencrypted."
def case_24(w,d):
    p,_=note(w);src=w.source;original=src.read_bytes()
    j=d/"review.journal.json";z=d/"evidence.zip";p.save_preview(j);p.export_pack_preview(z)
    w.back_button.clicked();out=d/"report.csv";w.export_preview(out)
    for path,callback in [(j,lambda:p.save_preview(j)),(z,lambda:p.export_pack_preview(z)),(out,lambda:w.export_preview(out))]:
        before=path.read_bytes();expect_error(callback,FileExistsError);eq(path.read_bytes(),before,"no overwrite");eq(path.stat().st_mode&0o777,0o600,"private mode")
    expect_error(lambda:w.export_preview(src),contains="different");eq(src.read_bytes(),original,"source kept")
    return "PASS","Existing CSV/JSON/ZIP refused and bytes unchanged; new files mode 0600 on Linux."
def case_25(w,d):
    yes(w.load_intl_demo(),"import");w.nav_flagged();select_first(w.view);original=w.row_detail.get_text()
    w.nav_toggle.set_active(False);yes(not w.sidebar.get_visible(),"collapse navigation");w.nav_toggle.set_active(True)
    w.open_wallet_review();w.back_button.clicked();eq(w.row_detail.get_text(),original,"selection retained")
    w.open_xlsx_import();w.back_button.clicked();eq(len(w.store),1,"filter retained")
    eq(w.step_export.get_label(),"04  Export · 4 rows","full count")
    while Gtk.events_pending():Gtk.main_iteration_do(False)
    win=w.get_window();yes(win.get_width()<=1280 and win.get_height()<=800,"fits actual display")
    def choose():
        for dlg in Gtk.Window.list_toplevels():
            if isinstance(dlg,Gtk.Dialog) and dlg.get_visible() and dlg.get_title()=="Find an action":
                entry=next(x for x in dlg.get_content_area().get_children() if isinstance(x,Gtk.SearchEntry))
                entry.set_text("wallet transfers");entry.emit("search-changed");entry.emit("activate")
        return False
    GLib.timeout_add(120,choose);w.command_palette();eq(w.active_page,"wallet","palette navigation")
    w.back_button.clicked();eq(len(output_all(w,d)),4,"export")
    return "PASS","Actual GTK controls fit 1280×800; filtered selection survived navigation, find actions worked; 4 rows exported. Scripted, not human accessibility validation."
def case_26(w,d):
    yes(w.load_eur_demo(),"EUR demo");stat(w,"net_movement","EUR 107.00")
    source=w.source;original=source.read_bytes();template=d/"local.mapping.json"
    save_mapping(w.mapping,read_headers(source,"semicolon"),template)
    yes(str(source) not in template.read_text(),"no source path in mapping")
    w.clear();yes(load(w,source,"custom","dmy",template),"restore template");stat(w,"net_movement","EUR 107.00")
    bad=write(d/"wrong.csv","Wrong;Header\n1;2\n")
    expect_error(lambda:load(w,bad,"custom","dmy",template),contains="input column")
    eq(source.read_bytes(),original,"source unchanged")
    return "PASS","EUR 107.00 reproducible with local template; changed headers rejected."
def case_27(w,d):
    bad=split(d/"bad-date.csv",[["31/02/2027","Fictional supplies","10.00","","DEMO-01"]])
    before=bad.read_bytes();yes(not load(w,bad) and not w.can_export_current(),"invalid date no export")
    double=split(d/"double.csv",[["01/02/2027","Fictional supplies","10.00","5.00","DEMO-02"]])
    yes(not load(w,double),"contradictory split rejected");eq(bad.read_bytes(),before,"unchanged")
    yes(w.load_demo(),"recover valid demo");yes(w.can_export_current(),"export valid result")
    return "PASS","Bad date and double-sided split row refused; valid statement loads afterwards."
def case_28(w,d):
    out=d/"suggest.csv";args=[sys.executable,str(ROOT/"naija.py"),"compare",str(ROOT/"examples/synthetic-suggest-a.csv"),str(ROOT/"examples/synthetic-suggest-b.csv"),str(out),"--a-profile","split","--a-date","dmy","--b-profile","split","--b-date","dmy","--confirm-same-account","--suggest-window","1"]
    a=subprocess.run(args,capture_output=True,text=True,timeout=30);eq(a.returncode,0,"CLI exit")
    rows=csvrows(out);eq(Counter(r["finding"] for r in rows),Counter({"candidate":2,"ambiguous":3,"none":2,"withheld":3}),"findings")
    before=out.read_bytes();b=subprocess.run(args,capture_output=True,text=True,timeout=30);yes(b.returncode!=0,"repeat output refused");eq(out.read_bytes(),before,"no overwrite")
    return "PASS","CLI exit 0, 10 findings with correct status counts; duplicate destination rejected."
def case_29(w,d):
    src=split(d/"privacy.csv",[["01/01/2027","=2+2","","100.00","+DEMO-1"],["02/01/2027","@Fictional","25.00","","00002"]])
    before=src.read_bytes();yes(load(w,src),"preview");stat(w,"net_movement","NGN 75.00")
    out=d/"all.csv";w.export_preview(out);rows=csvrows(out)
    eq(rows[0]["description"],"'=2+2","formula escape");eq(rows[0]["reference"],"'+DEMO-1","reference escape");eq(rows[1]["reference"],"00002","raw leading zero")
    s=d/"summary.json";w.export_summary_preview(s);raw=s.read_text();yes("DEMO-1" not in raw and "Fictional" not in raw,"summary data minimization")
    eq(out.stat().st_mode&0o777,0o600,"private mode");eq(src.read_bytes(),before,"source unchanged")
    return "PASS","NGN 75.00; formula-like text escaped, leading zeros preserved in CSV text, totals omit descriptions/references."
def case_30(w,d):
    start=time.perf_counter();n=10000
    a=split(d/"a.csv",[["01/01/2027","Fictional","1.00","",f"A-{i}"] for i in range(n)])
    b=split(d/"b.csv",[["01/01/2027","Fictional","1.00","",f"B-{i}"] for i in range(n)])
    p=compare_files(w,a,b);yes(p.preview(),"large exact comparison");q=suggest_ui(p,0)
    eq(q.result.counts["ambiguous"],2*n,"all collision findings")
    yes(all(x.count==n and len(x.examples)==3 for x in q.result.results),"bounded examples")
    eq(len(q.store),100,"bounded preview");out=d/"suggestions.csv";q.export_preview(out);eq(len(csvrows(out)),2*n,"full export")
    elapsed=time.perf_counter()-start;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    return "PASS",f"20,000 unresolved records, 100 million possible edges counted, 100 preview rows, 20,000 full findings exported; total simulated workflow {elapsed:.2f}s, peak RSS {rss:.1f} MiB."

def execute(num):
    start=time.perf_counter();w=None
    name,role,goal,mode=CASES[num]
    result={"case":num,"persona":name,"role":role,"goal":goal,"method":mode}
    try:
        with tempfile.TemporaryDirectory(prefix=f"naija-sim-{num:02d}-") as td:
            if num!=28:w=fresh()
            status,observed=globals()[f"case_{num}"](w,Path(td))
            result.update(status=status,observed=observed)
    except Exception as exc:
        result.update(status="FAIL",observed=f"{type(exc).__name__}: {exc}",trace=traceback.format_exc())
    finally:
        if w is not None:w.destroy()
    result["seconds"]=round(time.perf_counter()-start,2)
    return result

def parent(output):
    if output.exists() or output.is_symlink():raise FileExistsError("choose a new simulation results path")
    rows=[]
    for num in CASES:
        try:
            child=subprocess.run([sys.executable,__file__,"--case",str(num)],cwd=ROOT,capture_output=True,text=True,timeout=65)
            flags=[line for line in child.stdout.splitlines() if line.startswith("NAIJA_RESULT ")]
            if not flags:raise RuntimeError(f"child exit {child.returncode}: {child.stderr[-300:]}")
            result=json.loads(flags[-1][13:])
        except Exception as exc:
            name,role,goal,mode=CASES[num];result={"case":num,"persona":name,"role":role,"goal":goal,"method":mode,"status":"FAIL","observed":str(exc),"seconds":None}
        rows.append(result);print(f"{num:02d} {result['status']} {result['persona']}: {result['observed']}",flush=True)
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:f.write(json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
    print("SUMMARY",dict(Counter(row["status"] for row in rows)),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--case",type=int,choices=CASES);p.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.case:print("NAIJA_RESULT "+json.dumps(execute(args.case),ensure_ascii=False),flush=True)
    elif args.output:parent(args.output)
    else:p.error("choose --case or --output")
