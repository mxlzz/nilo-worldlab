"""W6.4 grouped G0/G1/G2 with durable prefix retention."""
import traceback
from wl_w43_smoke import *
from wl_w64r_audit import audit,potential
import wl_w64_fixtures as fixtures
import wl_w51_temporal as geometry
ARMS=("live","fixed")
def call(label,args,arm,cp=None,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_W6_4R_PROTOCOLO.md","research/P2/WL_W6_4R_SOURCE_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_W6_4R_PROTOCOLO.md","research/P2/WL_W6_4R_SOURCE_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w64r_cli.py","--arm",arm,*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))

def init_all():
    save(OUT/"fixtures.json",fixtures.run())
    refs={};cps={}
    for arm in ARMS:
        a=OUT/(arm+"-init");b=OUT/(arm+"-init-again")
        call(arm+"-init",["init",str(a)],arm);call(arm+"-init-again",["init",str(b)],arm)
        ref=read(a/"reference.json");cp=a/"checkpoint.json";v=read(cp)
        req(ref==read(b/"reference.json") and sha(cp)==sha(b/"checkpoint.json"),"repeated init")
        req(ref["params_sha256"]==digest(ref["params"]) and ref["owner"]==digest(ref["state"]) and v["state"]==ref["state"] and v["law_sha256"]==digest(v["law"]),"init integrity")
        p=ref["params"];s=ref["state"];core=p["core"]
        req(p["seed"]==2606120922 and p["theta"]==1. and len(core)==225,"profile")
        req(all(x==0. for k in ("U","S","H") for x in s[k]) and s["ledger"]["gravity_heat_J"]==0.,"dry init")
        req(all(abs(sum(s["Mu"][i])-.48)<=1e-12 and sum(s["Ms"][i])>0 and abs(273.15+s["E"][i]/(2120000.*sum(s["Mu"][i]+s["Ms"][i]))-300.)<=1e-10 for i in core),"geometry and temperature")
        noise=p["noise_m"];req(abs(math.fsum(noise)/len(noise))<=1e-12 and abs(math.sqrt(math.fsum(x*x for x in noise)/len(noise))-1.5)<=1e-12,"generator moments")
        call(arm+"-inspect",["inspect","input.json"],arm,cp)
        refs[arm]=ref;cps[arm]=cp
    l,f=refs["live"],refs["fixed"]
    prev_path=ROOT/"evidence/W6/W6_4/live-init/reference.json"
    import subprocess
    req(subprocess.check_output(["git","hash-object",str(prev_path)],cwd=ROOT,text=True).strip()=="c97b70078ea76cbf36271b4c296d7667480d4b52" and sha(prev_path)=="07aff355f186772a5a2dc1d9bc30d63a80696e817b1aff3b80773757e885f9eb","parent init blob")
    prev=read(prev_path)
    req({**l["state"],"schema":prev["state"]["schema"]}==prev["state"],"parent physical init exact")
    req({**l["params"],"schema":prev["params"]["schema"],"rain_schedule":prev["params"]["rain_schedule"]}==prev["params"],"only forcing and schema changed")
    req(l["state"]==f["state"] and {**l["params"],"gravity":{**l["params"]["gravity"],"enabled":False}}==f["params"],"same initial and only operator flag")
    for a,b in (("live","fixed"),("fixed","live")):
        label=a+"-reject-"+b;call(label,["inspect","input.json"],a,cps[b],expect_ok=False)
        req("checkpoint law" in (OUT/(label+".log")).read_text(),"cross-law rejection")
    x=read(OUT/"live-init/result.json")["dry_supercritical"]
    y=read(OUT/"fixed-init/result.json")["dry_supercritical"]
    req(x==y,"dry eligibility paired")
    save(OUT/"preflight.json",{"status":"passed" if x[0]>0 else "no_informative_domain","seed":2606120922,"dry_supercritical":x,"same_initial":True,"repeat_exact":True,"cross_law":True})
    return refs,cps,x[0]>0
def run_arm(arm,ref,cp0):
    a,b=OUT/(arm+"-210"),OUT/(arm+"-tail")
    call(arm+"-210",["advance","input.json",str(a),"--steps","210"],arm,cp0)
    cp=a/"checkpoint.json"
    call(arm+"-tail",["advance","input.json",str(b),"--steps","30"],arm,cp)
    counts=[read(d/"attempts.json")["attempts"] for d in (a,b)]
    req(counts==[210,30],"attempts")
    if arm=="live":
        bad=OUT/"live-corrupt.json";v=read(cp);v["state"]["H"][ref["params"]["core"][0]]+=.001;save(bad,v)
        call("live-corrupt-rejected",["inspect","input.json"],arm,bad,expect_ok=False)
        req("checkpoint integrity" in (OUT/"live-corrupt-rejected.log").read_text(),"corruption rejection")
        call("live-inspect210",["inspect","input.json"],arm,cp)
        rp=OUT/"live-replay";call("live-replay",["advance","input.json",str(rp),"--steps","30","--observe"],arm,cp)
        req(read(rp/"attempts.json")["attempts"]==30 and len(rows(b))==len(rows(rp))==30 and [sha(f) for f in rows(b)]==[sha(f) for f in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart exact")
        counts.append(30)
    diagnostic=OUT/(arm+"-audit-diagnostic.json");terminal_error=None
    try:
        au=audit(ref,(a,b),control=arm=="fixed",end=240,diagnostic_path=diagnostic)
    except ValueError as e:
        if str(e) not in ("activity","finite feedback","layer activity") or not diagnostic.exists():raise
        au=read(diagnostic);terminal_error=str(e)
    end=read(b/"checkpoint.json");req(au["owner"]==end["owner"],"owner")
    r60=read(a/"row0060.json");r180=read(a/"row0180.json")
    hashes={f.name:sha(f) for folder in (a,b) for f in rows(folder)}
    req(len(hashes)==240,"row population")
    return {"audit":au,"terminal_gate_error":terminal_error,"attempts":counts,"row_hashes":hashes,"CP60_owner":r60["owner"],"CP240_owner":end["owner"],"dry_gravity_volume":math.fsum(read(f)["gravity"]["volume"] for f in rows(a)[:60]),"export181_240":end["state"]["ledger"]["out"]-r180["state"]["ledger"]["out"],"capacity_init":geometry.geom(ref["state"],ref["params"]),"capacity_final":geometry.geom(end["state"],ref["params"])}
def compare(refs,data):
    p=refs["live"]["params"];core=p["core"];C=(1-p["phi"])*p["A_m2"]
    def states(arm):
        return [read(OUT/(arm+"-210")/"row0060.json")["state"],read(OUT/(arm+"-tail")/"checkpoint.json")["state"]]
    l,f=states("live"),states("fixed")
    def maxdz(a,b):
        return max(abs(sum(a["Mu"][i]+a["Ms"][i])-sum(b["Mu"][i]+b["Ms"][i]))/C for i in core)
    dz60,dz240=maxdz(l[0],f[0]),maxdz(l[1],f[1])
    water=math.fsum(abs(l[1][k][i]-f[1][k][i]) for i in core for k in ("U","S","H"))
    export=data["live"]["export181_240"]-data["fixed"]["export181_240"]
    req(data["fixed"]["audit"]["gravity_volume"]==0 and data["fixed"]["audit"]["gravity_heat"]==0,"control")
    first=[read(OUT/(arm+"-210")/"row0001.json") for arm in ARMS]
    req(first[0]["native_state"]==first[1]["native_state"] and first[0]["raw_fs_m3"]==first[1]["raw_fs_m3"],"first native identity")
    direct=data["live"]["audit"]["gravity_volume"]>=.1 and dz60>=.01 and data["live"]["audit"]["gravity_heat"]>0
    composed=dz240>=.01 and (abs(export)>=max(.01,.01*data["fixed"]["export181_240"]) or water>=.01)
    return {"direct":direct,"composed":composed,"max_dz60":dz60,"max_dz240":dz240,"water_L1":water,"export_delta":export,"first_native_exact":True}
def main():
    start=time.monotonic();result={"status":"inconclusive","arms":{}}
    try:
        refs,cps,informative=init_all()
        if not informative:result["status"]="no_informative_domain"
        else:
            # If a guard fails, preserve prefix and do not open remaining physical trajectory.
            for arm in ARMS:
                result["arms"][arm]=run_arm(arm,refs[arm],cps[arm])
                save(OUT/"partial.json",result)
            if any(v["terminal_gate_error"] is not None for v in result["arms"].values()):
                result["status"]="inconclusive_activity"
            else:
                result["G2"]=compare(refs,result["arms"])
                result["status"]="supported_limited" if result["G2"]["direct"] and result["G2"]["composed"] else ("direct_only" if result["G2"]["direct"] else "not_supported")
    except Exception as e:
        result["error"]=str(e);(OUT/"error.log").write_text(traceback.format_exc())
    attempts={p.parent.name:read(p)["attempts"] for p in OUT.glob("*/attempts.json")}
    result.update(attempts=attempts,total_attempts=sum(attempts.values()),wall_s=time.monotonic()-start)
    save(OUT/"result.json",result)
    req(result["total_attempts"]<=510,"budget")
    req(result["status"] not in ("inconclusive","inconclusive_activity"),"inconclusive")
    req(result["total_attempts"]==(0 if result["status"]=="no_informative_domain" else 510),"attempt count")
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in tuple(arm+"-"+phase for arm in ARMS for phase in ("210","tail","replay")):
        folder=OUT/label
        if not folder.exists():continue
        fs=rows(folder);idx={}
        for i in range(0,len(fs),24):
            group=fs[i:i+24];target=folder/f"rows-{i//24:03d}.zip"
            req(not target.exists(),"archive exists")
            dig={f.name:sha(f) for f in group}
            with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as zf:
                for f in group:zf.write(f,f.name)
            with zipfile.ZipFile(target) as zf:
                req(zf.testzip() is None and set(zf.namelist())==set(dig) and all(hashlib.sha256(zf.read(n)).hexdigest()==h for n,h in dig.items()),"row archive")
            req(target.stat().st_size<100_000_000,"Git file limit")
            idx[target.name]={"sha256":sha(target),"bytes":target.stat().st_size,"members":dig}
            tmp=folder/"row-index.tmp";save(tmp,idx);tmp.replace(folder/"row-index.json")
            for f in group:f.unlink()
        if not fs:save(folder/"row-index.json",idx)

if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
