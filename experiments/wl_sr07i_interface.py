"""SR07I: native Python interface preflight; no project or solve."""
import hashlib, importlib.metadata as im, json, pathlib, shutil, subprocess, sys, tempfile, time, zipfile
D=pathlib.Path(sys.argv[1]).resolve(); D.mkdir(parents=True,exist_ok=True)
PIN="0e3686133a3b63e70166e9935cd64d92b5ef058ca6169dcf590132f14f62c343"
NAME="ogs-6.5.6-cp313-cp313-manylinux_2_28_x86_64.whl"
parents=[D.parent/"WL_SR_07P",D.parent/"WL_SR_07PR"]
r={"solves":0,"physical_steps":0,"paid_cost":0,"checks":{},"doc":"https://www.opengeosys.org/6.5.6/docs/devguide/advanced/python-wheel/"}
c=r["checks"]; start=time.monotonic()
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(name,args,timeout=75):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout)
    (D/(name+".log")).write_text(p.stdout)
    r[name+"_rc"]=p.returncode
    return p.returncode,p.stdout
def rehash(phase):
    for p in parents:
        rc,_=run(phase+"-"+p.name,["sha256sum","-c",str(p/"manifest.sha256")])
        c[phase+"_"+p.name]=rc==0
try:
    rehash("before")
    assert all(c.values())
    with tempfile.TemporaryDirectory() as t:
        w=pathlib.Path(t)/NAME
        rc,_=run("download",[sys.executable,"-m","pip","download","--no-deps","--only-binary=:all:","--index-url","https://pypi.org/simple","--dest",t,"ogs==6.5.6"])
        c["same_wheel"]=rc==0 and w.is_file() and sha(w)==PIN
        assert c["same_wheel"]
        with zipfile.ZipFile(w) as z:
            license=z.read("ogs-6.5.6.dist-info/licenses/LICENSE.txt")
            (D/"LICENSE.txt").write_bytes(license)
            c["same_license"]=license==(parents[0]/"license-0.txt").read_bytes()
        rc,_=run("install",[sys.executable,"-m","pip","install","--no-deps","--no-index",str(w)])
        c["install"]=rc==0
        assert c["install"]
        d=im.distribution("ogs")
        c["version"]=d.version=="6.5.6"
        r["requires_dist"]=d.requires
        files={str(f):pathlib.Path(d.locate_file(f)).resolve() for f in d.files or []}
        wrapper=files["ogs/_internal/provide_ogs_cli_tools_via_wheel.py"]
        simfiles=[p for n,p in files.items() if n in ("ogs/simulator.py","ogs/simulator/__init__.py","ogs/__init__.py")]
        ext=[p for n,p in files.items() if n.startswith("ogs/OGSSimulator.") and n.endswith(".so")]
        hm=[p for n,p in files.items() if n=="lib64/libHydroMechanics.so"]
        c["native_members"]=len(ext)==len(hm)==1 and all(p.open("rb").read(4)==b"\x7fELF" for p in ext+hm)
        assert c["native_members"]
        for i,p in enumerate([wrapper]+simfiles):
            (D/("source-"+str(i)+".txt")).write_text(str(p)+"\n"+p.read_text())
        r["source_paths"]=[str(p) for p in [wrapper]+simfiles]
        r["native_hashes"]={str(p):sha(p) for p in ext+hm}
        for name,p in [("simulator",ext[0]),("hydromechanics",hm[0])]:
            rc,l=run("ldd-"+name,["ldd",str(p)])
            c["ldd_"+name]=rc==0 and "not found" not in l
        probe="""import importlib, inspect, json, sys
import ogs.simulator as sim
import ogs.OGSSimulator as native
import ogs._internal.provide_ogs_cli_tools_via_wheel as wrapper
print(json.dumps({"native":native.__file__,"simulator":getattr(sim,"__file__",None),"wrapper":wrapper.__file__,"wrapper_ogs":inspect.getsource(wrapper.ogs),"initialize_module":getattr(sim.initialize,"__module__",None),"same_initialize":sim.initialize is getattr(native,"initialize",None),"wrapper_globals":{k:getattr(v,"__name__",None) for k,v in wrapper.__dict__.items() if getattr(v,"__name__",None) in ("ogs.simulator","ogs.OGSSimulator")}}))"""
        rc,out=run("import-probe",[sys.executable,"-c",probe])
        c["import"]=rc==0
        if rc==0:
            p=json.loads(out.strip().splitlines()[-1]);r["probe"]=p
            c["native_identity"]=pathlib.Path(p["native"]).resolve()==ext[0] and (p["same_initialize"] or p["initialize_module"]=="ogs.OGSSimulator")
            # Wrapper source and globals are retained for coordinator verification, rather than assuming a specific alias.
            c["wrapper_source_retained"]=bool(p["wrapper_ogs"]) and pathlib.Path(p["wrapper"]).resolve()==wrapper
        exe=shutil.which("ogs")
        rc,v=run("launcher-version",[exe,"--version"])
        c["launcher_version"]=rc==0 and "ogs  version: 6.5.6" in v
        rc,v=run("launcher-help",[exe,"--help"])
        c["launcher_help"]=rc==0 and "project-file" in v
        rc,v=run("native-help",[sys.executable,"-c",'import ogs.simulator as sim; sim.initialize(["","--help"])'])
        c["native_help"]=rc==0 and "project-file" in v and "6.5.6" in v
        run("pip-freeze",[sys.executable,"-m","pip","freeze"])
except Exception as e:r["error"]=repr(e)
finally:
    try: rehash("after")
    except Exception as e:r["rehash_error"]=repr(e)
    r["wall_s"]=time.monotonic()-start
    r["limits"]="No project supplied, no solves; source chain requires coordinator inspection. No physical output, restart, or full dependency stack validated."
    (D/"interface.json").write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
sys.exit(0 if c and all(c.values()) and "error" not in r and "rehash_error" not in r else 1)
