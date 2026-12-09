"""CF02C independent event and row audit, no physical provider or advances."""
import pathlib,sys,json,math,time,traceback
import numpy as np
import wl_cf02_archive as arc
from wl_cf02b_row_audit import row_checker,read,sha,digest,req,vec,maxabs
from wl_cf02b_audit import restore,KINDS
import wl_cf02_geometry as g
P=pathlib.Path("evidence/P2/WL_CF_02C")
A=pathlib.Path("evidence/P2/WL_CF_02B/live-run/retained")
MODEL=pathlib.Path("experiments/wl_cf02c_stratified.py")
PROTOCOL=pathlib.Path("research/P2/WL_CF_02C_PROTOCOLO.md")
OWNER="bc212ee28f02810cd6407ad969276674043e1666996f446ff9089b006fda99c4"
ARMS=("reference","opening","sham")
V=vec([.08074530576943341,.03925469423056659])
def geometry(st,p):
    c=np.zeros(len(p["z0"]),bool);c[p["core"]]=True
    z=np.where(c,(vec(st["Mu"])+vec(st["Ms"])).sum(axis=1)/((1-p["phi"])*p["A_m2"]),p["z0"])
    status=np.where(c,0,4);status[8]=1
    o={"shape":[17,17],"dx_m":p["dx_m"],"z":z.tolist(),"H_m3":st["H"],"status":status.tolist()}
    h=digest(st);query=g.geom.query(o);result=g.check(o,query);req(digest(st)==h,"geometry mutation")
    return {"owner":h,"input":o,"geometry":result,"ledger":st["ledger"]}
def event_check(parent,st,e,arm,p):
    req(e["label"]==arm and e["parent_owner"]==digest(parent)==OWNER and e["owner"]==digest(st),"event hash")
    if arm=="reference":
        req(st==parent and e["moved_m3"]==0,"reference identity");return
    i={"opening":25,"sham":59}[arm];j=42
    req(e["donor"]==i and e["receiver"]==j and e["class_m3"]==V.tolist() and e["clock_increment"]==0 and abs(e["moved_m3"]-.12)<=1e-15,"event definition")
    req(set(st)==set(parent) and all(st[k]==parent[k] for k in st if k not in ("Mu","E")),"unchanged owner fields")
    old=vec(parent["Mu"]);new=vec(st["Mu"]);d=new-old;expected=np.zeros_like(d);expected[i]=-V;expected[j]=V
    req(maxabs(d-expected)<=1e-14 and maxabs(d.sum(axis=0))<=1e-9,"class event")
    same=np.ones(len(old),bool);same[[i,j]]=False
    req(np.array_equal(new[same],old[same]) and np.array_equal(vec(st["E"])[same],vec(parent["E"])[same]),"untouched cells")
    den=p["CS"]*math.fsum(parent["Mu"][i]+parent["Ms"][i])+p["CW"]*math.fsum(parent[k][i] for k in ("U","S","H"))
    T=p["TR"]+parent["E"][i]/den;Q=p["CS"]*math.fsum(V)*(T-p["TR"])
    de=vec(st["E"])-vec(parent["E"]);ee=np.zeros_like(de);ee[i]=-Q;ee[j]=Q
    req(abs(e["sensible_J"]-Q)<=.001 and maxabs(de-ee)<=.001 and abs(math.fsum(de))<=.01,"sensible energy event")
def p0check(folder):
    cp=read(A/"live/checkpoint720.json");parent=cp["state"];ref=read(A/"preflight.json");p=ref["params"]
    l=cp["law"]
    req(cp["owner"]==digest(parent)==OWNER and cp["epoch"]==720 and cp["law_sha256"]==digest(l) and l["params_sha256"]==ref["params_sha256"] and l["model_sha256"]==sha(pathlib.Path("experiments/wl_cf02b_stratified.py")) and l["protocol_sha256"]==sha(pathlib.Path("research/P2/WL_CF_02B_PROTOCOLO.md")) and l["parent_owner"]=="598450085bb5be1803a0af66453349de26886afe3e6ae16472ccfda561684d47","parent envelope")
    chk,_=row_checker(ref);chk(parent,720,"active");geo={};report=read(folder/"result.json")
    req(report["status"]=="passed" and report["physical_advances"]==0 and report["corruption_rejected"],"P0 producer")
    old=read(pathlib.Path("evidence/P2/WL_CF_02B/audit/geometry.json"))["live"]["720"]
    req(report["mask"]==old["geometry"]["mask"] and len(report["mask"])==36,"common mask")
    for arm in ARMS:
        a=read(folder/(arm+".json"));st=a["state"];event_check(parent,st,a["event"],arm,p);chk(st,720,"active")
        geo[arm]=geometry(st,p)
        req(geo[arm]["input"]==a["geometry"]["input"] and geo[arm]["geometry"]==a["geometry"]["geometry"] and geo[arm]["owner"]==a["geometry"]["owner"],"geometry readback")
    def cap(n):return geo[n]["geometry"]["capacity_m3"]
    def escape(n,i):return geo[n]["input"]["z"][i]+geo[n]["geometry"]["depth"][i]
    req(abs(cap("reference")-old["geometry"]["capacity_m3"])<=1e-12 and cap("opening")<=.75*cap("reference") and abs(cap("sham")-cap("reference"))<=.05*cap("reference"),"capacity manipulation")
    req(all(escape("reference",i)-escape("opening",i)>=.04 and abs(escape("reference",i)-escape("sham",i))<=1e-12 for i in (24,26)),"escape manipulation")
    # Prove independent rejection of hash, event delta and parent-law tampering via same predicates.
    import copy
    a=read(folder/"opening.json");bad=copy.deepcopy(a);bad["state"]["Mu"][25][0]+=.001;bad["event"]["owner"]=digest(bad["state"])
    rejected=[]
    for label,st,e in (("delta",bad["state"],bad["event"]),("owner",a["state"],{**a["event"],"owner":"0"*64}),("parent",a["state"],{**a["event"],"parent_owner":"0"*64})):
        try:event_check(parent,st,e,"opening",p)
        except ValueError:rejected.append(label)
        else:raise ValueError("bad event accepted "+label)
    req(digest({**l,"seed":0})!=cp["law_sha256"],"law corruption")
    return {"status":"passed","physical_advances":0,"rejected":rejected+["law"],"capacities":{n:cap(n) for n in ARMS},"mask":report["mask"]}
def main(out):
    start=time.monotonic();r={"status":"inconclusive","physical_advances":0,"cases":{}}
    try:
        g.verify_source();p0=P/"first-run/p0";r["p0"]=p0check(p0);mask=r["p0"]["mask"]
        roots={n:out/"restored"/n for n in (*ARMS,"replay")}
        source={"reference":P/"first-run/reference","opening":P/"first-run/opening","sham":P/"sham-run/sham","replay":P/"first-run/replay"}
        members={n:restore(source[n]/"retained",p) for n,p in roots.items()}
        req(members=={"reference":723,"opening":720,"sham":720,"replay":90},"population")
        ref=read(roots["reference"]/"preflight.json");req(all(read(p/"preflight.json")==ref for p in roots.values()),"references")
        old=read(A/"preflight.json");p=ref["params"];req(ref["state"]==old["state"] and ref["owner"]==old["owner"] and {**p,"steps":720}==old["params"],"origin/params")
        check,rowcheck=row_checker(ref)
        def row(arm,k,case="live"):return read(roots[arm]/case/f"row{k:03d}.json")
        def state(arm,k):return row(arm,k)["state"] if k!=720 else read(roots[arm]/"live/initial.json")
        def law(st):return {"seed":p["seed"],"params_sha256":ref["params_sha256"],"model_sha256":sha(MODEL),"protocol_sha256":sha(PROTOCOL),"mode":st["mode"],"K":p["K"],"parent_epoch":st["epoch"],"parent_owner":digest(st),"dt_s":p["dt_s"]}
        def cpcheck(cp,st,l):req(cp=={"state":st,"owner":digest(st),"epoch":st["epoch"],"law":l,"law_sha256":digest(l)},"checkpoint")
        common=np.zeros(len(p["z0"]),bool);common[mask]=True;tail=np.asarray(p["tail"]);head=np.asarray(p["head"])
        direction=common[head].astype(int)-common[tail].astype(int);cross=direction!=0
        budget={};geos={}
        for arm,case,first,last in [(n,"live",720,960) for n in ARMS]+[("reference","observed",840,841),("replay","replay",930,960)]:
            folder=roots[arm]/case;prev=read(folder/"initial.json");check(prev,first,"active");key=arm if case=="live" else case
            if case=="live":
                ev=read(p0/(arm+".json"));req(prev==ev["state"] and read(roots[arm]/"intervention.json")==ev["event"],"event lineage")
            else:req(prev==state("reference",first),"branch parent")
            l=read(folder/"law.json");req(l==law(prev),"law identity")
            maxima={};r["cases"][key]={"audited":0,"max":maxima};series=[];cum=0.
            for k in range(first+1,last+1):
                rr=row(arm,k,case);st=rr["state"]
                with np.load(folder/f"capture{k:03d}.npz",allow_pickle=False) as x:rowcheck(prev,rr,x,False,"active",maxima)
                if case=="live":
                    phase=(k-1)%240+1;rain=(72. if phase<=60 else 36. if 121<=phase<=180 else 0.)/3.6e6*p["dt_s"]*p["A_m2"]*len(mask)
                    terms={"rain":rain,"release":math.fsum(rr["release_m3"][i] for i in mask),"I":math.fsum(rr["I_m3"][i] for i in mask),"O":math.fsum(rr["O_m3"][i] for i in mask),"vapor":math.fsum(rr["external"]["vapor_kg"][i] for i in mask)/p["external"]["rho_water"],"net_cross":math.fsum((vec(st["q"])[cross]*p["dx_m"]*p["dt_s"]*direction[cross]).tolist())}
                    H=math.fsum(st["H"][i] for i in mask);delta=H-math.fsum(prev["H"][i] for i in mask)
                    resid=delta-(terms["rain"]+terms["release"]-terms["I"]+terms["O"]-terms["vapor"]+terms["net_cross"])
                    req(abs(resid)<=len(mask)*1e-10,"mask local")
                    cum+=resid
                    series.append({"step":k,"H_mask_m3":H,"delta_H_m3":delta,"out_cumulative_m3":st["ledger"]["out"]-read(folder/"initial.json")["ledger"]["out"],"residual_m3":resid,**terms})
                prev=st;r["cases"][key]["audited"]+=1
            req(prev==read(folder/"last_valid.json"),"last valid")
            if case=="live":
                for k in (720,840,930,960):cpcheck(read(folder/f"checkpoint{k}.json"),state(arm,k),l)
                req(abs(cum)<=240*len(mask)*1e-10,"mask cumulative")
                budget[arm]={"max_local_residual_m3":max(abs(s["residual_m3"]) for s in series),"cumulative_residual_m3":cum,"totals":{k:math.fsum(s[k] for s in series) for k in ("rain","release","I","O","vapor","net_cross","delta_H_m3")},"series":series}
                geos[arm]={str(k):geometry(state(arm,k),p) for k in (720,840,960)}
        def capeq(arm,case,k):
            with np.load(roots["reference"]/"live"/f"capture{k:03d}.npz",allow_pickle=False) as x,np.load(roots[arm]/case/f"capture{k:03d}.npz",allow_pickle=False) as y:return set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files)
        r["observed_exact"]=row("reference",841)==row("reference",841,"observed") and capeq("reference","observed",841)
        r["replay_exact"]=all(row("reference",k)==row("replay",k,"replay") and capeq("replay","replay",k) for k in range(931,961))
        cons=read(roots["replay"]/"consumer.json");cp=read(roots["reference"]/"live/checkpoint930.json");reject=[]
        req(read(roots["replay"]/"checkpoint930.json")==cp,"consumer parent")
        for kind in KINDS:
            x=read(roots["replay"]/"corruptions"/(kind+".json"))
            try:
                req(set(x)==set(cp) and x["law"]==cp["law"] and x["law_sha256"]==digest(x["law"]) and x["epoch"]==930 and x["owner"]==digest(x["state"]),"corrupt envelope");check(x["state"],930,"active")
            except ValueError:reject.append(kind)
            else:raise ValueError("accepted corruption "+kind)
        counts={n:read(x/"attempts.json") for n,x in roots.items()}
        req(counts=={"reference":{"attempts":241,"by_case":{"live":240,"observed":1}},"opening":{"attempts":240,"by_case":{"live":240}},"sham":{"attempts":240,"by_case":{"live":240}},"replay":{"attempts":271,"by_case":{"live":240,"observed":1,"replay":30}}},"attempt count")
        inputs=read(P/"first-run/consumer-inputs.json");req(sorted(n for n in inputs if n.startswith("restart/"))==["restart/attempts.json","restart/checkpoint930.json","restart/preflight.json","restart/producer-law.json"],"isolated inputs")
        for n,h in inputs.items():
            if n=="restart/attempts.json":
                b=(json.dumps(counts["reference"],sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();req(arc.sha(b)==h,"initial attempts digest")
            elif n.startswith("restart/"):req(sha(roots["replay"]/n.removeprefix("restart/"))==h,"restart input")
            else:req(sha(pathlib.Path(n))==h,"source input")
        r["persistence_pass"]=r["observed_exact"] and r["replay_exact"] and cons["rejected"]==reject==KINDS and cons["attempts"]==271
        r["arithmetic_pass"]=sum(x["audited"] for x in r["cases"].values())==751
        r["members"]=members;r["counts"]=counts;r["corruptions_rejected"]=reject
        outs={a:state(a,960)["ledger"]["out"]-state(a,720)["ledger"]["out"] for a in ARMS};r["export_m3"]=outs
        dif={"opening_reference":outs["opening"]-outs["reference"],"opening_sham":outs["opening"]-outs["sham"],"sham_reference":outs["sham"]-outs["reference"]};r["contrast_m3"]=dif
        r["sham_valid"]=abs(dif["sham_reference"])<=.025
        r["function_supported"]=r["sham_valid"] and dif["opening_reference"]>=.05 and dif["opening_sham"]>=.05
        r["status"]="complete" if r["arithmetic_pass"] and r["persistence_pass"] else "inconclusive"
        r["scientific_status"]="inconclusive" if r["status"]!="complete" or not r["sham_valid"] else "supported" if r["function_supported"] else "not_supported"
        arc.save(out/"mask_balance.json",budget);arc.save(out/"geometry.json",geos)
    except Exception as e:r["error"]=repr(e);(out/"error.log").write_text(traceback.format_exc())
    finally:r["wall_s"]=time.monotonic()-start;arc.save(out/"audit.json",r)
    return int(r["status"]!="complete")
if __name__=="__main__":
    if sys.argv[1]=="p0":
        g.verify_source();arc.save(pathlib.Path(sys.argv[2])/"independent.json",p0check(pathlib.Path(sys.argv[2])))
    else:raise SystemExit(main(pathlib.Path(sys.argv[1])))
