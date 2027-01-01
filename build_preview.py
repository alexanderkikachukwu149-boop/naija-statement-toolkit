"""Private, deterministic synthetic-source preview ZIP builder. No public publishing."""
import argparse,hashlib,os,re,stat,tempfile,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parent
MAX_FILE=20*1024*1024
MAX_TOTAL=64*1024*1024
MAX_FILES=400
CHECKSUMS="SHA256SUMS"

def safe_name(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.\-/]+",name):raise ValueError("Invalid archive entry name")
    path=PurePosixPath(name)
    if path.is_absolute() or str(path)!=name or any(part in {".",".."} or part.startswith(".") for part in path.parts if name not in {".gitignore",".gitattributes"}):raise ValueError("Unsafe archive path")
    if len(path.parts)==1:
        if name not in {".gitignore",".gitattributes","LICENSE"} and not name.endswith((".py",".md",".txt")):raise ValueError("Unexpected root file")
    elif path.parts[0] not in {"assets","docs","examples","tests"}:raise ValueError("Unexpected preview directory")
    if any(part in {"__pycache__",".git"} for part in path.parts):raise ValueError("Cache/history excluded")
    return name

def read_manifest(root=ROOT):
    root=Path(root)
    source=root/"release_manifest.txt"
    if source.is_symlink() or source.stat().st_size>65536:raise ValueError("Invalid preview manifest")
    names=[safe_name(x) for x in source.read_text(encoding="utf-8").splitlines() if x]
    if not 1<=len(names)<=MAX_FILES or names!=sorted(set(names)) or "release_manifest.txt" not in names:
        raise ValueError("Manifest must be sorted, unique, bounded, and include itself")
    return names

def read_source(root,name):
    root=Path(root).resolve();safe_name(name);file=root
    for part in PurePosixPath(name).parts:
        file=file/part
        if file.is_symlink():raise ValueError("Symlinks are not allowed in the private preview")
    if not file.is_file() or file.stat().st_size>MAX_FILE:raise ValueError("Missing or oversized manifest file: "+name)
    with file.open("rb") as f:raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError("Oversized manifest file: "+name)
    return raw

def sha(data):return hashlib.sha256(data).hexdigest()

def zip_entry(z,name,data):
    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3
    info.external_attr=(stat.S_IFREG|0o644)<<16;info.compress_type=zipfile.ZIP_DEFLATED
    z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)

def build_preview(destination,root=ROOT):
    root=Path(root).resolve();dest=Path(destination)
    if dest.suffix.lower()!=".zip":raise ValueError("Choose a new .zip preview destination")
    if dest.exists() or dest.is_symlink():raise FileExistsError("Destination already exists")
    names=read_manifest(root);total=0;checks=[]
    fd,temp=tempfile.mkstemp(prefix=".naija-private-preview-",suffix=".tmp",dir=dest.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(temp,"w") as z:
            for n in names:
                data=read_source(root,n);total+=len(data)
                if total>MAX_TOTAL:raise ValueError("Preview exceeds aggregate size limit")
                zip_entry(z,n,data);checks.append(f"{sha(data)}  {n}")
            zip_entry(z,CHECKSUMS,("\n".join(checks)+"\n").encode("utf-8"))
        verify_preview(temp,root=root,compare_source=True)
        os.link(temp,dest)  # Atomic exclusive creation; never follows/overwrites existing path.
    finally:os.unlink(temp)
    return dest

def verify_preview(path,root=ROOT,compare_source=False):
    names=read_manifest(root);expected=set(names)|{CHECKSUMS}
    if not Path(path).is_file() or Path(path).stat().st_size>MAX_TOTAL:raise ValueError("Preview archive missing or too large")
    try:
        with zipfile.ZipFile(path) as z:
            infos=z.infolist();entries=[i.filename for i in infos]
            if len(infos)!=len(expected) or set(entries)!=expected:raise ValueError("Unexpected, duplicate or missing archive entries")
            total=0
            for i in infos:
                if i.filename!=CHECKSUMS:safe_name(i.filename)
                mode=(i.external_attr>>16)&0o170000
                if i.is_dir() or mode!=stat.S_IFREG or i.flag_bits&1 or i.file_size>MAX_FILE:raise ValueError("Unexpected entry type, encryption or size")
                total+=i.file_size
            if total>MAX_TOTAL:raise ValueError("Oversized decompressed preview")
            with z.open(CHECKSUMS) as f:raw=f.read(65537)
            if len(raw)>65536:raise ValueError("Oversized checksum list")
            hashes={}
            for line in raw.decode("utf-8").splitlines():
                digest,sep,name=line.partition("  ")
                if not sep or not re.fullmatch(r"[0-9a-f]{64}",digest) or name not in names or name in hashes:raise ValueError("Malformed checksum manifest")
                hashes[name]=digest
            if set(hashes)!=set(names):raise ValueError("Incomplete checksum list")
            for name in names:
                with z.open(name) as f:data=f.read(MAX_FILE+1)
                if len(data)>MAX_FILE or sha(data)!=hashes[name]:raise ValueError("Checksum mismatch: "+name)
                if compare_source and data!=read_source(root,name):raise ValueError("Archive differs from current manifest source: "+name)
    except (zipfile.BadZipFile,RuntimeError,UnicodeError,NotImplementedError) as exc:raise ValueError("Invalid private preview ZIP") from exc
    return {"files":len(names),"archive_sha256":sha(Path(path).read_bytes()),"source_compared":bool(compare_source)}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True);group.add_argument("--output",type=Path);group.add_argument("--verify",type=Path)
    p.add_argument("--compare-source",action="store_true",help="Additionally compare ZIP bytes to the current local manifest files")
    a=p.parse_args(argv)
    try:
        if a.output:build_preview(a.output);path=a.output;compare=True
        else:path=a.verify;compare=a.compare_source
        result=verify_preview(path,compare_source=compare)
        print(f"Verified private preview: {result['files']} source files; SHA-256 {result['archive_sha256']}")
        print("Checksum consistency is not publisher authenticity. Private preview only; no publication.")
    except (ValueError,OSError) as exc:p.exit(2,f"Preview refused: {exc}\n")
    return 0
if __name__=="__main__":raise SystemExit(main())
