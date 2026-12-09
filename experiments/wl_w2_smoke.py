"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive."""
import copy,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=pathlib.Path(sys.argv[2]).resolve()
SEED=2606120901
PREF="evidence/P2/WL_CF_02B/live-run/retained/preflight.json"
REF="evidence/W1/W1_1R_2606120901/init/reference.json"
REF3="evidence/W3/W3_1/init/reference.json"
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def call(label,args,cp=None,seed=SEED,expect_ok=True,open_control=False):
    with tempfile.TemporaryDirectory(prefix="wl-w2-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF,REF3):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF,REF3))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,("experiments/wl_w3_cli.py" if open_control else "experiments/wl_w2_cli.py"),"--seed",str(seed),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def audit(ref,folders,active):
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(ini["E"]+[ini["air"]["enthalpy_J"]])
    before=ref["owner"];old=ini;step=0;streak=best=0;maxima={"class":0.,"water":0.,"energy":0.,"air_kg":0.,"air_J":0.,"local_kg":0.,"local_J":0.}
    cy=[dict(solid=0.,gw=0.,evap=0.,cond=0.,sw=0.)]
    moved_up=moved_down=0.;mixerr=0.
    bounds={"surface_local_m3":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-12,"water_local_m3":1e-10,"energy_local_J":.001}
    for folder in folders:
        for f in rows(folder):
            row=read(f);s=row["state"];a=s["air"];l=s["ledger"];met=row["metrics"];ex=row["air_exchange"];rep=ex["report"];step+=1
            req(row["step"]==s["epoch"]==step and row["before"]==before and row["owner"]==digest(s),"chain");before=row["owner"]
            req((active or s["Ms"]==ini["Ms"]) and s["mode"]=="active" and all(l[k]==0 for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"stock/frozen boundary")
            cl=max(abs(math.fsum(s[k][i][j] for k in ("Mu","Ms") for i in range(N))-ci[j]) for j in range(2))
            wr=abs(math.fsum([*s["U"],*s["S"],*s["H"],a["vapor_kg"]/1000,l["out"],-l["rain"],-wi]))
            er=abs(math.fsum([*s["E"],a["enthalpy_J"],l["out_J"],l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-ei]))
            req(cl<=1e-9 and wr<=1e-8 and er<=.01 and all(0<=met[k]<=v for k,v in bounds.items()),"global/local budget")
            full,rem=divmod(step,240);rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)
            sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)
            req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")
            mass=ex["mass_kg"];me=ex["mass_enthalpy_J"];sen=ex["sensible_J"];evap=math.fsum(x for x in mass if x>0);cond=math.fsum(-x for x in mass if x<0)
            req(rep["air_initial"]==old["air"] and rep["air_final"]==a and a["dry_kg"]==135. and cond<=old["air"]["vapor_kg"] and a["vapor_kg"]>=0,"air identity/donor")
            av=abs(a["vapor_kg"]-old["air"]["vapor_kg"]-math.fsum(mass));ae=abs(a["enthalpy_J"]-old["air"]["enthalpy_J"]-math.fsum(me+sen))
            lw=max(abs((s["H"][i]-ex["H_before"][i])*1000+m) for i,m in zip(core,mass));le=max(abs(s["E"][i]-ex["E_before"][i]+u+v) for i,u,v in zip(core,me,sen))
            req(av<=1e-10 and ae<=.001 and lw<=1e-10 and le<=.001,"signed local exchange")
            for k,delta in zip(("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"),(evap,cond,math.fsum(me),math.fsum(sen))):
                req(abs(s["internal"][k]-old["internal"][k]-delta)<=(1e-10 if k.endswith("_kg") else .001),"internal ledger")
            req(all(math.isfinite(x) and x>=0 for key in ("U","S","H","E") for x in s[key]) and all(math.isfinite(x) and x>=0 for key in ("Mu","Ms") for rr in s[key] for x in rr),"stock")
            maxima={k:max(maxima[k],v) for k,v in zip(maxima,(cl,wr,er,av,ae,lw,le))}
            c=cy[(step-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["evap"]+=evap;c["cond"]+=cond;c["sw"]+=math.fsum(row["external"]["shortwave_J"])
            # Independent signed proposal and dry evaluation, same nominal formula.
            Ta=273.15+(old["air"]["enthalpy_J"]-old["air"]["vapor_kg"]*2.5e6)/(135.*1005+old["air"]["vapor_kg"]*1850)
            q=old["air"]["vapor_kg"]/(135.+old["air"]["vapor_kg"])
            dry=[]
            for j,i in enumerate(core):
                T=ex["surface_T"][j];d=T-273.15;e=.6108*math.exp(17.27*d/(d+237.3));qs=.622*e/(101.325-.378*e);prop=1.2*.0013*2*4*.1*(qs-q)
                req(abs(prop-ex["proposal_kg"][j])<=1e-12 and abs(mass[j])<=abs(prop)+1e-12 and (mass[j]==0 or mass[j]*prop>=0),"proposal/limit")
                if mass[j]>=0:req(mass[j]<=max(ex["H_before"][i]*1000-4e-5,0.)+1e-12,"liquid donor")
                req(abs(me[j]-mass[j]*(2.5e6+1850*((T if mass[j]>=0 else Ta)-273.15)))<=1e-8 and abs(sen[j]-10*4*.1*(T-Ta))<=1e-8,"enthalpy law")
                dry.append(min(1.2*.0013*2*4*.1*qs,max(ex["H_before"][i]*1000-4e-5,0.)))
            Ta_new=273.15+(a["enthalpy_J"]-a["vapor_kg"]*2.5e6)/(135.*1005+a["vapor_kg"]*1850);u=Ta_new-273.15;es=.6108*math.exp(17.27*u/(u+237.3));sat=.622*es/(101.325-.378*es)
            req(273.15<Ta_new<373.15 and a["vapor_kg"]/(135.+a["vapor_kg"])<=sat+1e-12,"air saturation domain")
            dsum=math.fsum(dry);req(abs(dsum-ex["dry_accepted_kg"])<=1e-12 and evap<=dsum+1e-12,"dry contrast")
            sup=1.-evap/dsum if dsum>1e-12 else None
            if sup is not None:req(abs(sup-ex["suppression"])<=1e-10,"suppression")
            streak=streak+1 if sup is not None and sup>=.01 and evap>0 else 0;best=max(best,streak)
            if active:
                lx=row["layer_exchange"];mu=[v.copy() for v in old["Mu"]]
                for t,h,fs,accepted in zip(p["tail"],p["head"],row["raw_fs_m3"],row["accepted_class_m3"]):
                    src,dst=(t,h) if fs>=0 else (h,t)
                    for g in range(2):mu[src][g]-=accepted[g];mu[dst][g]+=accepted[g]
                req(lx["Ms_before"]==old["Ms"] and lx["S_before"]==old["S"] and lx["Ms_after"]==s["Ms"] and lx["Mu_after"]==s["Mu"],"layer parent/child")
                for i in core:
                    M=lx["Mu_before"][i];L=lx["Ms_before"][i];U=lx["U_before"][i];S=lx["S_before"][i];H=lx["H_before"][i]
                    req(max(abs(M[g]-mu[i][g]) for g in range(2))<=1e-12 and abs(U-old["U"][i]+row["release_m3"][i])<=1e-12,"layer input incidence")
                    vu,vs=sum(M),sum(L);x=.48-vu
                    if abs(x)<=1e-14:x=0.
                    req(vu>0 and vs>0 and x<vs,"donor")
                    mv=[l*x/vs if x>0 else m*x/vu for l,m in zip(L,M)]
                    w=S*x/vs if x>0 else U*x/vu
                    req(max(abs(v-z) for v,z in zip(mv,lx["solid_signed"][i]))<=1e-12 and abs(w-lx["water_signed"][i])<=1e-12,"independent transfer")
                    m2=lx["Mu_after"][i];l2=lx["Ms_after"][i];u2=lx["U_after"][i];s2=lx["S_after"][i];h2=lx["H_after"][i]
                    ru=lx["roundoff_upper"][i];rs=lx["roundoff_lower"][i]
                    err=max([abs(m2[g]-M[g]-mv[g]) for g in range(2)]+[abs(l2[g]-L[g]+mv[g]) for g in range(2)]+[abs(u2-U-w+ru),abs(s2-S+w+rs),abs(h2-H-ru-rs),abs(sum(m2)+sum(l2)-vu-vs),abs(sum(m2)-.48)])
                    req(err<=1e-12 and 0<=ru+rs<=1e-12 and min(u2,s2,h2)>=0,"mix local")
                    bb=sum(l2)/(2.4);cap=.4*4*bb
                    req(abs(bb-lx["lower_b"][i])<=1e-12 and abs(cap-lx["lower_cap"][i])<=1e-12 and u2<=.4/.6*sum(m2)+1e-14 and s2<=cap+1e-14 and s["S"][i]/1.6<=bb+1e-14,"dynamic capacity")
                    mixerr=max(mixerr,err);moved_up+=max(x,0.);moved_down+=max(-x,0.)
            old=s
    req(step==240 and all(c["solid"]>1e-9 and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000)<=1e-6 for c in cy),"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    return {"steps":step,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"exposed_m3":moved_up,"buried_m3":moved_down,"mix_residual":mixerr}
def main():
    start=time.monotonic()
    call("init",["init",str(OUT/"init")])
    cp=OUT/"init/checkpoint.json";ref=read(OUT/"init/reference.json")
    call("fixed-init",["init",str(OUT/"fixed-init")],open_control=True)
    call("reject-cross",["inspect","input.json"],OUT/"fixed-init/checkpoint.json",expect_ok=False)
    bad=OUT/"corruptions";bad.mkdir()
    for kind in ("owner","lower"):
        x=copy.deepcopy(read(cp))
        if kind=="owner":x["owner"]="0"*64
        else:x["state"]["Ms"][ref["params"]["core"][0]][0]=-1.;x["owner"]=digest(x["state"])
        f=bad/(kind+".json");save(f,x);call("reject-"+kind,["inspect","input.json"],f,expect_ok=False)
    fixed=OUT/"fixed";a=OUT/"phase210";b=OUT/"phase240";rp=OUT/"replay"
    call("fixed",["advance","input.json",str(fixed),"--steps","240"],OUT/"fixed-init/checkpoint.json",open_control=True)
    call("phase210",["advance","input.json",str(a),"--steps","210"],cp)
    call("phase240",["advance","input.json",str(b),"--steps","30"],a/"checkpoint.json")
    call("inspect210",["inspect","input.json"],a/"checkpoint.json")
    call("replay",["advance","input.json",str(rp),"--steps","30","--observe"],a/"checkpoint.json")
    counts={p.name:read(p/"attempts.json")["attempts"] for p in (fixed,a,b,rp)}
    req(counts=={"fixed":240,"phase210":210,"phase240":30,"replay":30},"budget")
    req(len(rows(b))==30 and [sha(p) for p in rows(b)]==[sha(p) for p in rows(rp)] and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart")
    ctrl=audit(read(OUT/"fixed-init/reference.json"),(fixed,),False);result=audit(ref,(a,b),True)
    req(result["owner"]==read(b/"checkpoint.json")["owner"],"final owner")
    sediment=gw=0.
    for i,(x,y) in enumerate(zip(rows(fixed),rows(a)+rows(b))):
        x,y=read(x),read(y)
        if i==0:req(x["raw_fs_m3"]==y["raw_fs_m3"] and x["accepted_class_m3"]==y["accepted_class_m3"],"first upstream identity")
        else:
            sediment+=math.fsum(abs(u-v) for X,Y in zip(x["accepted_class_m3"],y["accepted_class_m3"]) for u,v in zip(X,Y))
            gw+=math.fsum(abs(u-v) for u,v in zip(x["gw_q_m2s"],y["gw_q_m2s"]))
    core=ref["params"]["core"];s=x["state"];t=y["state"]
    fine=max(abs(s["Mu"][i][1]/sum(s["Mu"][i])-t["Mu"][i][1]/sum(t["Mu"][i])) for i in core)
    cap=max(abs(sum(s["Ms"][i])-sum(t["Ms"][i]))*.4/.6 for i in core)
    req(result["exposed_m3"]>1e-4 and result["buried_m3"]>1e-4 and fine>=.01 and cap>=1e-3 and sediment>1e-8 and gw>1e-10,"causal layer contrast")
    save(OUT/"result.json",{"status":"passed_limited","counts":counts,"total_attempts":sum(counts.values()),"restart_exact":True,"first_upstream_exact":True,"corruptions_rejected":["cross","owner","lower"],"wall_s":time.monotonic()-start,"fixed":ctrl,"contrast":{"max_fine":fine,"max_lower_capacity_m3":cap,"sediment_class_L1_m3":sediment,"gw_q_L1_m2s":gw},**result})
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("fixed","phase210","phase240","replay"):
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
