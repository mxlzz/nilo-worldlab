"""W8.2: complete second forcing cycle, new physical rows and original persistent workspace."""
from wl_w53_smoke import *
import wl_w81_smoke as w81
import wl_w43_smoke as w43
import inspect
PARENT=ROOT/"evidence/W8/W8_1R"
HIST=ROOT/"evidence/W5/W5_3/science"
REF=ROOT/"evidence/W4/W4_3/candidate-init/reference.json"
CP0=ROOT/"evidence/W5/W5_3/fresh-science/checkpoint.json"
CP240=ROOT/"evidence/W4/W4_3/candidate-tail/checkpoint.json"
LAW=w81.LAW

def audit(ref,folders,parent=None,control=False,end=480):
    active=True
    p=ref["params"];ini=ref["state"];core=p["core"];N=len(p["z0"]);D=p["air"]["dry_kg"];ci=[math.fsum(ini[k][i][j] for k in ("Mu","Ms") for i in range(N)) for j in range(2)]
    wi=math.fsum(ini["U"]+ini["S"]+ini["H"]);ei=math.fsum(ini["E"]+[ini["air"]["enthalpy_J"]])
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
                    if step<=first+240:cycle_up+=max(x,0.);cycle_down+=max(-x,0.)
            if control:
                req(met["solid_gross_m3"]==0. and all(v==0. for rr in row["accepted_class_m3"] for v in rr) and max(abs(s[k][i][g]-ini[k][i][g]) for k in ("Mu","Ms") for i in core for g in range(2))<=1e-12,"control fixed stock")
            old=s
    req(step==end and all((c["solid"]==0. if control else c["solid"]>1e-9) and c["gw"]>1e-8 and c["evap"]>1e-5 and abs(c["sw"]-5184000*len(core)/225)<=1e-6 for c in cy[:1]),"activity")
    req(best>=10 and old["air"]["vapor_kg"]>0,"finite feedback")
    req((moved_up<=1e-12 and moved_down<=1e-12) if control else (cycle_up>1e-4 and cycle_down>1e-4),"layer activity")
    return {"steps":step,"cycles":cy,"max_residuals":maxima,"suppression_streak":best,"air_final":old["air"],"owner":before,"exposed_m3":moved_up,"buried_m3":moved_down,"mix_residual":mixerr,"cycle1_exposed_m3":cycle_up,"cycle1_buried_m3":cycle_down}

def verify_manifest(folder):
    manifest=folder/"manifest.sha256";req(blob(manifest)=="9f672ef6e00760f7d6a20ac81ce4e8fa1a726173","W8.1 manifest pin")
    entries={l[66:]:l[:64] for l in manifest.read_text().splitlines()}
    files={str(p.relative_to(ROOT)) for p in folder.rglob("*") if p.is_file() and p!=manifest}
    req(len(entries)==313 and set(entries)==files and all(sha(ROOT/p)==h for p,h in entries.items()),"W8.1 manifest integrity")
    return entries

def extract_prefix(dest,expected):
    index=HIST/"row-index.json";req(blob(index)=="71ab02fa08be2879dd61897d1993fce436d8d967","science index pin")
    manifest=ROOT/"evidence/W5/W5_3/manifest.sha256";req(blob(manifest)=="2536aefaae296a76a47620e252a28a291886e523","science manifest pin")
    m={l[66:]:l[:64] for l in manifest.read_text().splitlines()};req(m[str(index.relative_to(ROOT))]==sha(index),"index integrity")
    idx=read(index);req(len(idx)==2 and sum(v["bytes"] for v in idx.values())==32740390,"prefix archive size")
    dest.mkdir();seen=set()
    for name,v in idx.items():
        z=HIST/name;req(z.stat().st_size==v["bytes"] and sha(z)==v["sha256"]==m[str(z.relative_to(ROOT))],"prefix archive digest")
        with zipfile.ZipFile(z) as f:
            req(f.testzip() is None and len(f.namelist())==len(v["members"]) and set(f.namelist())==set(v["members"]),"prefix ZIP population")
            for n,h in v["members"].items():
                req(n not in seen and n in {f"row{k:04d}.json" for k in range(241,271)},"prefix row name")
                raw=f.read(n);req(hashlib.sha256(raw).hexdigest()==h==expected[n],"prefix row digest")
                (dest/n).write_bytes(raw);seen.add(n)
    req(seen=={f"row{k:04d}.json" for k in range(241,271)},"prefix population")

def compare_extended(w,science,initial,expected,prefix,terminal):
    cp=read(w/"checkpoint.json");req(cp["epoch"]==terminal and cp["law_sha256"]==digest(cp["law"])==LAW,"terminal law")
    req(set(p.name for p in (w/"receipts").iterdir())=={f"{k:04d}.json" for k in range(1,terminal+1)} and not (w/"checkpoint.json.tmp").exists(),"receipt population/pending")
    req(all(sha(w/p)==h for p,h in prefix.items()),"prior receipts/anchor mutation")
    prev=initial["owner"]
    for k in range(271,terminal+1):
        f=science/f"row{k:04d}.json";row=read(f);v=receipt(w/"receipts"/f"{k:04d}.json")
        env={"state":row["state"],"epoch":k,"owner":row["owner"],"law":initial["law"],"law_sha256":LAW}
        req(v["epoch"]==k and v["before"]==prev==row["before"] and v["owner"]==row["owner"]==digest(row["state"]) and v["row_sha256"]==sha(f) and v["row_bytes"]==f.stat().st_size and v["checkpoint_bytes"]==len(encode(env)),"new receipt/row exact")
        prev=v["owner"]
    req(cp["owner"]==prev==digest(cp["state"]) and (w/"checkpoint.json").read_bytes()==encode(env),"checkpoint bytes")
    if terminal==480:req(sha(w/"checkpoint.json")==sha(science/"checkpoint.json"),"CP480 exact")
    return {"epoch":terminal,"new_rows_exact":terminal-270,"owner":prev,"checkpoint_sha256":sha(w/"checkpoint.json"),"prior_receipts_exact":270}

def main():
    start=time.monotonic();res={"status":"inconclusive","physical_law_changed":False}
    try:
        req(inspect.getsource(audit)==inspect.getsource(w43.audit).replace("if step<=240:","if step<=first+240:"),"audit adaptation")
        verify_manifest(PARENT)
        req(blob(CP0)=="1351c57572425ad0a227b1bd3edaec9ed7baa153" and blob(CP240)=="a960d4eb7f107ef91773e4d7bfb2f705e0eedfce" and blob(REF)=="76294424ba0ba470f5f22fc8a073e329785c8c70","initial pins")
        src=PARENT/"world";parent=src/"checkpoint.json";req(blob(parent)=="a81202d676167c8e28d54929d71519f03f5519bc","CP270 pin")
        initial=read(parent);expected=w81.manifests()
        req(w81.check_receipts(src,expected,270,read(CP0))["rows_equal"]==270,"historical receipt hashes")
        w=OUT/"world";shutil.copytree(src,w)
        prefix={str(p.relative_to(w)):sha(p) for p in [w/"anchor.json",*(w/"receipts").iterdir()]}
        req(len(prefix)==271 and sha(w/"checkpoint.json")==sha(parent),"workspace copy")
        w81.test_query(w,REF,270,True)
        with tempfile.TemporaryDirectory(prefix="wl-w82-prefix-") as tmp:
            prev=pathlib.Path(tmp)/"prefix";extract_prefix(prev,expected)
            req(read(prev/"row0270.json")["state"]==initial["state"],"prefix terminal")
            res["G0"]=True;save(OUT/"partial.json",res)
            science=OUT/"science";call("science",["advance","input.json",str(science),"--steps","210"],parent,original=True)
            req(read(science/"attempts.json")["attempts"]==210 and len(rows(science))==210,"science attempt budget")
            reference=read(REF);aud=audit(reference,(prev,science),parent=read(CP240),end=480)
            final=read(science/"checkpoint.json");req(aud["owner"]==final["owner"] and final["epoch"]==480 and final["law_sha256"]==LAW,"science terminal identity")
            geom={str(k):{key:v for key,v in w43.geom(st,reference["params"]).items() if key!="z"} for k,st in [(240,read(CP240)["state"]),(270,initial["state"]),(480,final["state"])]}
            res.update(G1=True,audit=aud,geometry=geom,dry_export_m3=math.fsum(read(f)["metrics"]["out_m3"] for f in rows(science) if int(f.stem[3:])>=421))
            save(OUT/"partial.json",res)
            for target,count in [(360,90),(480,120)]:
                a=OUT/f"attempts-{target}.json";args=["run",str(w),str(a),"--target",str(target)]
                if target==480:args+=["--observe"]
                call("run-"+str(target),args,op=True)
                att=read(a);req(att["attempts"]==count and att["start"]==target-count and att["removed_pending"]==[],"operational attempt budget")
                shutil.copy2(w/"checkpoint.json",OUT/f"CP{target}.json")
                res[str(target)]=compare_extended(w,science,initial,expected,prefix,target)
                w81.test_query(w,REF,target)
                save(OUT/"partial.json",res)
            res.update(G2=True,status="passed_limited")
        verify_manifest(PARENT)
    except Exception as exc:
        import traceback
        res["status"]="inconclusive";res["error"]=str(exc);(OUT/"error.log").write_text(traceback.format_exc())
    files=[OUT/"science/attempts.json",OUT/"attempts-360.json",OUT/"attempts-480.json"]
    res["attempts"]={str(p.relative_to(OUT)):read(p)["attempts"] for p in files if p.exists()};res["total_attempts"]=sum(res["attempts"].values());res["wall_s"]=time.monotonic()-start
    save(OUT/"result.json",res);req(res["total_attempts"]<=420,"attempt cap");req(res["status"]=="passed_limited" and res["total_attempts"]==420,"W8.2 incomplete")

if __name__=="__main__":
    if sys.argv[1]=="run":main()
    elif sys.argv[1]=="pack":pack()
    else:raise ValueError("command")
