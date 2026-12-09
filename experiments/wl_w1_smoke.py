"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive."""
import copy,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=pathlib.Path(sys.argv[2]).resolve()
SEED=int(sys.argv[3])
PREF="evidence/P2/WL_CF_02B/live-run/retained/preflight.json"
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def call(label,args,cp=None,seed=SEED,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w1-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json",PREF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w1_cli.py","--seed",str(seed),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def z(s,p):
    return [(math.fsum(s["Mu"][i]+s["Ms"][i]))/((1-p["phi"])*p["A_m2"]) for i in p["core"]]
def audit(ref,folders):
    p=ref["params"];ini=ref["state"];core=set(p["core"]);N=len(p["z0"])
    def water(s):return math.fsum(s["U"]+s["S"]+s["H"])
    def classes(s):return [math.fsum(s[key][i][j] for key in ("Mu","Ms") for i in range(N)) for j in range(2)]
    ci=classes(ini);wi=water(ini);ei=math.fsum(ini["E"]);before=ref["owner"];step=0
    cy=[dict(solid=0.,gw=0.,vapor=0.,sw=0.) for _ in range(4)]
    maxima={"class":0.,"water":0.,"energy":0.}
    bounds={"surface_local_m3":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-12,"water_local_m3":1e-10,"energy_local_J":.001}
    for folder in folders:
        for f in rows(folder):
            row=read(f);s=row["state"];met=row["metrics"];step+=1
            req(row["step"]==s["epoch"]==step and row["before"]==before and row["owner"]==digest(s),"chain");before=row["owner"]
            req(s["mode"]=="active" and s["Ms"]==ini["Ms"],"mode/lower")
            for k in ("Mu","Ms"):
                req(all(len(v)==2 and all(math.isfinite(x) and x>=0 and (i in core or x==0) for x in v) for i,v in enumerate(s[k])),"solid domain")
            for k in ("U","S","H","E"):
                req(len(s[k])==N and all(math.isfinite(x) and x>=0 and (i in core or x==0) for i,x in enumerate(s[k])),"stock domain")
            req(all(s["U"][i]<=p["phi"]/(1-p["phi"])*sum(s["Mu"][i])+1e-14 and s["S"][i]<=p["lower_capacity_representable_m3"][i]+1e-14 for i in core),"capacity")
            l=s["ledger"];cl=max(abs(a-b) for a,b in zip(classes(s),ci));wr=abs(water(s)+l["out"]+l["vapor_kg"]/1000-l["rain"]-wi)
            er=abs(math.fsum([*s["E"],l["out_J"],l["longwave_out_J"],l["sensible_out_J"],l["vapor_latent_J"],l["vapor_sensible_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-l["sensible_in_J"],-ei]))
            req(cl<=1e-9 and wr<=1e-8 and er<=.01,"global balance")
            maxima={k:max(maxima[k],v) for k,v in zip(maxima,(cl,wr,er))}
            req(all(0<=met[k]<=v for k,v in bounds.items()),"local limits")
            full,rem=divmod(step,240)
            rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)
            sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)
            req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")
            c=cy[(step-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["vapor"]+=met["vapor_kg"];c["sw"]+=math.fsum(row["external"]["shortwave_J"])
    req(step==960 and all(c["solid"]>1e-9 and c["gw"]>1e-8 and c["vapor"]>1e-5 and abs(c["sw"]-5184000)<=1e-6 for c in cy),"activity")
    zz0=z(ini,p);zz=z(s,p);dz=max(abs(a-b) for a,b in zip(zz0,zz));req(dz>1e-6,"morphology")
    return {"steps":step,"max_residuals":maxima,"cycles":cy,"z_initial":zz0,"z_final":zz,"max_dz_m":dz,"owner":before}
def main():
    start=time.monotonic()
    # No historical trajectory repeated; only generation preflight.
    call("legacy",["init",str(OUT/"legacy")],seed=26061208)
    init=OUT/"init";again=OUT/"init-again";a=OUT/"phase480";b=OUT/"phase930";c=OUT/"phase960";rp=OUT/"replay"
    call("init",["init",str(init)]);call("init-again",["init",str(again)])
    req(read(init/"checkpoint.json")==read(again/"checkpoint.json") and read(init/"reference.json")==read(again/"reference.json"),"generation repeatability")
    ref=read(init/"reference.json");req(ref["params"]["seed"]==SEED and ref["params"]["steps"]==960,"profile")
    x=copy.deepcopy(read(init/"checkpoint.json"));x["owner"]="0"*64;bad=OUT/"corrupt.json";save(bad,x)
    call("reject-owner",["inspect","input.json"],bad,expect_ok=False)
    other=2606120902 if SEED==2606120901 else 2606120901
    call("reject-seed",["inspect","input.json"],init/"checkpoint.json",seed=other,expect_ok=False)
    call("phase480",["advance","input.json",str(a),"--steps","480"],init/"checkpoint.json")
    call("phase930",["advance","input.json",str(b),"--steps","450"],a/"checkpoint.json")
    call("inspect930",["inspect","input.json"],b/"checkpoint.json")
    call("phase960",["advance","input.json",str(c),"--steps","30"],b/"checkpoint.json")
    call("replay",["advance","input.json",str(rp),"--steps","30","--observe"],b/"checkpoint.json")
    counts={p.name:read(p/"attempts.json")["attempts"] for p in (a,b,c,rp)}
    req(counts=={"phase480":480,"phase930":450,"phase960":30,"replay":30},"budget")
    req([sha(p) for p in rows(c)]==[sha(p) for p in rows(rp)] and len(rows(c))==30 and sha(c/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart observation exact")
    result=audit(ref,(a,b,c));req(result["owner"]==read(c/"checkpoint.json")["owner"],"final owner")
    save(OUT/"result.json",{"status":"passed_limited_seed","seed":SEED,"total_attempts":sum(counts.values()),"counts":counts,"initial_exact":True,"restart_exact":True,"corruptions_rejected":["owner","seed"],"wall_s":time.monotonic()-start,**result})
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("phase480","phase930","phase960","replay"):
        folder=OUT/label
        if not folder.exists():continue
        fs=rows(folder);idx={}
        for i in range(0,len(fs),120):
            group=fs[i:i+120];target=folder/f"rows-{i//120:03d}.zip"
            req(not target.exists(),"archive exists")
            dig={f.name:sha(f) for f in group}
            with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=3) as zf:
                for f in group:zf.write(f,f.name)
            with zipfile.ZipFile(target) as zf:
                req(zf.testzip() is None and set(zf.namelist())==set(dig) and all(hashlib.sha256(zf.read(n)).hexdigest()==h for n,h in dig.items()),"row archive")
            idx[target.name]={"sha256":sha(target),"bytes":target.stat().st_size,"members":dig}
            tmp=folder/"row-index.tmp";save(tmp,idx);tmp.replace(folder/"row-index.json")
            for f in group:f.unlink()
        if not fs:save(folder/"row-index.json",idx)
if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
