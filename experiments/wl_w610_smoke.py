"""W6.10 finite initial water; W4.3 audit with rain formula only changed."""
import traceback
from wl_w610_audit import *
import wl_w61_screen as screen
ARMS=("live","fixed")
PROTO="research/P2/WL_W6_9_SELECCION_Y_W6_10_PROTOCOLO.md"
HIST=ROOT/"evidence/W6/W6_2/t_live-init"
def call(label,args,arm,cp=None,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_W6_9_SELECCION_Y_W6_10_PROTOCOLO.md","research/P2/WL_W6_10_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_W6_9_SELECCION_Y_W6_10_PROTOCOLO.md","research/P2/WL_W6_10_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w610_cli.py","--arm",arm,*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))

def init_all():
    refs={};cps={}
    req(screen.blob(HIST/"reference.json")=="f7d349e6b18fb8270266af78c363fec0415ace43","historic reference pin")
    req(screen.blob(HIST/"checkpoint.json")=="c56d17ffd81ec9d49c006b1cc4ea05e9e52bd76d","historic checkpoint pin")
    historical=read(HIST/"reference.json")
    req(historical["owner"]==digest(historical["state"]) and historical["params_sha256"]==digest(historical["params"]),"historic integrity")
    audit_src=ROOT/"experiments/wl_w43_smoke.py";req(screen.blob(audit_src)=="48b2601a48f246401e7dc8f226e26b05612bf02b","audit parent")
    expected=audit_src.read_text()
    for before,after in read(ROOT/"research/P2/WL_W6_10_TRANSFORMS.json")["audit"]:
        req(expected.count(before)==1,"unique audit change");expected=expected.replace(before,after)
    req(expected==(ROOT/"experiments/wl_w610_audit.py").read_text(),"audit exact")
    for arm in ARMS:
        a,b=OUT/(arm+"-init"),OUT/(arm+"-init-again")
        call(arm+"-init",["init",str(a)],arm);call(arm+"-init-again",["init",str(b)],arm)
        ref=read(a/"reference.json");cp=a/"checkpoint.json";v=read(cp);p=ref["params"];s=ref["state"]
        req(ref==read(b/"reference.json") and sha(cp)==sha(b/"checkpoint.json"),"repeated init")
        req(ref["params_sha256"]==digest(p) and ref["owner"]==digest(s) and v["state"]==s and v["law_sha256"]==digest(v["law"]),"init integrity")
        core=p["core"];N=p["shape"][1];wet=[i for i in core if i//N>8];dry=[i for i in core if i//N<=8]
        req(p["seed"]==2606120921 and p["theta"]==1. and len(core)==225 and sum(p["active_surface"])==421 and sum(p["active_gw"])==420,"profile")
        hp=historical["params"];hs=historical["state"]
        req(all(p[k]==hp[k] for k in hp if k not in ("schema","rain_schedule")) and set(p)==set(hp)|{"initial_water"},"unchanged geometry/params")
        req(s["Mu"]==hs["Mu"] and s["Ms"]==hs["Ms"],"unchanged material")
        req(len(wet)==105 and len(dry)==120 and abs(math.fsum(s["H"])-9.6)<=1e-12,"water initial")
        req(all(abs(s["H"][i]-p["A_m2"]*.04*max(0,i//N-8)/7)<=1e-15 for i in core) and all(s["H"][i]==0 for i in range(len(s["H"])) if i not in core),"H formula")
        req(not any(s["U"]) and not any(s["S"]) and not any(s["q"]) and s["air"]["vapor_kg"]==0. and s["epoch"]==0 and s["ledger"]["rain"]==s["ledger"]["rain_J"]==0.,"no extra stock")
        req(all(abs(s["E"][i]-(p["CS"]*sum(s["Mu"][i]+s["Ms"][i])+p["CW"]*s["H"][i])*(300-p["TR"]))<=1e-5 for i in core),"initial energy")
        call(arm+"-inspect",["inspect","input.json"],arm,cp)
        call(arm+"-reject-historical",["inspect","input.json"],arm,HIST/"checkpoint.json",expect_ok=False)
        req("checkpoint law" in (OUT/(arm+"-reject-historical.log")).read_text(),"historical law rejection")
        refs[arm]=ref;cps[arm]=cp
    screen.old.require_same_initial(refs["live"],refs["fixed"])
    for a,b in (("live","fixed"),("fixed","live")):
        label=a+"-reject-"+b;call(label,["inspect","input.json"],a,cps[b],expect_ok=False)
        req("checkpoint law" in (OUT/(label+".log")).read_text(),"cross-law rejection")
    bad=OUT/"initial-corrupt.json";v=read(cps["live"]);v["state"]["H"][refs["live"]["params"]["core"][0]]+=.001;save(bad,v)
    call("initial-corrupt-rejected",["inspect","input.json"],"live",bad,expect_ok=False)
    req("checkpoint integrity" in (OUT/"initial-corrupt-rejected.log").read_text(),"initial corrupt rejection")
    save(OUT/"preflight.json",{"status":"passed","initial_water_m3":math.fsum(refs["live"]["state"]["H"]),"wet_cells":105,"dry_cells":120,"dry_indices":[i for i in refs["live"]["params"]["core"] if refs["live"]["state"]["H"][i]==0.]})
    return refs,cps
def analyze(arm,ref,folders):
    p=ref["params"];ini=ref["state"];D={i for i in p["core"] if ini["H"][i]==ini["U"][i]==ini["S"][i]==0.};req(len(D)==120,"dry mask")
    links=[k for k,(t,h,a) in enumerate(zip(p["tail"],p["head"],p["active_surface"])) if a and t in D and h in D]
    win=[[],[]];frames=[];prev=ini;hashes={}
    for folder in folders:
        for fn in rows(folder):
            raw=fn.read_bytes();row=json.loads(raw);s=row["state"];k=prev["epoch"]+1
            req(k==row["step"]==s["epoch"] and row["before"]==digest(prev) and row["owner"]==digest(s),"analysis chain")
            req(row["metrics"]["rain_m3"]==s["ledger"]["rain"]==s["ledger"]["rain_J"]==0.,"no external water")
            accepted=row["accepted_class_m3"];req(all(math.isfinite(v) and v>=0 for vv in accepted for v in vv),"accepted stock")
            gross=math.fsum(v for l in links for v in accepted[l])
            if arm=="fixed":req(gross==0.,"fixed gross")
            w={key:math.fsum(s[key][i] for i in D) for key in ("U","S","H")}
            frames.append({"epoch":k,"water_D_m3":sum(w.values()),"by_reserve":w,"surface_wet_D":sum(s["H"][i]/p["A_m2"]>p["film_m"] for i in D),"solid_D_gross_m3":gross,"export_m3":s["ledger"]["out"],"air_vapor_kg":s["air"]["vapor_kg"],"owner":row["owner"]})
            if 61<=k<=120:win[0].append(gross)
            if 181<=k<=240:win[1].append(gross)
            hashes[fn.name]=hashlib.sha256(raw).hexdigest();prev=s
    req(len(frames)==240 and list(map(len,win))==[60,60],"analysis population")
    save(OUT/(arm+"-propagation.json"),frames)
    return {"rows":len(frames),"dry_internal_links":len(links),"windows_gross_m3":[math.fsum(v) for v in win],"final":frames[-1],"row_hashes":hashes}
def main():
    start=time.monotonic();result={"status":"inconclusive","arms":{}};refs={}
    try:
        refs,cps=init_all()
        for arm in ARMS:
            a,b=OUT/(arm+"-210"),OUT/(arm+"-tail")
            call(arm+"-210",["advance","input.json",str(a),"--steps","210"],arm,cps[arm])
            cp=a/"checkpoint.json"
            call(arm+"-tail",["advance","input.json",str(b),"--steps","30"],arm,cp)
            req([read(d/"attempts.json")["attempts"] for d in (a,b)]==[210,30],"attempt counts")
            if arm=="live":
                bad=OUT/"live-corrupt.json";v=read(cp);v["state"]["H"][refs[arm]["params"]["core"][0]]+=.001;save(bad,v)
                call("live-corrupt-rejected",["inspect","input.json"],arm,bad,expect_ok=False)
                req("checkpoint integrity" in (OUT/"live-corrupt-rejected.log").read_text(),"corrupt rejection")
                call("live-inspect210",["inspect","input.json"],arm,cp)
                rp=OUT/"live-replay";call("live-replay",["advance","input.json",str(rp),"--steps","30","--observe"],arm,cp)
                req(read(rp/"attempts.json")["attempts"]==30 and len(rows(b))==len(rows(rp))==30 and [sha(f) for f in rows(b)]==[sha(f) for f in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"replay exact")
            result["arms"][arm]={"propagation":analyze(arm,refs[arm],(a,b))}
            save(OUT/"partial.json",result)
        a,b=(read(OUT/(arm+"-210")/"row0001.json") for arm in ARMS)
        req(a["raw_fs_m3"]==b["raw_fs_m3"] and a["raw_p"]==b["raw_p"],"first proposal")
        result["first_proposal_exact"]=True
        for arm in ARMS:
            au=audit(refs[arm],(OUT/(arm+"-210"),OUT/(arm+"-tail")),control=arm=="fixed",end=240)
            req(au["owner"]==read(OUT/(arm+"-tail")/"checkpoint.json")["owner"],"terminal owner")
            result["arms"][arm]["audit"]=au
            save(OUT/"partial.json",result)
        p=refs["live"]["params"];D=[i for i in p["core"] if refs["live"]["state"]["H"][i]==0.]
        l,f=(read(OUT/(arm+"-tail")/"checkpoint.json")["state"] for arm in ARMS)
        dz=max(abs(sum(l["Mu"][i]+l["Ms"][i])-sum(f["Mu"][i]+f["Ms"][i]))/((1-p["phi"])*p["A_m2"]) for i in D)
        prop=result["arms"]["live"]["propagation"];gates={"water":prop["final"]["water_D_m3"]>=.01,"first_window":prop["windows_gross_m3"][0]>=1e-4,"second_window":prop["windows_gross_m3"][1]>=1e-4,"relief":dz>=.001}
        result.update(G0=True,G1=True,G2=gates,max_dz_D_m=dz,status="supported_limited" if all(gates.values()) else "not_supported")
    except Exception as e:
        result["error"]=str(e);(OUT/"error.log").write_text(traceback.format_exc())
    attempts={p.parent.name:read(p)["attempts"] for p in OUT.glob("*/attempts.json")}
    result.update(attempts=attempts,total_attempts=sum(attempts.values()),wall_s=time.monotonic()-start)
    save(OUT/"result.json",result)
    req(sum(attempts.values())<=510,"budget")
    req(result["status"]!="inconclusive" and sum(attempts.values())==510,"inconclusive")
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
