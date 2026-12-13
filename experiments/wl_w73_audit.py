"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive, W4 scale."""
import copy,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile
import wl_w73_scalar as thermal_audit
def flatE(s):return [v for rr in s['E'] for v in rr] if isinstance(s['E'][0],list) else s['E']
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
def call(label,args,cp=None,size=17,expect_ok=True,candidate=False):
    with tempfile.TemporaryDirectory(prefix="wl-w4-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W4_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W4_2_PROTOCOLO.md","research/P2/WL_W1_2_PROTOCOLO.md","research/P2/WL_W1_3_PROTOCOLO.md","research/P2/WL_W1_4_PROTOCOLO.md","research/P2/WL_W4_3_PROTOCOLO.md","evidence/W4/W4_2/init47/reference.json","evidence/W1/W1_2/baseline-init/reference.json","evidence/W1/W1_2/candidate-init/reference.json","evidence/W1/W1_3/baseline-init/reference.json","evidence/W1/W1_3/candidate-init/reference.json","research/P2/WL_W2_2_PROTOCOLO.md","evidence/W1/W1_1R_2606120902/init/reference.json","evidence/W2/W2_2_2606120902/init/reference.json","evidence/W2/W2_1/init/reference.json","evidence/W4/W4_1/init47/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,"experiments/wl_w43_cli.py","--seed",str(SEED),"--regime",("candidate" if candidate else "baseline"),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def audit(ref,folders,parent=None,control=False,end=480):
    active=True
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);D=p["air"]["dry_kg"];ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(flatE(ini)+[ini["air"]["enthalpy_J"]]);thermal=isinstance(ini["E"][0],list);thermal_max=vertical=sensible=stability=0.
    old=ini if parent is None else parent["state"];before=digest(old);step=old["epoch"];first=step;streak=best=0;maxima={"class":0.,"water":0.,"energy":0.,"air_kg":0.,"air_J":0.,"local_kg":0.,"local_J":0.}
    cy=[dict(solid=0.,gw=0.,evap=0.,cond=0.,sw=0.) for _ in range((end-first+239)//240)]
    moved_up=moved_down=0.;cycle_up=cycle_down=0.;mixerr=0.
    bounds={"surface_local_m3":1e-10,"raw_exner_m3":1e-10,"accepted_exner_m3":1e-10,"gw_local_m3":1e-12,"water_local_m3":1e-10,"energy_local_J":.001}
    for folder in folders:
        for f in rows(folder):
            row=read(f);s=row["state"];a=s["air"];l=s["ledger"];met=row["metrics"];ex=row["air_exchange"];rep=ex["report"];step+=1
            req(row["step"]==s["epoch"]==step and row["before"]==before and row["owner"]==digest(s),"chain");before=row["owner"]
            req((active or s["Ms"]==ini["Ms"]) and s["mode"]=="active" and all(l[k]==0 for k in ("sensible_in_J","sensible_out_J","vapor_kg","vapor_latent_J","vapor_sensible_J")),"stock/frozen boundary")
            cl=max(abs(math.fsum(s[k][i][j] for k in ("Mu","Ms") for i in range(N))-ci[j]) for j in range(2))
            wr=abs(math.fsum([*s["U"],*s["S"],*s["H"],a["vapor_kg"]/1000,l["out"],-l["rain"],-wi]))
            er=abs(math.fsum([*flatE(s),a["enthalpy_J"],l["out_J"],l["longwave_out_J"],-l["rain_J"],-l["shortwave_J"],-l["longwave_in_J"],-ei]))
            req(cl<=1e-9 and wr<=1e-8 and er<=.01 and all(0<=met[k]<=v for k,v in bounds.items()),"global/local budget")
            full,rem=divmod(step,240);rain=(full*6480+72*min(rem,60)+36*max(0,min(rem-120,60)))/3.6e6*p["dt_s"]*p["A_m2"]*len(core)
            sw=(full*120+min(rem,120))*.8*600*p["A_m2"]*p["dt_s"]*len(core)
            req(abs(l["rain"]-rain)<=1e-10 and abs(l["shortwave_J"]-sw)<=1e-6,"forcing")
            mass=ex["mass_kg"];me=ex["mass_enthalpy_J"];sen=ex["sensible_J"];evap=math.fsum(x for x in mass if x>0);cond=math.fsum(-x for x in mass if x<0)
            req(rep["air_initial"]==old["air"] and rep["air_final"]==a and a["dry_kg"]==D and cond<=old["air"]["vapor_kg"] and a["vapor_kg"]>=0,"air identity/donor")
            av=abs(a["vapor_kg"]-old["air"]["vapor_kg"]-math.fsum(mass));ae=abs(a["enthalpy_J"]-old["air"]["enthalpy_J"]-math.fsum(me+sen))
            lw=max(abs((s["H"][i]-ex["H_before"][i])*1000+m) for i,m in zip(core,mass));le=max(abs((row["thermal"]["E_air_top"][i] if thermal else s["E"][i])-ex["E_before"][i]+u+v) for i,u,v in zip(core,me,sen))
            req(av<=1e-10 and ae<=.001 and lw<=1e-10 and le<=.001,"signed local exchange")
            for k,delta in zip(("evaporated_kg","condensed_kg","mass_enthalpy_J","sensible_J"),(evap,cond,math.fsum(me),math.fsum(sen))):
                req(abs(s["internal"][k]-old["internal"][k]-delta)<=(1e-10 if k.endswith("_kg") else .001),"internal ledger")
            req(all(math.isfinite(x) and x>=0 for key in ("U","S","H") for x in s[key]) and all(math.isfinite(x) and x>=0 for x in flatE(s)) and all(math.isfinite(x) and x>=0 for key in ("Mu","Ms") for rr in s[key] for x in rr),"stock")
            maxima={k:max(maxima[k],v) for k,v in zip(maxima,(cl,wr,er,av,ae,lw,le))}
            c=cy[(step-first-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["evap"]+=evap;c["cond"]+=cond;c["sw"]+=math.fsum(row["external"]["shortwave_J"])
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
                    if step<=240:cycle_up+=max(x,0.);cycle_down+=max(-x,0.)
            if control:
                req(met["solid_gross_m3"]==0. and all(v==0. for rr in row["accepted_class_m3"] for v in rr) and max(abs(s[k][i][g]-ini[k][i][g]) for k in ("Mu","Ms") for i in core for g in range(2))<=1e-12,"control fixed stock")
            sensible+=math.fsum(abs(x) for x in sen)
            if thermal:
                v=thermal_audit.audit_row(p,old,row);thermal_max=max(thermal_max,v["max_layer_energy_residual_J"]);vertical+=v["vertical_abs_J"];stability=max(stability,v["stability"])
            old=s
    req(step==end and all((c["solid"]==0. if control else c["solid"]>1e-9) and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    req((moved_up<=1e-12 and moved_down<=1e-12) if control else (cycle_up>1e-4 and cycle_down>1e-4),"layer activity")
    return {"steps":step,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"exposed_m3":moved_up,"buried_m3":moved_down,"mix_residual":mixerr,"cycle1_exposed_m3":cycle_up,"cycle1_buried_m3":cycle_down,"sensible_abs_J":sensible,"vertical_abs_J":vertical,"max_layer_energy_residual_J":thermal_max,"max_stability":stability}
def geom(s,p):
    import heapq
    core=set(p["core"]);z=p["z0"].copy();n=len(z);A=p["A_m2"];phi=p["phi"]
    for i in core:z[i]=sum(s["Mu"][i]+s["Ms"][i])/((1-phi)*A)
    adj=[[] for _ in z]
    for t,h,a in zip(p["tail"],p["head"],p["active_surface"]):
        if a:adj[t].append(h);adj[h].append(t)
    outlets={j for i in core for j in adj[i] if j not in core};req(len(outlets)==1,"outlet")
    j=next(iter(outlets));e=[math.inf]*n;e[j]=z[j];heap=[(z[j],j)]
    while heap:
        v,i=heapq.heappop(heap)
        if v!=e[i]:continue
        for j in adj[i]:
            w=max(v,z[j])
            if w<e[j]:e[j]=w;heapq.heappush(heap,(w,j))
    req(all(math.isfinite(e[i]) for i in core),"connected")
    c=[A*max(e[i]-z[i],0.) for i in sorted(core)]
    return {"capacity_m3":math.fsum(c),"below_spill_m3":math.fsum(min(s["H"][i],v) for i,v in zip(sorted(core),c)),"surface_m3":math.fsum(s["H"]),"out_m3":s["ledger"]["out"],"z":z}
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
    call("baseline-init",["init",str(OUT/"baseline-init")])
    call("candidate-init",["init",str(OUT/"candidate-init")],candidate=True)
    call("candidate-init-again",["init",str(OUT/"candidate-init-again")],candidate=True)
    br,cr=(read(OUT/x/"reference.json") for x in ("baseline-init","candidate-init"))
    bc,cc=(OUT/x/"checkpoint.json" for x in ("baseline-init","candidate-init"))
    req(cr==read(OUT/"candidate-init-again/reference.json") and sha(cc)==sha(OUT/"candidate-init-again/checkpoint.json"),"candidate initialization exact")
    original=read(ROOT/"evidence/W4/W4_2/init47/reference.json")
    req(br["params"]["theta"]==1. and {**br["params"],"theta":.8}==original["params"] and br["state"]==original["state"] and br["owner"]==original["owner"] and br["params_sha256"]==digest(br["params"]),"historical init except theta")
    req(cr["params"]["theta"]==1. and cr["params_sha256"]==digest(cr["params"]),"candidate theta")
    call("baseline-init-again",["init",str(OUT/"baseline-init-again")])
    req(br==read(OUT/"baseline-init-again/reference.json") and sha(bc)==sha(OUT/"baseline-init-again/checkpoint.json"),"baseline initialization exact")
    old=ROOT/"evidence/W4/W4_2/init47/checkpoint.json"
    req(hashlib.sha1(b"blob "+str(old.stat().st_size).encode()+b"\0"+old.read_bytes()).hexdigest()=="c98d3872b56ac767a1d30f4f9c055f92c7714842","historical checkpoint pin")
    for label,mode in (("historical-base-rejected",False),("historical-candidate-rejected",True)):
        call(label,["inspect","input.json"],old,candidate=mode,expect_ok=False)
        req("checkpoint law" in (OUT/(label+".log")).read_text(),"historical rejection reason")
    bp,cp=br["params"],cr["params"];b,c=br["state"],cr["state"];core=bp["core"];n=len(bp["z0"]);size=bp["shape"][0]
    req(size==47 and len(core)==2025 and cp["core"]==core and bp["air"]["dry_kg"]==cp["air"]["dry_kg"]==1215.,"core")
    allowed={"generator","noise_m","z0","lower_b_m","lower_capacity_representable_m3"}
    req(set(bp)==set(cp) and all(bp[k]==cp[k] for k in bp if k not in allowed),"unchanged params")
    req(set(b)==set(c) and all(b[k]==c[k] for k in b if k not in ("Ms","S","E")),"unchanged initial state")
    req(all(bp["z0"][i]==cp["z0"][i] for i in range(n) if i not in core),"halo")
    groups=[[j for j,i in enumerate(core) if (i%size<=size//2)==left] for left in (True,False)]
    r=bp["noise_m"];delta=r.copy()
    for g in groups:
        mean=math.fsum(r[j] for j in g)/len(g)
        for j in g:delta[j]-=mean
    factor=.36/max(abs(v) for v in delta);delta=[x*factor for x in delta]
    actual=[cp["z0"][i]-bp["z0"][i] for i in core]
    req(max(abs(a-d) for a,d in zip(actual,delta))<=1e-12,"independent generator")
    sums=[math.fsum(actual[j] for j in g) for g in groups]
    req(all(abs(x)<=1e-12 for x in sums),"group sums")
    classes=[math.fsum(c[k][i][j]-b[k][i][j] for k in ("Mu","Ms") for i in core) for j in range(2)]
    water=math.fsum(c[k][i]-b[k][i] for k in ("H","S","U") for i in core)
    energy=math.fsum(c["E"][i]-b["E"][i] for i in core)
    req(max(map(abs,classes))<=1e-9 and abs(water)<=1e-8 and abs(energy)<=.01 and min(cp["lower_b_m"][i] for i in core)>0,"inventory")
    def slope(p):
        return max(abs(p["z0"][t]-p["z0"][h])/p["dx_m"] for t,h,a in zip(p["tail"],p["head"],p["active_surface"]) if a and t in core and h in core)
    initial={"baseline":geom(b,bp),"candidate":geom(c,cp)}
    call("baseline-inspect",["inspect","input.json"],bc)
    call("candidate-inspect",["inspect","input.json"],cc,candidate=True)
    for label,path,mode in (("cross-base-candidate",bc,True),("cross-candidate-base",cc,False)):
        call(label,["inspect","input.json"],path,candidate=mode,expect_ok=False)
        req("checkpoint law" in (OUT/(label+".log")).read_text(),"cross rejection reason")
    save(OUT/"preflight.json",{"status":"passed","group_delta_m":sums,"class_delta_m3":classes,"water_delta_m3":water,"energy_delta_J":energy,"max_delta_m":max(map(abs,actual)),"slope":{"baseline":slope(bp),"candidate":slope(cp)},"geometry":initial})
    base,a,b2,rp=(OUT/x for x in ("baseline","candidate","candidate-tail","replay"))
    call("baseline",["advance","input.json",str(base),"--steps","240"],bc)
    call("candidate",["advance","input.json",str(a),"--steps","210"],cc,candidate=True)
    fork=a/"checkpoint.json"
    call("candidate-tail",["advance","input.json",str(b2),"--steps","30"],fork,candidate=True)
    call("inspect210",["inspect","input.json"],fork,candidate=True)
    call("replay",["advance","input.json",str(rp),"--steps","30","--observe"],fork,candidate=True)
    counts={p.name:read(p/"attempts.json")["attempts"] for p in (base,a,b2,rp)}
    req(counts=={"baseline":240,"candidate":210,"candidate-tail":30,"replay":30},"attempt budget")
    req(len(rows(b2))==len(rows(rp))==30 and [sha(p) for p in rows(b2)]==[sha(p) for p in rows(rp)] and sha(b2/"checkpoint.json")==sha(rp/"checkpoint.json"),"restart exact")
    corrupt=read(fork);corrupt["state"]["H"][core[0]]+=.001;bad=OUT/"corrupt.json";save(bad,corrupt)
    call("corrupt-rejected",["inspect","input.json"],bad,candidate=True,expect_ok=False)
    req("checkpoint integrity" in (OUT/"corrupt-rejected.log").read_text(),"corruption rejection")
    audits={"baseline":audit(br,(base,),end=240),"candidate":audit(cr,(a,b2),end=240)}
    finals={"baseline":read(base/"checkpoint.json"),"candidate":read(b2/"checkpoint.json")}
    req(all(audits[k]["owner"]==v["owner"] for k,v in finals.items()),"final owner")
    geometry={k:geom(v["state"],(bp if k=="baseline" else cp)) for k,v in finals.items()}
    dry={"baseline":math.fsum(read(f)["metrics"]["out_m3"] for f in rows(base)[180:]),"candidate":math.fsum(read(f)["metrics"]["out_m3"] for f in rows(a)[180:]+rows(b2))}
    capdelta=geometry["candidate"]["capacity_m3"]-geometry["baseline"]["capacity_m3"]
    drydelta=dry["candidate"]-dry["baseline"]
    gates={"export":abs(drydelta)>=max(.01,.01*dry["baseline"]),"capacity":abs(capdelta)>=.1}
    evolution={k:{"capacity_change_m3":geometry[k]["capacity_m3"]-initial[k]["capacity_m3"],"max_dz_m":max(abs(x-y) for x,y in zip(geometry[k]["z"],initial[k]["z"]))} for k in geometry}
    save(OUT/"result.json",{"status":"supported_limited" if all(gates.values()) else "not_supported","gates":gates,"counts":counts,"total_attempts":sum(counts.values()),"restart_exact":True,"audits":audits,"initial_geometry":initial,"final_geometry":geometry,"evolution":evolution,"dry_export_m3":dry,"dry_delta_m3":drydelta,"capacity_delta_m3":capdelta,"wall_s":time.monotonic()-start})
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("baseline","candidate","candidate-tail","replay"):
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
