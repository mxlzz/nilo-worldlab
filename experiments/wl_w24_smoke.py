"""W1 campaign coordinator: independent arithmetic, isolated subprocess, lossless row archive."""
import copy,hashlib,json,math,pathlib,shutil,subprocess,sys,tempfile,time,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=pathlib.Path(sys.argv[2]).resolve()
SEED=int(sys.argv[3])
PREF="evidence/P2/WL_CF_02B/live-run/retained/preflight.json"
REF="evidence/W1/W1_1R_2606120901/init/reference.json"
REF3="evidence/W3/W3_1/init/reference.json"
REFB="evidence/W1/W1_1R_2606120902/init/reference.json"
def req(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+"\n")
def call(label,args,cp=None,policy='constant',expect_ok=True):
    with tempfile.TemporaryDirectory(prefix="wl-w22-input-") as tmp:
        w=pathlib.Path(tmp);(w/"experiments").mkdir()
        for p in (ROOT/"experiments").glob("*.py"):shutil.copy2(p,w/"experiments"/p.name)
        for rel in ("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W2_2_PROTOCOLO.md","research/P2/WL_W2_4_PROTOCOLO.md","evidence/W2/W2_2_2606120902/init/reference.json","research/P3/RBD_SOURCE_MANIFEST.json","evidence/P3/RBD_SOURCE",PREF,REF,REF3,REFB):
            dst=w/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            if (ROOT/rel).is_dir():shutil.copytree(ROOT/rel,dst)
            else:shutil.copy2(ROOT/rel,dst)
        if cp is not None:shutil.copy2(cp,w/"input.json")
        files={str(p.relative_to(w)):sha(p) for p in sorted(w.rglob("*")) if p.is_file()}
        allowed={"experiments/"+p.name for p in (ROOT/"experiments").glob("*.py")}
        allowed.update(("research/P2/WL_CF_02B_PROTOCOLO.md","research/P2/WL_W1_1_PROTOCOLO.md","research/P2/WL_W3_1_PROTOCOLO.md","research/P2/WL_W2_1_PROTOCOLO.md","research/P2/WL_W2_2_PROTOCOLO.md","research/P2/WL_W2_4_PROTOCOLO.md","evidence/W2/W2_2_2606120902/init/reference.json","research/P3/RBD_SOURCE_MANIFEST.json",PREF,REF,REF3,REFB))
        allowed.update(str(p.relative_to(ROOT)) for p in (ROOT/"evidence/P3/RBD_SOURCE").rglob("*") if p.is_file())
        if cp is not None:allowed.add("input.json")
        req(set(files)==allowed,"input inventory mismatch")
        save(OUT/(label+"-inputs.json"),files)
        with (OUT/(label+".log")).open("w") as log:
            p=subprocess.run([sys.executable,*(["experiments/wl_w22_cli.py"] if policy=="constant" else ["experiments/wl_w24_cli.py","--policy",policy]),"--seed",str(SEED),*args],cwd=w,stdout=log,stderr=subprocess.STDOUT)
        if cp is not None:req(sha(w/"input.json")==files["input.json"],"input mutation")
        req((p.returncode==0)==expect_ok,label+" unexpected exit "+str(p.returncode))
def rows(folder):return sorted(folder.glob("row*.json"))
def audit(ref,folders,parent=None,control=False,end=480):
    active=True
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(ini["E"]+[ini["air"]["enthalpy_J"]])
    old=ini if parent is None else parent["state"];before=digest(old);step=old["epoch"];first=step;streak=best=0;maxima={"class":0.,"water":0.,"energy":0.,"air_kg":0.,"air_J":0.,"local_kg":0.,"local_J":0.}
    cy=[dict(solid=0.,gw=0.,evap=0.,cond=0.,sw=0.) for _ in range((end-first)//240)]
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
            c=cy[(step-first-1)//240];c["solid"]+=met["solid_gross_m3"];c["gw"]+=met["gw_gross_m3"];c["evap"]+=evap;c["cond"]+=cond;c["sw"]+=math.fsum(row["external"]["shortwave_J"])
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
            if control:
                req(met["solid_gross_m3"]==0. and all(v==0. for rr in row["accepted_class_m3"] for v in rr) and max(abs(s[k][i][g]-ini[k][i][g]) for k in ("Mu","Ms") for i in core for g in range(2))<=1e-12,"control fixed stock")
            old=s
    req(step==end and all((c["solid"]==0. if control else c["solid"]>1e-9) and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000)<=1e-6 for c in cy),"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    req((moved_up<=1e-12 and moved_down<=1e-12) if control else (moved_up>1e-4 and moved_down>1e-4),"layer activity")
    return {"steps":step,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"exposed_m3":moved_up,"buried_m3":moved_down,"mix_residual":mixerr}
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
def hydraulic(ref,folders,policy):
    p=ref["params"];core=p["core"];N=len(p["z0"]);A=p["A_m2"];dt=p["dt_s"];dx=p["dx_m"];phi=p["phi"];r=p["r"];K=p["K"]
    def links(M):
        ks=[K*(1.5/(1.+(v[1]/sum(v) if sum(v)>0 else .5)))**2 for v in M]
        return [2*ks[t]*ks[h]/(ks[t]+ks[h]) for t,h in zip(p["tail"],p["head"])]
    frozen=links(ref["state"]["Ms"]);series=[];maxima=dict(K=0.,q=0.,R=0.,h=0.,gross_fraction=0.)
    for folder in folders:
        for f in rows(folder):
            row=read(f);lx=row["layer_exchange"];b=lx["lower_b"];hh=row["gw_h_before_m"];k=links(lx["Ms_after"]) if policy=="dynamic" else frozen if policy=="fixed" else [K]*len(frozen)
            if policy!="constant":
                err=max(abs(x-y) for x,y in zip(k,row["gw_K_m_s"]));req(err<=1e-15,"K audit");maxima["K"]=max(maxima["K"],err)
            q0=[];q=[];qf=[]
            for t,h,active,kl,kf in zip(p["tail"],p["head"],p["active_gw"],k,frozen):
                g=-max(hh[t],hh[h])*(hh[h]-hh[t])/dx if active else 0.
                q0.append(K*g);q.append(kl*g);qf.append(kf*g)
            err=max(abs(x-y) for x,y in zip(q,row["gw_q_m2s"]));req(err<=1e-12,"q audit");maxima["q"]=max(maxima["q"],err)
            net=[0.]*N;demand=[0.]*N
            for t,h,v in zip(p["tail"],p["head"],q):
                vol=v*dx*dt;net[t]-=vol;net[h]+=vol;demand[t if vol>=0 else h]+=abs(vol)
            for i in core:
                h0=hh[i];a=net[i];stock=phi*A*h0
                req(demand[i]<=stock+1e-12,"gross audit")
                J=math.log1p(math.exp((h0/b[i]-1)/r)*math.expm1(a/(A*phi*b[i]*r))) if a>0 else 0.
                R=A*phi*b[i]*r*J;hn=h0+a/(A*phi)-b[i]*r*J
                er=abs(R-row["R_m3"][i]);eh=abs(hn-row["gw_h_after_m"][i]);req(er<=1e-10 and eh<=1e-12,"R/head audit")
                maxima["R"]=max(maxima["R"],er);maxima["h"]=max(maxima["h"],eh)
                if stock>0:maxima["gross_fraction"]=max(maxima["gross_fraction"],demand[i]/stock)
            gross=math.fsum(abs(x)*dx*dt for x in q0);delta=math.fsum(abs(x-y)*dx*dt for x,y in zip(q,qf))
            series.append({"epoch":row["step"],"direct_delta_m3":delta,"direct_ratio":delta/gross if gross else 0.,"gross_const_m3":gross,"return_m3":math.fsum(row["R_m3"]),"out_m3":row["metrics"]["out_m3"],"solid_m3":row["metrics"]["solid_gross_m3"]})
    return {"maxima":maxima,"series":series}
def main():
    start=time.monotonic()
    for policy in ("constant","fixed","dynamic"):
        call(policy+"-init",["init",str(OUT/(policy+"-init"))],policy=policy)
    refs={p:read(OUT/(p+"-init")/"reference.json") for p in ("constant","fixed","dynamic")}
    orig=read(ROOT/"evidence/W2/W2_2_2606120902/init/reference.json")
    req(refs["constant"]==orig and all(v["state"]==orig["state"] for v in refs.values()),"initial identity")
    call("fixture",["fixture"],policy="dynamic")
    fixture=json.loads((OUT/"fixture.log").read_text().splitlines()[-1]);req(fixture["solves"]==4,"fixture")
    for p,q in (("fixed","dynamic"),("dynamic","fixed"),("constant","dynamic"),("dynamic","constant")):
        call("cross-"+p+"-"+q,["inspect","input.json"],OUT/(p+"-init")/"checkpoint.json",policy=q,expect_ok=False)
        req("checkpoint law" in (OUT/("cross-"+p+"-"+q+".log")).read_text(),"cross rejection cause")
    folders={}
    for p in ("constant","fixed","dynamic"):
        folder=OUT/p
        call(p,["advance","input.json",str(folder),"--steps",str(450 if p=="dynamic" else 480)],OUT/(p+"-init")/"checkpoint.json",policy=p)
        folders[p]=[folder]
        if p=="dynamic":
            call("dynamic-tail",["advance","input.json",str(OUT/"dynamic-tail"),"--steps","30"],folder/"checkpoint.json",policy=p)
            folders[p].append(OUT/"dynamic-tail")
    call("replay",["advance","input.json",str(OUT/"replay"),"--steps","30","--observe"],OUT/"dynamic/checkpoint.json",policy="dynamic")
    req([sha(f) for f in rows(OUT/"dynamic-tail")]==[sha(f) for f in rows(OUT/"replay")] and sha(OUT/"dynamic-tail/checkpoint.json")==sha(OUT/"replay/checkpoint.json"),"replay exact")
    counts={f.name:read(f/"attempts.json")["attempts"] for f in [*(q for fs in folders.values() for q in fs),OUT/"replay"]};req(counts=={"constant":480,"fixed":480,"dynamic":450,"dynamic-tail":30,"replay":30},"budget")
    audits={p:audit(refs[p],fs) for p,fs in folders.items()}
    hy={p:hydraulic(refs[p],fs,p) for p,fs in folders.items()}
    save(OUT/"hydraulic.json",hy)
    cps={p:read(fs[-1]/"checkpoint.json") for p,fs in folders.items()}
    req(all(audits[p]["owner"]==cp["owner"] for p,cp in cps.items()),"final owner")
    h=hy["dynamic"]["series"];last=h[420:480]
    eligible=[x["epoch"] for x in last if x["direct_delta_m3"]>=1e-6 and x["direct_ratio"]>=.001]
    def contrast(a,b):
        x,y=cps[a]["state"],cps[b]["state"]
        d={k:math.fsum(abs(u-v) for u,v in zip(x[k],y[k])) for k in ("U","S","H")}
        return {"reserve_l1_m3":d,"total_l1_m3":math.fsum(d.values()),"max_local_m3":max(abs(u-v) for k in ("U","S","H") for u,v in zip(x[k],y[k])),"dry_out_delta_m3":math.fsum(z["out_m3"] for z in hy[a]["series"][420:480])-math.fsum(z["out_m3"] for z in hy[b]["series"][420:480]),"return_delta_m3":math.fsum(z["return_m3"] for z in hy[a]["series"])-math.fsum(z["return_m3"] for z in hy[b]["series"]),"solid_delta_m3":math.fsum(z["solid_m3"] for z in hy[a]["series"])-math.fsum(z["solid_m3"] for z in hy[b]["series"])}
    con=contrast("dynamic","fixed");gates={"direct":bool(eligible),"functional":con["total_l1_m3"]>=.001 and con["max_local_m3"]>=1e-5}
    save(OUT/"result.json",{"status":"supported_limited" if all(gates.values()) else "not_supported","gates":gates,"eligible_epochs":eligible,"counts":counts,"total_attempts":sum(counts.values()),"fixture":fixture,"replay_exact":True,"cross_rejected":4,"audits":audits,"max_direct_ratio":max(x["direct_ratio"] for x in last),"max_direct_delta_m3":max(x["direct_delta_m3"] for x in last),"dynamic_vs_fixed":con,"fixed_vs_constant":contrast("fixed","constant"),"geometry":{p:geom(cp["state"],refs[p]["params"]) for p,cp in cps.items()},"wall_s":time.monotonic()-start})
def pack():
    # Compress and verify exact per-member bytes; preserve incomplete prefix.
    for label in ("constant","fixed","dynamic","dynamic-tail","replay"):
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
                req(target.stat().st_size<95_000_000,"chunk size")
                req(zf.testzip() is None and set(zf.namelist())==set(dig) and all(hashlib.sha256(zf.read(n)).hexdigest()==h for n,h in dig.items()),"row archive")
            idx[target.name]={"sha256":sha(target),"bytes":target.stat().st_size,"members":dig}
            tmp=folder/"row-index.tmp";save(tmp,idx);tmp.replace(folder/"row-index.json")
            for f in group:f.unlink()
        if not fs:save(folder/"row-index.json",idx)
if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
