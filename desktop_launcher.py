"""Optional user-local desktop menu entry. No download, install scripts or overwrites."""
import argparse,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def safe_path(path):
    raw=str(Path(path).resolve())
    # Standard absolute paths, including spaces and Unicode. Refuse shell-sensitive
    # or desktop field-code characters rather than invent escaping rules.
    if any(ord(c)<32 or ord(c)==127 or c in '\\"\'`$%' for c in raw):raise ValueError("Unusual path characters; launch directly with python3 naija.py gui")
    return raw

def destination():
    xdg=Path(os.environ.get("XDG_DATA_HOME",""))
    base=xdg if xdg.is_absolute() else Path.home()/".local/share"
    return base/"applications"/"naija-statement-toolkit-preview.desktop"

def content(root=ROOT,python=sys.executable):
    root=Path(root).resolve();script=root/"naija.py";icon=root/"assets/naija-mark.svg"
    if not script.is_file() or not icon.is_file():raise ValueError("Select a valid extracted toolkit folder")
    exe=safe_path(python);script=safe_path(script);icon=safe_path(icon)
    return "\n".join(["[Desktop Entry]","Type=Application","Name=Naija Statement Toolkit (Preview)","Comment=Private offline statement review",
                      f'Exec="{exe}" "{script}" gui',f"Icon={icon}","Terminal=false","Categories=Office;Finance;","StartupNotify=true",""])

def install(path=None,root=ROOT,python=sys.executable):
    dest=Path(path or destination());payload=content(root,python)
    if dest.suffix!=".desktop":raise ValueError("Destination must be a .desktop file")
    if dest.exists() or dest.is_symlink():raise FileExistsError("Shortcut already exists; original entry preserved")
    dest.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix=".naija-shortcut-",dir=dest.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:f.write(payload)
        os.chmod(temp,0o644)
        os.link(temp,dest)
    finally:os.unlink(temp)
    return dest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--dry-run",action="store_true");g.add_argument("--install",action="store_true")
    a=p.parse_args(argv)
    try:
        if a.dry_run:print("Would create:",destination());print(content());print("No changes made.")
        else:print("Created user application-menu shortcut:",install())
    except (ValueError,OSError) as exc:p.exit(2,f"Shortcut refused: {exc}\n")
    return 0
if __name__=="__main__":raise SystemExit(main())
