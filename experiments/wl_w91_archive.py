"""Lossless incremental W9.1 row archive; independent of physical state."""
import hashlib, json, os, pathlib, re, shutil, zipfile
CAP=700_000_000
RESERVE=20_000_000
ROW=re.compile(r"row[0-9]{4}\.json$")
def req(ok,msg):
    if not ok:raise ValueError(msg)
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def atomic_json(p,x):
    t=p.with_suffix(p.suffix+".tmp")
    t.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
    os.replace(t,p)
def size(root):return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
def budget(root):
    req(size(root)<=CAP-RESERVE,"retention reserve STOP")
    req(shutil.disk_usage(root).free>=1_000_000_000,"disk reserve STOP")
def raw(folder):return sorted(p for p in folder.glob("row*.json") if ROW.fullmatch(p.name))
def index_path(z):return z.with_suffix(".index.json")
def verify(z,extract=None):
    req(z.stat().st_size<100_000_000,"Git object limit")
    with zipfile.ZipFile(z) as f:
        names=f.namelist()
        req(0<len(names)<=120 and len(set(names))==len(names) and all(ROW.fullmatch(n) for n in names),"archive members")
        req(f.testzip() is None,"ZIP CRC")
        dig={}
        for n in names:
            b=f.read(n);dig[n]=sha_bytes(b)
            if extract is not None:
                target=extract/n;req(not target.exists(),"duplicate extracted row");target.write_bytes(b)
    return {"sha256":sha(z),"bytes":z.stat().st_size,"members":dig}
def reconcile(folder):
    # A crash may leave the verified ZIP and the original raw rows.
    for z in sorted(folder.glob("rows-*.zip")):
        ip=index_path(z)
        if not ip.exists():
            ix=verify(z);atomic_json(ip,ix)
        else:ix=json.loads(ip.read_text())
        present=[folder/n for n in ix["members"] if (folder/n).exists()]
        if present:
            req(verify(z)==ix,"archive recovery digest")
            for p in present:req(sha(p)==ix["members"][p.name],"raw recovery mismatch")
            for p in present:p.unlink()
    for t in folder.glob("rows-*.zip.tmp"):
        # Only a disposable incomplete compressed copy; originals are retained until verification.
        t.unlink()
def pack(folder,flush=False):
    reconcile(folder)
    while True:
        fs=raw(folder)
        if not fs or (len(fs)<120 and not flush):break
        group=fs[:120];z=folder/f"rows-{group[0].stem[3:]}-{group[-1].stem[3:]}.zip";tmp=z.with_suffix(".zip.tmp")
        req(not z.exists(),"duplicate archive")
        expected={p.name:sha(p) for p in group}
        with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as f:
            for p in group:f.write(p,p.name)
        ix=verify(tmp);req(ix["members"]==expected,"archive bytes")
        os.replace(tmp,z);atomic_json(index_path(z),ix)
        for p in group:p.unlink()
def manifest(folder,extract=None):
    pack(folder,True);ix={};seen=set()
    for z in sorted(folder.glob("rows-*.zip")):
        found=verify(z,extract)
        req(found==json.loads(index_path(z).read_text()),"index mismatch")
        req(not (seen & set(found["members"])),"duplicate row")
        seen.update(found["members"]);ix[z.name]=found
    atomic_json(folder/"row-index.json",ix)
    return {n:h for v in ix.values() for n,h in v["members"].items()}
def install(cli,root,folder):
    d,m=cli.d,cli.m
    original_write=d.write;original_advance=m.advance
    def write(path,value):
        original_write(path,value)
        if pathlib.Path(path).parent==folder and ROW.fullmatch(pathlib.Path(path).name):
            if len(raw(folder))>=120:pack(folder)
    def advance(*args,**kwargs):
        budget(root)
        return original_advance(*args,**kwargs)
    d.write=write;m.advance=advance
