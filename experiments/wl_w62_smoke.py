"""W6.2 prospective contrast; W4.3 auditor and W6.1 tracker unchanged."""
import gzip, traceback, statistics
from wl_w43_smoke import *
import wl_w61_screen as screen
ARMS=("r_live","r_fixed","t_live","t_fixed")
def call(label,args,arm,cp=None,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_W6_2_PROTOCOLO.md","research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w62_cli.py","--arm",arm,*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))

def history():
    save(OUT/"fixtures.json",screen.fixtures())
    p=ROOT/"evidence/W6/W6_1/B-live.jsonl.gz"
    req(screen.blob(p)=="7eb33d53c0a3be9eed634329077ea0ed5fd50636" and sha(p)=="a61ba0cb26707a58b923d58464b2fbf25fc16fa7f5af8b66d54b95563d9ca3dc","historic gzip pin")
    man=screen.old.manifest(ROOT,p.parent)
    req(man[str(p.relative_to(ROOT))]==sha(p) and screen.blob(p.parent/"manifest.sha256")=="6e5bf665ba7691ddf5532fb2ea5a5c7855299987","historic manifest")
    inv=read(ROOT/"research/P2/WL_W6_1_INPUTS.json");spec=inv["cases"][1]
    req(spec[0]=="B-live","historic case")
    with gzip.open(OUT/"historic-recomputed.jsonl.gz","wt",encoding="utf8",compresslevel=3) as f:
        result=screen.case(spec,f,{})
    with gzip.open(p,"rt",encoding="utf8") as f,gzip.open(OUT/"historic-recomputed.jsonl.gz","rt",encoding="utf8") as g:
        before=[json.loads(l) for l in f];after=[json.loads(l) for l in g]
    req(before==after and [f["epoch"] for f in before]==list(range(481)),"historic masks and owners exact")
    win=result["windows"][0];hit=win["qualifying"]
    req(win["frames"]==60 and len(hit)==1 and hit[0]["id"]==3 and hit[0]["birth"]==72,"historic lineage")
    m=hit[0]["metrics"];req(m["capacity"]=={"min":.3140221235155769,"median":.4541461743589541,"max":.6015981932931362} and m["occupancy"]==m["capacity"] and m["jaccard"]["min"]==.75,"historic metric")
    save(OUT/"historic-proof.json",{"status":"passed","frames":len(before),"exact":True,"result":result})
def init_all():
    refs={};cps={}
    for arm in ARMS:
        a=OUT/(arm+"-init");b=OUT/(arm+"-init-again")
        call(arm+"-init",["init",str(a)],arm)
        call(arm+"-init-again",["init",str(b)],arm)
        ref=read(a/"reference.json");cp=a/"checkpoint.json";v=read(cp)
        req(ref==read(b/"reference.json") and sha(cp)==sha(b/"checkpoint.json"),"repeated init")
        req(ref["params_sha256"]==digest(ref["params"]) and ref["owner"]==digest(ref["state"]) and v["state"]==ref["state"] and v["law_sha256"]==digest(v["law"]),"init integrity")
        req(ref["params"]["seed"]==2606120921 and ref["params"]["theta"]==(.8 if arm[0]=="r" else 1.) and len(ref["params"]["core"])==225,"profile")
        call(arm+"-inspect",["inspect","input.json"],arm,cp)
        refs[arm]=ref;cps[arm]=cp
    for family in ("r","t"):
        l=refs[family+"_live"];f=refs[family+"_fixed"]
        screen.old.require_same_initial(l,f)
    for a,b in (("r_live","r_fixed"),("r_fixed","r_live"),("t_live","t_fixed"),("t_fixed","t_live"),("r_live","t_live"),("t_live","r_live")):
        label=a+"-reject-"+b;call(label,["inspect","input.json"],a,cps[b],expect_ok=False)
        req("checkpoint law" in (OUT/(label+".log")).read_text(),"rejection reason")
    br,cr=refs["r_live"],refs["t_live"];bp,cp=br["params"],cr["params"];b,c=br["state"],cr["state"];core=bp["core"];n=len(bp["z0"]);size=bp["shape"][0]
    allowed={"generator","noise_m","z0","lower_b_m","lower_capacity_representable_m3","theta"}
    req(set(bp)==set(cp) and all(bp[k]==cp[k] for k in bp if k not in allowed),"unchanged params")
    req(set(b)==set(c) and all(b[k]==c[k] for k in b if k not in ("Ms","S","E")),"unchanged initial fields")
    groups=[[j for j,i in enumerate(core) if (i%size<=size//2)==left] for left in (True,False)]
    delta=bp["noise_m"].copy()
    for g in groups:
        mean=math.fsum(delta[j] for j in g)/len(g)
        for j in g:delta[j]-=mean
    fac=.36/max(map(abs,delta));delta=[x*fac for x in delta]
    actual=[cp["z0"][i]-bp["z0"][i] for i in core]
    req(max(abs(a-d) for a,d in zip(actual,delta))<=1e-12,"independent generator")
    sums=[math.fsum(actual[j] for j in g) for g in groups]
    classes=[math.fsum(c[k][i][j]-b[k][i][j] for k in ("Mu","Ms") for i in core) for j in range(2)]
    water=math.fsum(c[k][i]-b[k][i] for k in ("H","S","U") for i in core);energy=math.fsum(c["E"][i]-b["E"][i] for i in core)
    req(max(map(abs,sums))<=1e-12 and max(map(abs,classes))<=1e-9 and abs(water)<=1e-8 and abs(energy)<=.01,"inventory")
    req(all(bp["z0"][i]==cp["z0"][i] for i in range(n) if i not in core),"halo")
    save(OUT/"preflight.json",{"status":"passed","group_delta_m":sums,"class_delta_m3":classes,"water_delta_m3":water,"energy_delta_J":energy,"seed":2606120921})
    return refs,cps
def analyze(arm,ref,folders):
    p=ref["params"];top=screen.topology(p);tr=screen.Tracker(top[1]);win=screen.Window(181);prior=ref["state"];f=screen.frame(prior,p,top,tr);initial=f["capacity"];hashes={}
    with gzip.open(OUT/(arm+"-lineage.jsonl.gz"),"wt",encoding="utf8",compresslevel=3) as g:
        def write(f):g.write(json.dumps(f,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
        write(f)
        for folder in folders:
            for fn in rows(folder):
                raw=fn.read_bytes();row=json.loads(raw);s=row["state"];k=prior["epoch"]+1
                req(fn.name==f"row{k:04d}.json" and row["before"]==digest(prior) and row["owner"]==digest(s) and row["step"]==s["epoch"]==k,"lineage row")
                hashes[fn.name]=hashlib.sha256(raw).hexdigest()
                f=screen.frame(s,p,top,tr);f["owner"]=row["owner"];f["out"]=row["metrics"]["out_m3"];write(f);win.add(f,f["out"]);prior=s
    req(prior["epoch"]==240 and len(hashes)==240 and win.count==60,"lineage population")
    return {"strict_births":tr.births,"events":tr.events,"initial_capacity":initial,"final_capacity":f["capacity"],"window":win.report(),"row_hashes":hashes}
def pair(family,refs,cps):
    data={}
    for arm in (family+"_live",family+"_fixed"):
        ref=refs[arm];a,b=OUT/(arm+"-210"),OUT/(arm+"-tail")
        call(arm+"-210",["advance","input.json",str(a),"--steps","210"],arm,cps[arm])
        cp=a/"checkpoint.json"
        call(arm+"-tail",["advance","input.json",str(b),"--steps","30"],arm,cp)
        fixed=arm.endswith("fixed");counts=[read(d/"attempts.json")["attempts"] for d in (a,b)]
        req(counts==[210,30],"attempts")
        if not fixed:
            bad=OUT/(arm+"-corrupt.json");v=read(cp);v["state"]["H"][ref["params"]["core"][0]]+=.001;save(bad,v)
            call(arm+"-corrupt-rejected",["inspect","input.json"],arm,bad,expect_ok=False)
            req("checkpoint integrity" in (OUT/(arm+"-corrupt-rejected.log")).read_text(),"corrupt rejection")
            call(arm+"-inspect210",["inspect","input.json"],arm,cp)
            rp=OUT/(arm+"-replay");call(arm+"-replay",["advance","input.json",str(rp),"--steps","30","--observe"],arm,cp)
            req(read(rp/"attempts.json")["attempts"]==30 and len(rows(b))==len(rows(rp))==30 and [sha(f) for f in rows(b)]==[sha(f) for f in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart exact")
            counts.append(30)
        au=audit(ref,(a,b),control=fixed,end=240)
        req(au["owner"]==read(b/"checkpoint.json")["owner"],"owner")
        lin=analyze(arm,ref,(a,b));data[arm]={"audit":au,"lineage":lin,"attempts":counts}
    a,b=(read(OUT/(family+"_"+mode+"-210")/"row0001.json") for mode in ("live","fixed"))
    req(a["raw_fs_m3"]==b["raw_fs_m3"] and a["raw_p"]==b["raw_p"],"first proposal identity")
    live=data[family+"_live"]["lineage"];fixed=data[family+"_fixed"]["lineage"]
    req(fixed["strict_births"]==0 and not fixed["window"]["qualifying"],"control discrimination")
    return {"family":family,"status":"supported_limited" if live["window"]["qualifying"] else "not_supported","arms":data,"first_proposal_exact":True}
def main():
    start=time.monotonic();history();refs,cps=init_all();result=[]
    for family in ("r","t"):
        try:v=pair(family,refs,cps)
        except Exception as e:
            (OUT/(family+"-error.log")).write_text(traceback.format_exc());v={"family":family,"status":"inconclusive","error":str(e)}
        result.append(v);save(OUT/"partial.json",result)
    attempts={p.parent.name:read(p)["attempts"] for p in OUT.glob("*/attempts.json")}
    req(sum(attempts.values())<=1020,"budget")
    save(OUT/"result.json",{"pairs":result,"attempts":attempts,"total_attempts":sum(attempts.values()),"wall_s":time.monotonic()-start})
    req(all(v["status"]!="inconclusive" for v in result) and sum(attempts.values())==1020,"inconclusive")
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
