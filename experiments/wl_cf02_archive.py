"""Durable incremental lossless retention; no solver imports."""
import io,json,os,pathlib,re,sys,zipfile
from wl_sr09c_retention import encode,decode,sha,req
def atomic(path,b):
    path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("wb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save(p,x):atomic(p,(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def read(p):return json.loads(p.read_text())
def index(out):
    p=out/"packed/index.json"
    return read(p) if p.exists() else {"version":1,"chunks":{}}
def unpack(b,codec):
    if codec=="dedup_npy":return decode(b)
    req(codec=="zip","codec")
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        req(z.testzip() is None and len(z.namelist())==len(set(z.namelist())),"ZIP integrity")
        return {n:z.read(n) for n in z.namelist()}
def verify(out):
    idx=index(out);req(idx["version"]==1,"index version");allfiles={}
    for name,r in idx["chunks"].items():
        b=(out/"packed"/name).read_bytes()
        req(len(b)==r["bytes"] and sha(b)==r["sha256"],"chunk hash "+name)
        files=unpack(b,r["codec"])
        req(set(files)==set(r["members"]),"members")
        for n,v in files.items():
            req(n not in allfiles and len(v)==r["members"][n]["bytes"] and sha(v)==r["members"][n]["sha256"],"member "+n)
            allfiles[n]=v
    return allfiles
def pack_pending(out,label,interrupt=None):
    folder=out/label;idx=index(out);known={n for r in idx["chunks"].values() for n in r["members"]}
    groups={}
    for p in sorted(folder.iterdir()):
        match=re.fullmatch(r"(row|capture|scalars|failure|error)(\d{3})\.(json|npz|log)",p.name)
        if p.is_file() and match:
            n=str(p.relative_to(out))
            if n not in known:groups.setdefault((int(match.group(2))-1)//10,[]).append(p)
    for group,paths in sorted(groups.items()):
        files={str(p.relative_to(out)):p.read_bytes() for p in paths}
        fallback=None
        try:
            b,_=encode(files,True);codec="dedup_npy";req(decode(b)==files,"roundtrip")
        except Exception as e:
            fallback=repr(e);buf=io.BytesIO()
            with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
                for n,v in files.items():z.writestr(n,v)
            b=buf.getvalue();codec="zip";req(unpack(b,codec)==files,"fallback roundtrip")
        req(len(b)<95_000_000,"chunk too large")
        name=f"{label}-{group:02d}-{sha(b)}."+("xz" if codec=="dedup_npy" else "zip")
        atomic(out/"packed"/name,b)
        if interrupt=="before_index":raise RuntimeError("fixture interrupted before index")
        idx["chunks"][name]={"codec":codec,"bytes":len(b),"sha256":sha(b),"fallback":fallback,"members":{n:{"bytes":len(v),"sha256":sha(v)} for n,v in files.items()}}
        save(out/"packed/index.json",idx)
        if interrupt=="after_index":raise RuntimeError("fixture interrupted after index")
    # Never delete spool here: it is needed for recovery and audit.
def restore(out,dest):
    files=verify(out)
    for n,v in files.items():
        p=pathlib.PurePosixPath(n);req(not p.is_absolute() and ".." not in p.parts,"path")
        atomic(dest/n,v)
    # Metadata comes from durable spool; caller archives it separately.
    return len(files)
if __name__=="__main__":
    out=pathlib.Path(sys.argv[2])
    if sys.argv[1]=="recover":
        for label in ("live","no_external","observed","replay"):
            if (out/label).is_dir():pack_pending(out,label)
        print(json.dumps({"members":len(verify(out))}))
    elif sys.argv[1]=="restore":print(json.dumps({"members":restore(out,pathlib.Path(sys.argv[3]))}))
    else:raise ValueError("command")
