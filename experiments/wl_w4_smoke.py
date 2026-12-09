"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive, W4 scale."""
import copy,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=pathlib.Path(sys.argv[2]).resolve()
SEED=2606120901
PREF="evidence/P2/WL_CF_02B/live-run/retained/preflight.json"
REF="evidence/W3/W3_1/init/reference.json"
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def call(label,args,cp=None,size=17,expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w4_cli.py","--seed",str(SEED),"--size",str(size),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def audit(ref,folders):
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);D=p["air"]["dry_kg"];ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(ini["E"]+[ini["air"]["enthalpy_J"]])
    before=ref["owner"];old=ini;step=0;streak=best=0;maxima={"class":0.,"water":0.,"energy":0.,"air_kg":0.,"air_J":0.,"local_kg":0.,"local_J":0.}
    cy=[dict(solid=0.,gw=0.,evap=0.,cond=0.,sw=0.) for _ in range(2)]
    bounds={"surface_local_m3":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-12,"water_local_m3":1e-10,"energy_local_J":.001}
    for folder in folders:
        for f in rows(folder):
            row=read(f);s=row["state"];a=s["air"];l=s["ledger"];met=row["metrics"];ex=row["air_exchange"];rep=ex["report"];step+=1
            req(row["step"]==s["epoch"]==step and row["before"]==before and row["owner"]==digest(s),"chain");before=row["owner"]
            req(s["Ms"]==ini["Ms"] and s["mode"]=="active" and all(l[k]==0 for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"stock/frozen boundary")
            cl=max(abs(math.fsum(s[k][i][j] for k in ("Mu","Ms") for i in range(N))-ci[j]) for j in range(2))
            wr=abs(math.fsum([*s["U"],*s["S"],*s["H"],a["vapor_kg"]/1000,l["out"],-l["rain"],-wi]))
            er=abs(math.fsum([*s["E"],a["enthalpy_J"],l["out_J"],l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-ei]))
            req(cl<=1e-9 and wr<=1e-8 and er<=.01 and all(0<=met[k]<=v for k,v in bounds.items()),"global/local budget")
            full,rem=divmod(step,240);rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)
            sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)
            req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")
            mass=ex["mass_kg"];me=ex["mass_enthalpy_J"];sen=ex["sensible_J"];evap=math.fsum(x for x in mass if x>0);cond=math.fsum(-x for x in mass if x<0)
            req(rep["air_initial"]==old["air"] and rep["air_final"]==a and a["dry_kg"]==D and cond<=old["air"]["vapor_kg"] and a["vapor_kg"]>=0,"air identity/donor")
            av=abs(a["vapor_kg"]-old["air"]["vapor_kg"]-math.fsum(mass));ae=abs(a["enthalpy_J"]-old["air"]["enthalpy_J"]-math.fsum(me+sen))
            lw=max(abs((s["H"][i]-ex["H_before"][i])*1000+m) for i,m in zip(core,mass));le=max(abs(s["E"][i]-ex["E_before"][i]+u+v) for i,u,v in zip(core,me,sen))
            req(av<=1e-10 and ae<=.001 and lw<=1e-10 and le<=.001,"signed local exchange")
            for k,delta in zip(("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"),(evap,cond,math.fsum(me),math.fsum(sen))):
                req(abs(s["internal"][k]-old["internal"][k]-delta)<=(1e-10 if k.endswith("_kg") else .001),"internal ledger")
            req(all(math.isfinite(x) and x>=0 for key in ("U","S","H","E") for x in s[key]) and all(math.isfinite(x) and x>=0 for key in ("Mu","Ms") for rr in s[key] for x in rr),"stock")
            maxima={k:max(maxima[k],v) for k,v in zip(maxima,(cl,wr,er,av,ae,lw,le))}
            c=cy[(step-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["evap"]+=evap;c["cond"]+=cond;c["sw"]+=math.fsum(row["external"]["shortwave_J"])
            # Independent signed proposal and dry evaluation, same nominal formula.
            Ta=273.15+(old["air"]["enthalpy_J"]-old["air"]["vapor_kg"]*2.5e6)/(D*1005+old["air"]["vapor_kg"]*1850)
            q=old["air"]["vapor_kg"]/(D+old["air"]["vapor_kg"])
            dry=[]
            for j,i in enumerate(core):
                T=ex["surface_T"][j];d=T-273.15;e=.6108*math.exp(17.27*d/(d+237.3));qs=.622*e/(101.325-.378*e);prop=1.2*.0013*2*4*.1*(qs-q)
                req(abs(prop-ex["proposal_kg"][j])<=1e-12 and abs(mass[j])<=abs(prop)+1e-12 and (mass[j]==0 or mass[j]*prop>=0),"proposal/limit")
                if mass[j]>=0:req(mass[j]<=max(ex["H_before"][i]*1000-4e-5,0.)+1e-12,"liquid donor")
                req(abs(me[j]-mass[j]*(2.5e6+1850*((T if mass[j]>=0 else Ta)-273.15)))<=1e-8 and abs(sen[j]-10*4*.1*(T-Ta))<=1e-8,"enthalpy law")
                dry.append(min(1.2*.0013*2*4*.1*qs,max(ex["H_before"][i]*1000-4e-5,0.)))
            Ta_new=273.15+(a["enthalpy_J"]-a["vapor_kg"]*2.5e6)/(D*1005+a["vapor_kg"]*1850);u=Ta_new-273.15;es=.6108*math.exp(17.27*u/(u+237.3));sat=.622*es/(101.325-.378*es)
            req(273.15<Ta_new<373.15 and a["vapor_kg"]/(D+a["vapor_kg"])<=sat+1e-12,"air saturation domain")
            dsum=math.fsum(dry);req(abs(dsum-ex["dry_accepted_kg"])<=1e-12 and evap<=dsum+1e-12,"dry contrast")
            sup=1.-evap/dsum if dsum>1e-12 else None
            if sup is not None:req(abs(sup-ex["suppression"])<=1e-10,"suppression")
            streak=streak+1 if sup is not None and sup>=.01 and evap>0 else 0;best=max(best,streak)
            old=s
    req(step==270 and cy[0]["solid"]>1e-9 and cy[0]["gw"]>1e-8 and cy[0]["evap"]>1e-5 and abs(cy[0]["sw"]-5184000*len(core)/225)<=1e-6,"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    return {"steps":step,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before}
def timing(folder,limit):
    import statistics
    a=read(folder/"timings.json")[:limit];req(len(a)==limit,"timing count")
    # identical first 30 epochs; omit first five for warm start comparisons.
    q=a[5:];parts={}
    for x in q:
        req(all(math.isfinite(v) and v>=0 for v in [x["advance_s"],x["commit_s"],*x["parts_s"].values()]) and sum(x["parts_s"].values())<=x["advance_s"]+1e-6,"exclusive timing")
        for k,v in x["parts_s"].items():parts[k]=parts.get(k,0.)+v
    total=sum(x["advance_s"] for x in q)
    return {"n":len(q),"median_advance_s":statistics.median(x["advance_s"] for x in q),"median_commit_s":statistics.median(x["commit_s"] for x in q),"exclusive_parts_s":parts,"advance_sum_s":total,"unattributed_s":total-sum(parts.values())}
def main():
    start=time.monotonic()
    call("init17",["init",str(OUT/"init17")])
    call("init47",["init",str(OUT/"init47")],size=47)
    call("init47-again",["init",str(OUT/"init47-again")],size=47)
    req(read(OUT/"init47/reference.json")==read(OUT/"init47-again/reference.json"),"large init exact")
    r17=OUT/"init17/checkpoint.json";r47=OUT/"init47/checkpoint.json"
    call("reject-cross",["inspect","input.json"],r17,size=47,expect_ok=False)
    call("base",["advance","input.json",str(OUT/"base"),"--steps","30"],r17)
    call("base-profile",["advance","input.json",str(OUT/"base-profile"),"--steps","30","--profile"],r17)
    req([sha(p) for p in rows(OUT/"base")]==[sha(p) for p in rows(OUT/"base-profile")] and sha(OUT/"base/checkpoint.json")==sha(OUT/"base-profile/checkpoint.json"),"profile nonmutation")
    # historical row digests provided to coordinator only, never producer.
    historical={}
    for rel,pin in (("first","9b086363187061f5fd723ea6cacdaab03724e23d"),("phase240","51c8c661cb04c8f17e7b98e14d32fc416e380517")):
        p=ROOT/"evidence/W3/W3_1"/rel/"row-index.json";raw=p.read_bytes()
        req(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==pin,"historical index pin")
        for item in read(p).values():historical.update(item["members"])
    exact=sum(sha(p)==historical[p.name] for p in rows(OUT/"base"))
    a=OUT/"scale240";b=OUT/"scale270";rp=OUT/"replay"
    call("scale240",["advance","input.json",str(a),"--steps","240","--profile"],r47,size=47)
    call("scale270",["advance","input.json",str(b),"--steps","30","--profile"],a/"checkpoint.json",size=47)
    call("inspect240",["inspect","input.json"],a/"checkpoint.json",size=47)
    call("replay",["advance","input.json",str(rp),"--steps","30","--observe"],a/"checkpoint.json",size=47)
    counts={p.name:read(p/"attempts.json")["attempts"] for p in (OUT/"base",OUT/"base-profile",a,b,rp)}
    req(counts=={"base":30,"base-profile":30,"scale240":240,"scale270":30,"replay":30},"budget")
    req(len(rows(b))==30 and [sha(p) for p in rows(b)]==[sha(p) for p in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart exact")
    result=audit(read(OUT/"init47/reference.json"),(a,b));req(result["owner"]==read(b/"checkpoint.json")["owner"],"final owner")
    save(OUT/"result.json",{"status":"passed_limited","total_attempts":sum(counts.values()),"counts":counts,"historical_exact_rows":exact,"profile_nonmutation":True,"restart_exact":True,"timing17":timing(OUT/"base-profile",30),"timing47":timing(a,30),"wall_s":time.monotonic()-start,**result})
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("base","base-profile","scale240","scale270","replay"):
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
            idx[target.name]={"sha256":sha(target),"bytes":target.stat().st_size,"members":dig}
            tmp=folder/"row-index.tmp";save(tmp,idx);tmp.replace(folder/"row-index.json")
            for f in group:f.unlink()
        if not fs:save(folder/"row-index.json",idx)
if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
