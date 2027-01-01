"""Shared low-cost GTK visual identity for Naija Statement Toolkit."""
from pathlib import Path
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk,Gdk

ROOT=Path(__file__).resolve().parent
ICON=ROOT/"assets"/"naija-mark.svg"
_theme_provider=None
CSS=b"""
.naija-shell { background: #f5f6f2; color: #18342d; }
.naija-workflow { background: #edf1eb; border: 1px solid #d3ddd2; border-radius: 8px; padding: 4px; }
.naija-workflow button { padding: 5px 8px; }
.naija-workflow button.naija-step-active { background-image: none; background-color: #d1e6d8; border-color: #78a690; color: #164e38; font-weight: bold; }

.naija-header { background-image: none; background-color: #112e28; color: #f3f7f2; border-bottom: 1px solid #365347; }
.naija-header label { color: #f3f7f2; }
.naija-header .naija-secondary { background-image: none; background-color: #24564a; border-color: #4b806d; color: #ffffff; }
.naija-header button.titlebutton { color: #ffffff; }
.naija-sidebar { background: #112e28; color: #edf5ec; padding: 17px 11px; border-right: 1px solid #365347; }
.naija-sidebar label { color: #dce8dd; }
.naija-brand { color: #ffffff; font-weight: bold; font-size: 16px; }
.naija-sidebar .naija-brand { color: #ffffff; }
.naija-sidebar .naija-rail-caption { color: #a8c3b3; font-size: 10px; font-weight: bold; }
.naija-sidebar .naija-rail-button { background-image: none; background-color: transparent; border: 1px solid transparent; box-shadow: none; color: #dce8dd; border-radius: 7px; padding: 8px 9px; font-size: 12px; }
.naija-sidebar .naija-rail-button:hover { background-color: #24564a; color: #ffffff; }
.naija-sidebar .naija-rail-active { background-color: #2d6553; border-color: #4b806d; border-left: 3px solid #e4b565; color: #ffffff; font-weight: bold; }
.naija-sidebar .naija-rail-active label { color: #ffffff; }
.naija-sidebar .naija-rail-foot { color: #b8d0c3; font-size: 10px; }
.naija-eyebrow { color: #497062; font-size: 10px; font-weight: bold; }
.naija-title { color: #153b30; font-size: 27px; font-weight: bold; }
.naija-subtitle, .naija-muted { color: #39574a; font-size: 12px; }
.naija-chip { background: #e4efe5; color: #255c46; border: 1px solid #c9dbcc; border-radius: 12px; padding: 4px 10px; font-weight: bold; font-size: 10px; }
.naija-panel { background: #ffffff; border: 1px solid #d6dfd5; border-radius: 9px; padding: 9px; }
.naija-section-title { color: #214537; font-size: 14px; font-weight: bold; }
.naija-card { background: #ffffff; border: 1px solid #d4e0d6; border-radius: 10px; padding: 10px 13px; }
.naija-card-label { color: #4b665a; font-size: 11px; font-weight: bold; }
.naija-card-value { color: #173f31; font-weight: bold; font-size: 21px; }
 .naija-card-note { color: #50685c; font-size: 10px; }
.naija-card.naija-compact { padding: 7px 10px; border-radius: 8px; }
.naija-compact .naija-card-value { font-size: 18px; }
.naija-compact .naija-card-label { font-size: 10px; }
.naija-subtabs button { background-image: none; background-color: #eef2ec; border: 1px solid #cbd8cd; color: #294f3d; padding: 6px 12px; box-shadow: none; }
.naija-subtabs button:checked { background-color: #d1e6d8; border-color: #78a690; color: #164e38; font-weight: bold; }
.naija-subtabs button:hover { background-color: #e0eee3; }
.naija-net-card { background: #174c3d; border-color: #174c3d; }
.naija-net-card .naija-card-value { color: #ffffff; }
.naija-net-card .naija-card-label, .naija-net-card .naija-card-note { color: #d2e7d8; }
.naija-review-card { background: #fff4df; border-color: #e4c688; }
.naija-review-card .naija-card-value { color: #714a16; }
.naija-review-card .naija-card-label, .naija-review-card .naija-card-note { color: #755b31; }
.naija-primary { background-image: none; background-color: #17664c; color: #ffffff; border-color: #17664c; font-weight: bold; border-radius: 6px; padding: 7px 11px; }
.naija-primary label { color: #ffffff; }
.naija-primary:hover { background-color: #24805f; }
.naija-primary:disabled { background-color: #b9c5bd; border-color: #b9c5bd; color: #f7f7f7; }
.naija-secondary { background-image: none; background-color: #ffffff; border: 1px solid #cbd8cd; border-radius: 6px; padding: 7px 9px; color: #234f3e; }
.naija-secondary:hover { background-color: #e9f3eb; }
.naija-secondary:disabled { color: #72867b; background-color: #f3f6f3; }
.naija-secondary:disabled label { color: #72867b; }
.naija-table.view { background-color: #ffffff; color: #203b31; }
.naija-table.view:selected { background-color: #d5e9dc; color: #153b30; }
.naija-table header button { background-image: none; background-color: #e9eee8; color: #244c3c; font-weight: bold; border-color: #d6e0d6; padding: 7px 5px; }
.naija-inspector { background: #eef3ed; border: 1px solid #d6e1d4; border-radius: 7px; padding: 8px 10px; }
.naija-inspector label { color: #24483b; }
.naija-empty { background: #ffffff; border: 1px solid #d6dfd5; border-radius: 10px; padding: 18px; }
 .naija-empty-title { color: #153b30; font-size: 22px; font-weight: bold; }
.naija-welcome-kicker { color: #517465; font-size: 11px; font-weight: bold; letter-spacing: 1px; }
.naija-welcome-step { background: #edf3ee; border: 1px solid #d4e0d7; border-radius: 8px; padding: 9px 14px; }
.naija-welcome-step-label { color: #234c3d; font-weight: bold; font-size: 12px; }
.naija-notice { background: #eaf1ed; border: 1px solid #d1dfd6; border-radius: 7px; padding: 5px 9px; color: #29483d; }
.naija-notice-warning { background: #fff3dd; border-color: #e4c688; color: #765019; }
.naija-export-heading { color: #254b3c; font-size: 11px; font-weight: bold; }
.naija-primary:focus, .naija-secondary:focus, .naija-sidebar .naija-rail-button:focus { outline: 2px solid #d4a451; outline-offset: 1px; }

"""

def styled(widget,*classes):
    for name in classes:widget.get_style_context().add_class(name)
    return widget

def label(text="",*classes,wrap=False):
    obj=Gtk.Label(label=text);obj.set_xalign(0)
    if wrap:obj.set_line_wrap(True)
    return styled(obj,*classes)

def apply_theme(window):
    global _theme_provider
    screen=Gdk.Screen.get_default()
    if screen is not None and _theme_provider is None:
        _theme_provider=Gtk.CssProvider();_theme_provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(screen,_theme_provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    styled(window,"naija-shell")
    if ICON.is_file():
        try:window.set_icon_from_file(str(ICON))
        except Exception:pass

def primary_button(text,callback=None):
    obj=styled(Gtk.Button(label=text),"naija-primary")
    if callback:obj.connect("clicked",callback)
    return obj

def secondary_button(text,callback=None):
    obj=styled(Gtk.Button(label=text),"naija-secondary")
    if callback:obj.connect("clicked",callback)
    return obj

def header_bar(title,subtitle):
    bar=styled(Gtk.HeaderBar(),"naija-header")
    bar.set_show_close_button(True);bar.set_title(title);bar.set_subtitle(subtitle)
    return bar

def rail_button(text,icon,callback,active=False):
    obj=styled(Gtk.Button(),"naija-rail-button");obj.get_accessible().set_name(text)
    if active:styled(obj,"naija-rail-active")
    group=Gtk.Box(spacing=9)
    group.pack_start(Gtk.Image.new_from_icon_name(icon,Gtk.IconSize.MENU),False,False,0)
    group.pack_start(label(text),True,True,0)
    obj.add(group);obj.connect("clicked",callback)
    return obj


def metric_cards(specs,compact=False):
    strip=Gtk.Box(spacing=9,homogeneous=True)
    values={}
    for key,caption,note,variant in specs:
        card=styled(Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=3),"naija-card")
        if variant:styled(card,variant)
        if compact:styled(card,"naija-compact")
        card.pack_start(label(caption,"naija-card-label"),False,False,0)
        value=label("—","naija-card-value");value.set_selectable(True)
        card.pack_start(value,False,False,0);card.pack_start(label(note,"naija-card-note",wrap=True),False,False,0)
        strip.pack_start(card,True,True,0);values[key]=value
    return strip,values

def focused_hero(title,subtitle,eyebrow):
    hero=Gtk.Box(spacing=12)
    words=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=2)
    words.pack_start(label(eyebrow,"naija-eyebrow"),False,False,0)
    words.pack_start(label(title,"naija-title"),False,False,0)
    words.pack_start(label(subtitle,"naija-subtitle",wrap=True),False,False,0)
    hero.pack_start(words,True,True,0)
    chip=label("●  OFFLINE","naija-chip");chip.set_valign(Gtk.Align.START);hero.pack_end(chip,False,False,0)
    return hero
