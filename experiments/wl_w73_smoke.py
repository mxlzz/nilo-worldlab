"""W7.3 paired prospective thermal composition and original W4.3 gates."""
import traceback
from wl_w73_audit import *
import wl_w73_fixtures as fx
ARMS=("bulk","thermal")
PROTO="research/P2/WL_W7_2_CONTRATO_Y_W7_3_PROTOCOLO.md"
HIST=ROOT/"evidence/W6/W6_2/t_live-init"
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def call(label,args,arm,cp=None,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_W7_2_CONTRATO_Y_W7_3_PROTOCOLO.md","research/P2/WL_W7_3_TRANSFORMS.json","research/P2/WL_W7_3_AUDIT_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_W7_2_CONTRATO_Y_W7_3_PROTOCOLO.md","research/P2/WL_W7_3_TRANSFORMS.json","research/P2/WL_W7_3_AUDIT_TRANSFORMS.json","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w73_cli.py","--arm",arm,*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))

def init_all():
    req(blob(ROOT/PROTO)=="c89b742137bef255c52ce09af140399abfe6601f","protocol")
    req(blob(HIST/"reference.json")=="f7d349e6b18fb8270266af78c363fec0415ace43" and blob(HIST/"checkpoint.json")=="c56d17ffd81ec9d49c006b1cc4ea05e9e52bd76d","historical pins")
    a=ROOT/"experiments/wl_w43_smoke.py";req(blob(a)=="48b2601a48f246401e7dc8f226e26b05612bf02b","audit parent")
    expected=a.read_text()
    for before,after in read(ROOT/"research/P2/WL_W7_3_AUDIT_TRANSFORMS.json"):
        req(expected.count(before)==1,"unique audit change");expected=expected.replace(before,after)
    req(expected==(ROOT/"experiments/wl_w73_audit.py").read_text(),"exact auditor")
    save(OUT/"fixtures.json",fx.fixtures())
    refs={};cps={}
    for arm in ARMS:
        a,b=OUT/(arm+"-init"),OUT/(arm+"-init-again")
        call(arm+"-init",["init",str(a)],arm);call(arm+"-init-again",["init",str(b)],arm)
        ref=read(a/"reference.json");cp=a/"checkpoint.json";v=read(cp);p=ref["params"];s=ref["state"]
        req(ref==read(b/"reference.json") and sha(cp)==sha(b/"checkpoint.json"),"repeat init")
        req(ref["params_sha256"]==digest(p) and ref["owner"]==digest(s) and v["state"]==s and v["law_sha256"]==digest(v["law"]),"init integrity")
        req(p["seed"]==2606120921 and p["theta"]==1. and len(p["core"])==225 and sum(p["active_surface"])==421 and sum(p["active_gw"])==420,"profile")
        call(arm+"-inspect",["inspect","input.json"],arm,cp)
        call(arm+"-reject-historical",["inspect","input.json"],arm,HIST/"checkpoint.json",expect_ok=False)
        req("checkpoint law" in (OUT/(arm+"-reject-historical.log")).read_text(),"historical rejection reason")
        refs[arm]=ref;cps[arm]=cp
    b,t=refs["bulk"],refs["thermal"];bp,tp=b["params"],t["params"];bs,ts=b["state"],t["state"]
    hist=read(HIST/"reference.json")
    req(b["state"]==hist["state"] and bp==hist["params"],"historical bulk initial identity")
    req(set(tp)==set(bp)|{"thermal"} and all(tp[k]==bp[k] for k in bp if k!="schema"),"params unchanged")
    req(set(ts)==set(bs) and all(ts[k]==bs[k] for k in bs if k not in ("schema","E")),"identical mass and air")
    req(all(len(v)==10 for v in ts["E"]) and max(abs(math.fsum(v)-e) for v,e in zip(ts["E"],bs["E"]))<=.001 and abs(math.fsum(flatE(ts))-math.fsum(bs["E"]))<=.01,"energy projection")
    req(bp["air"]["initial_T_K"]==301. and all(bp["initial_T_K"][i]==300. for i in bp["core"]),"inherit initial soil300/air301")
    for a,b in (("bulk","thermal"),("thermal","bulk")):
        label=a+"-reject-"+b;call(label,["inspect","input.json"],a,cps[b],expect_ok=False);req("checkpoint law" in (OUT/(label+".log")).read_text(),"cross-law reason")
    for key in ("corrupt","duplicate"):
        v=read(cps["thermal"])
        if key=="corrupt":v["state"]["E"][tp["core"][0]][0]+=.001
        else:
            v["state"]["E_bulk"]=[math.fsum(x) for x in v["state"]["E"]];v["owner"]=digest(v["state"])
        bad=OUT/(key+".json");save(bad,v)
        call(key+"-rejected",["inspect","input.json"],"thermal",bad,expect_ok=False)
        req(("checkpoint integrity" if key=="corrupt" else "schema/duplicate") in (OUT/(key+"-rejected.log")).read_text(),"bad checkpoint rejection")
    save(OUT/"preflight.json",{"status":"passed","bulk_historical_init_exact":True,"soil_initial_K":300,"air_initial_K":301,"upper_fractions":tp["thermal"]["upper_fractions"],"core":225,"mass_identical":True,"max_E_projection_J":max(abs(math.fsum(v)-e) for v,e in zip(ts["E"],bs["E"]))})
    return refs,cps
def surface(p,s,thermal):
    core=p["core"];F=p.get("thermal",{}).get("upper_fractions",[1.]);f=F[0]
    return [p["TR"]+(s["E"][i][0] if thermal else s["E"][i])/(p["CS"]*(sum(s["Mu"][i])*f if thermal else sum(s["Mu"][i]+s["Ms"][i]))+p["CW"]*(f*s["U"][i]+s["H"][i] if thermal else s["U"][i]+s["S"][i]+s["H"][i])) for i in core]
def compare(refs,results):
    files={arm:rows(OUT/(arm+"-210"))+rows(OUT/(arm+"-tail")) for arm in ARMS}
    p=refs["thermal"]["params"];core=p["core"];diff=0.;series=[]
    for i,j in zip(files["bulk"],files["thermal"]):
        b,t=read(i),read(j);req(b["step"]==t["step"],"paired epoch")
        d=max(abs(a-b) for a,b in zip(surface(refs["bulk"]["params"],b["state"],False),surface(p,t["state"],True)));diff=max(diff,d)
        series.append({"epoch":t["step"],"max_surface_diff_K":d})
    req(len(series)==240,"paired population");save(OUT/"surface-contrast.json",series)
    b,t=results["bulk"],results["thermal"]
    b_ev,t_ev=b["cycles"][0]["evap"],t["cycles"][0]["evap"]
    b_se,t_se=b["sensible_abs_J"],t["sensible_abs_J"]
    exchange=(b_ev>1e-8 and abs(t_ev-b_ev)/b_ev>=.01) or (b_se>1. and abs(t_se-b_se)/b_se>=.01)
    gates={"surface":diff>=.1,"exchange":exchange,"vertical":t["vertical_abs_J"]/225>=100.}
    bs,ts=(read(OUT/(arm+"-tail")/"checkpoint.json")["state"] for arm in ARMS)
    metrics={"max_surface_diff_K":diff,"evap_kg":{"bulk":b_ev,"thermal":t_ev},"sensible_abs_J":{"bulk":b_se,"thermal":t_se},"thermal_vertical_mean_J":t["vertical_abs_J"]/225,"max_dz_m":max(abs(sum(bs["Mu"][i]+bs["Ms"][i])-sum(ts["Mu"][i]+ts["Ms"][i]))/((1-p["phi"])*p["A_m2"]) for i in core),"water_l1_m3":{key:math.fsum(abs(a-b) for a,b in zip(bs[key],ts[key])) for key in ("H","U","S")},"condensate_kg":{arm:results[arm]["cycles"][0]["cond"] for arm in ARMS}}
    return gates,metrics
def main():
    start=time.monotonic();result={"status":"inconclusive","arms":{}}
    try:
        refs,cps=init_all();result["G0"]=True
        for arm in ARMS:
            a,b=OUT/(arm+"-210"),OUT/(arm+"-tail")
            call(arm+"-210",["advance","input.json",str(a),"--steps","210"],arm,cps[arm])
            cp=a/"checkpoint.json";call(arm+"-tail",["advance","input.json",str(b),"--steps","30"],arm,cp)
            req([read(d/"attempts.json")["attempts"] for d in (a,b)]==[210,30],"attempt counts")
            if arm=="thermal":
                rp=OUT/"thermal-replay";call("thermal-replay",["advance","input.json",str(rp),"--steps","30","--observe"],arm,cp)
                req(read(rp/"attempts.json")["attempts"]==30 and len(rows(b))==len(rows(rp))==30 and [sha(f) for f in rows(b)]==[sha(f) for f in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"replay exact")
                result["replay_exact"]=True
            au=audit(refs[arm],(a,b),control=False,end=240)
            req(au["owner"]==read(b/"checkpoint.json")["owner"],"audit terminal owner")
            result["arms"][arm]=au;save(OUT/"partial.json",result)
        b,t=(read(OUT/(arm+"-210")/"row0001.json") for arm in ARMS)
        req(b["raw_fs_m3"]==t["raw_fs_m3"] and b["raw_p"]==t["raw_p"] and b["state"]["q"]==t["state"]["q"],"first native proposal")
        result["first_proposal_exact"]=True
        g,m=compare(refs,result["arms"]);result.update(G1=True,G2=g,contrast=m,status="supported_limited" if all(g.values()) else "not_supported")
    except Exception as e:
        result["error"]=str(e);(OUT/"error.log").write_text(traceback.format_exc())
    counts={p.parent.name:read(p)["attempts"] for p in OUT.glob("*/attempts.json")};result.update(attempts=counts,total_attempts=sum(counts.values()),wall_s=time.monotonic()-start);save(OUT/"result.json",result)
    req(sum(counts.values())<=510,"attempt budget");req(result["status"]!="inconclusive" and sum(counts.values())==510,"inconclusive")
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
