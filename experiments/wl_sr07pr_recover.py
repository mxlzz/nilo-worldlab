"""SR07PR: recover only missing ELF identification/ldd gate, no solves."""
import hashlib, importlib.metadata as im, json, os, pathlib, shutil, subprocess, sys, time, zipfile
D=pathlib.Path(sys.argv[1]).resolve(); D.mkdir(parents=True,exist_ok=True)
P=D.parent/"WL_SR_07P"
PIN="0e3686133a3b63e70166e9935cd64d92b5ef058ca6169dcf590132f14f62c343"
NAME="ogs-6.5.6-cp313-cp313-manylinux_2_28_x86_64.whl"
r={"solves":0,"physical_steps":0,"paid_cost":0,"checks":{}}
c=r["checks"]; start=time.monotonic()
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(name,args,timeout=75):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout)
    (D/(name+".log")).write_text(p.stdout)
    return p.returncode,p.stdout
try:
    prev=json.loads((P/"preflight.json").read_text())
    c["parent_only_ldd_failed"]=[k for k,v in prev["checks"].items() if not v]==["ldd"]
    rc,_=run("parent-rehash",["sha256sum","-c",str(P/"manifest.sha256")])
    c["parent_rehash"]=rc==0
    assert all(c.values())
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        w=pathlib.Path(t)/NAME
        rc,_=run("download",[sys.executable,"-m","pip","download","--no-deps","--only-binary=:all:","--index-url","https://pypi.org/simple","--dest",t,"ogs==6.5.6"])
        c["same_wheel"]=rc==0 and w.is_file() and sha(w)==PIN
        assert c["same_wheel"]
        rc,_=run("install",[sys.executable,"-m","pip","install","--no-deps","--no-index",str(w)])
        c["install"]=rc==0
        assert c["install"]
        d=im.distribution("ogs")
        c["version"]=d.version=="6.5.6"
        r["entry_points"]=[str(x) for x in d.entry_points]
        launcher=pathlib.Path(shutil.which("ogs"))
        r["launcher"]=str(launcher)
        (D/"launcher.txt").write_bytes(launcher.read_bytes()[:16000])
        elfs=[]
        for f in d.files or []:
            p=pathlib.Path(d.locate_file(f))
            if not p.is_file():continue
            with p.open("rb") as s:
                b=s.read(20)
            if b[:4]==b"\x7fELF":
                elfs.append((str(f),p))
        r["elf_members"]=[n for n,p in elfs]
        # Identify actual CLI by executable ELF name containing ogs, excluding shared libraries.
        candidates=[(n,p) for n,p in elfs if os.access(p,os.X_OK) and "ogs" in p.name.lower() and ".so" not in p.name.lower()]
        r["candidate_names"]=[n for n,p in candidates]
        # Verify CLI identity with --version only; never invoke a project.
        identified=[]
        for i,(n,p) in enumerate(candidates):
            rc,v=run("candidate-"+str(i)+"-version",[str(p),"--version"],15)
            if rc==0 and "ogs  version: 6.5.6" in v:identified.append((n,p))
        c["unique_cli"]=len(identified)==1
        if not c["unique_cli"]:raise RuntimeError("CLI identity ambiguous")
        n,p=identified[0]
        r["binary_member"]=n;r["binary_sha256"]=sha(p)
        rc,l=run("ldd",["ldd",str(p)])
        c["ldd"]=rc==0 and "not found" not in l
        rc,v=run("launcher-version",[str(launcher),"--version"])
        c["launcher_version"]=rc==0 and "ogs  version: 6.5.6" in v
        rc,v=run("launcher-help",[str(launcher),"--help"])
        c["launcher_help"]=rc==0 and "project-file" in v
    rc,_=run("parent-rehash-after",["sha256sum","-c",str(P/"manifest.sha256")])
    c["parent_unchanged"]=rc==0
except Exception as e:r["error"]=repr(e)
finally:
    r["wall_s"]=time.monotonic()-start
    r["limits"]="No project, no solve. Only executable discovery/ldd recovery; no physical output or restart verification."
    (D/"recovery.json").write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
sys.exit(0 if c and all(c.values()) and "error" not in r else 1)
