"""SR07P: provider preflight only; never supply a project to ogs."""
import hashlib, json, pathlib, subprocess, sys, zipfile, email, urllib.request, re, os, platform, time
from html import unescape
D=pathlib.Path(sys.argv[1]).resolve()
D.mkdir(parents=True,exist_ok=True)
W=D.parent.parent.parent / ".sr07p-wheel"
W.mkdir(exist_ok=True)
PIN="0e3686133a3b63e70166e9935cd64d92b5ef058ca6169dcf590132f14f62c343"
NAME="ogs-6.5.6-cp313-cp313-manylinux_2_28_x86_64.whl"
checks={}
info={"solves":0,"physical_steps":0,"paid_cost":0,"pin":PIN,"python":sys.version,"platform":platform.platform(),"checks":checks}
start=time.monotonic()
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def cmd(name,args,timeout=50):
    p=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout,env={**os.environ,"OMP_NUM_THREADS":"1"})
    (D/(name+".log")).write_text(p.stdout)
    info[name+"_rc"]=p.returncode
    return p.returncode,p.stdout
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"WorldLab-SR07P/1.0"}),timeout=20) as r:
        return r.read(4_000_000)
try:
    pypi=json.loads(get("https://pypi.org/pypi/ogs/6.5.6/json"))
    entry=next(x for x in pypi["urls"] if x["filename"]==NAME)
    info["pypi_wheel"]={k:entry[k] for k in ("filename","digests","size","url","upload_time_iso_8601")}
    checks["pypi_pin"]=entry["digests"]["sha256"]==PIN
    if not checks["pypi_pin"]: raise RuntimeError("PyPI pin mismatch")
    rc,_=cmd("download",[sys.executable,"-m","pip","download","--no-deps","--only-binary=:all:","--index-url","https://pypi.org/simple","--dest",str(W),"ogs==6.5.6"],90)
    wheel=W/NAME
    checks["download"]=rc==0 and wheel.is_file()
    if not checks["download"]: raise RuntimeError("wheel unavailable")
    checks["wheel_hash"]=sha(wheel)==PIN
    info["wheel_bytes"]=wheel.stat().st_size
    if not checks["wheel_hash"]: raise RuntimeError("wheel hash mismatch")
    with zipfile.ZipFile(wheel) as z:
        names=z.namelist()
        meta=next(n for n in names if n.endswith(".dist-info/METADATA"))
        raw=z.read(meta)
        (D/"METADATA.txt").write_bytes(raw)
        m=email.message_from_bytes(raw)
        info["requires_dist"]=m.get_all("Requires-Dist",[])
        info["metadata_license"]=m.get("License")
        licenses=[n for n in names if ".dist-info/" in n and ("license" in n.lower() or "notice" in n.lower()) and not n.endswith("/")]
        info["license_files"]=licenses
        for i,n in enumerate(licenses):
            (D/("license-"+str(i)+".txt")).write_bytes(z.read(n))
        texts=[z.read(n).decode("utf-8",errors="replace").lower() for n in licenses]
        checks["license_exact"]=any("redistribution and use in source and binary forms" in t and "neither the name" in t for t in texts)
        checks["version_metadata"]=m.get("Version")=="6.5.6"
        info["wheel_members"]=len(names)
        info["binary_candidates"]=[n for n in names if n.rsplit("/",1)[-1]=="ogs"]
    if not checks["license_exact"] or not checks["version_metadata"]: raise RuntimeError("wheel license/version not verified")
    rc,_=cmd("install",[sys.executable,"-m","pip","install","--no-deps","--no-index",str(wheel)],60)
    checks["install_no_deps"]=rc==0
    if rc: raise RuntimeError("wheel install failed")
    import sysconfig
    import shutil
    exe=shutil.which("ogs")
    info["cli"]=exe
    if exe:
        rc,v=cmd("ogs-version",[exe,"--version"])
        checks["cli_version"]=rc==0 and "6.5.6" in v
        rc,h=cmd("ogs-help",[exe,"--help"])
        checks["cli_help"]=rc==0 and len(h)>50
    else:
        checks["cli_version"]=checks["cli_help"]=False
    candidates=[pathlib.Path(sysconfig.get_paths()["purelib"])/n for n in info["binary_candidates"]]
    candidates=[p for p in candidates if p.is_file() and p.open("rb").read(4)==b"\x7fELF"]
    info["elf_candidates"]=[str(p) for p in candidates]
    if candidates:
        rc,l=cmd("ldd",["ldd",str(candidates[0])])
        checks["ldd"]=rc==0 and "not found" not in l
    else: checks["ldd"]=False
    cmd("pip-freeze",[sys.executable,"-m","pip","freeze"])
    cmd("glibc",["ldd","--version"])
    sources={
      "hm_fem":("https://doxygen.opengeosys.org/6.5.6/de/dd2/HydroMechanicsFEM-impl_8h_source.html",["storage","pressure"]),
      "hm_process":("https://doxygen.opengeosys.org/6.5.6/d5/d3b/classProcessLib_1_1HydroMechanics_1_1HydroMechanicsProcess.html",["MassFlowRate","NodalForces"]),
      "hm_project":("https://doxygen.opengeosys.org/6.5.6/d7/df1/ogs_ctest_prj__HydroMechanics__StaggeredScheme__ConsolidationBenchmark__consolidation_benchmark__prj.html",["HYDRO_MECHANICS","pressure","displacement","output"]),
      "restart":("https://discourse.opengeosys.org/t/pausing-the-simulation-and-change-the-project-file-while-running/1683",["MeshNode"]),
    }
    info["sources"]={}
    for name,(url,terms) in sources.items():
        try:
            b=get(url); t=unescape(re.sub(r"<[^>]+>"," ",b.decode("utf-8",errors="replace")))
            found={q:q.lower() in t.lower() for q in terms}
            info["sources"][name]={"url":url,"sha256":hashlib.sha256(b).hexdigest(),"bytes":len(b),"terms":found}
            checks["source_"+name]=all(found.values())
        except Exception as e:
            info["sources"][name]={"url":url,"error":repr(e)}
            checks["source_"+name]=False
    info["limitations"]="No project invocation, no solver, no proof of native residual signs/units, output export or HM restart. Source keyword checks are accessibility checks only. ASCII VTU stdlib XML planned; no reader dependency installed. Inspect actual evidence before declaring provider viable."
except Exception as e:
    info["error"]=repr(e)
finally:
    info["wall_s"]=time.monotonic()-start
    import resource
    info["rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (D/"preflight.json").write_text(json.dumps(info,indent=2)+"\n")
    print(json.dumps(info,indent=2))
sys.exit(0 if checks and all(checks.values()) and "error" not in info else 1)
