"""CF02B zero-solve readback of complete retained trajectories."""
import pathlib,sys,json,math,time,traceback
import numpy as np
import wl_cf02_archive as arc
from wl_cf02b_row_audit import row_checker,read,sha,digest,req,vec,maxabs,EXT
import wl_cf02_geometry as g
from wl_cf02_run import meta_files,copy
P=pathlib.Path("evidence/P2/WL_CF_02B")
A=pathlib.Path("evidence/P2/WL_CF_02A_R/retained")
MODEL=pathlib.Path("experiments/wl_cf02b_stratified.py")
PROTOCOL=pathlib.Path("research/P2/WL_CF_02B_PROTOCOLO.md")
KINDS=["hash","epoch","schema","seed","duplicate","stock"]
def restore(src,dst):
    pub=read(src/"publication.json")
    req(not pub["unindexed_spool"] and not pub["orphan_chunks"],"publication incomplete")
    data=arc.verify(src);req({n:arc.sha(b) for n,b in data.items()}==pub["members"] and sorted(arc.index(src)["chunks"])==pub["chunks"],"publication identity")
    for n,b in data.items():
        p=dst/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
    for p,r in meta_files(src):copy(p,dst/r)
    return len(data)
def main(out):
    start=time.monotonic();r={"status":"inconclusive","physical_advances":0,"cases":{}}
    try:
        roots={n:out/"restored"/n for n in ("live","no_external","replay")}
        members={n:restore(P/("live-run" if n=="live" else "control-run" if n=="no_external" else "replay-run")/"retained",p) for n,p in roots.items()}
        req(members=={"live":1443,"no_external":1440,"replay":90},"population")
        ref=read(roots["live"]/"preflight.json");req(read(roots["no_external"]/"preflight.json")==ref==read(roots["replay"]/"preflight.json"),"references")
        old=read(A/"preflight.json");req(ref["state"]==old["state"] and ref["owner"]==old["owner"],"origin")
        check,rowcheck=row_checker(ref);params=ref["params"];c=np.zeros(len(params["z0"]),bool);c[params["core"]]=True
        status=np.where(c,0,4);status[8]=1;g.verify_source()
        def row(label,k):return read(roots["live" if label=="observed" else label]/label/f"row{k:03d}.json")
        def state(label,k):return row(label,k)["state"] if k!=240 else read(roots[label]/label/"initial.json")
        def law(st):
            return {"seed":params["seed"],"params_sha256":ref["params_sha256"],"model_sha256":sha(MODEL),"protocol_sha256":sha(PROTOCOL),"mode":st["mode"],"K":params["K"],"parent_epoch":st["epoch"],"parent_owner":digest(st),"dt_s":params["dt_s"]}
        def cpcheck(cp,st,l):
            req(cp=={"state":st,"owner":digest(st),"epoch":st["epoch"],"law":l,"law_sha256":digest(l)},"checkpoint")
        def capeq(l,k):
            with np.load(roots["live"]/"live"/f"capture{k:03d}.npz",allow_pickle=False) as x,np.load(roots["live" if l=="observed" else l]/l/f"capture{k:03d}.npz",allow_pickle=False) as y:
                return set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files)
        for label,first,last,mode in (("live",240,720,"active"),("no_external",240,720,"no_external"),("observed",480,481,"active"),("replay",690,720,"active")):
            root=roots["live" if label=="observed" else label];folder=root/label
            prev=read(folder/"initial.json");check(prev,first,mode)
            if first==240:
                parent=read(A/label/"checkpoint240.json")
                req((root/"parent240.json").read_bytes()==(A/label/"checkpoint240.json").read_bytes() and prev==parent["state"] and digest(prev)==parent["owner"],"original checkpoint identity")
                req(read(root/"preflight-result.json")["rejected"]==KINDS,"preflight corruptions")
                cpcheck(read(root/"boundary240.json"),prev,law(prev))
            else:req(prev==state("live",first),"branch parent")
            l=read(folder/"law.json");req(l==law(prev),"law identity")
            maxima={};r["cases"][label]={"audited":0,"max":maxima}
            for k in range(first+1,last+1):
                rr=row(label,k)
                with np.load(folder/f"capture{k:03d}.npz",allow_pickle=False) as x:rowcheck(prev,rr,x,False,mode,maxima)
                prev=rr["state"];r["cases"][label]["audited"]+=1
            req(prev==read(folder/"last_valid.json"),"last valid")
            if first==240:
                for k in (240,480,690,720):cpcheck(read(folder/f"checkpoint{k}.json"),state(label,k),l)
        r["arithmetic_pass"]=sum(x["audited"] for x in r["cases"].values())==991
        r["observed_exact"]=row("live",481)==row("observed",481) and capeq("observed",481)
        r["replay_exact"]=all(row("live",k)==row("replay",k) and capeq("replay",k) for k in range(691,721))
        cons=read(roots["replay"]/"consumer.json");cp=read(roots["live"]/"live/checkpoint690.json");reject=[]
        req(read(roots["replay"]/"checkpoint690.json")==cp,"consumer parent")
        for kind in KINDS:
            x=read(roots["replay"]/"corruptions"/(kind+".json"))
            try:
                req(set(x)==set(cp) and x["law"]==cp["law"] and x["law_sha256"]==digest(x["law"]) and x["epoch"]==690 and x["owner"]==digest(x["state"]),"corrupt envelope")
                check(x["state"],690,"active")
            except ValueError:reject.append(kind)
            else:raise ValueError("accepted corruption "+kind)
        counts={n:read(p/"attempts.json") for n,p in roots.items()}
        req(counts=={"live":{"attempts":481,"by_case":{"live":480,"observed":1}},"no_external":{"attempts":480,"by_case":{"no_external":480}},"replay":{"attempts":511,"by_case":{"live":480,"observed":1,"replay":30}}},"attempt count")
        inputs=read(P/"live-run/consumer-inputs.json");req(sorted(n for n in inputs if n.startswith("restart/"))==["restart/attempts.json","restart/checkpoint690.json","restart/preflight.json","restart/producer-law.json"],"consumer inputs")
        for n,h in inputs.items():
            if n=="restart/attempts.json":
                b=(json.dumps(counts["live"],sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();req(arc.sha(b)==h,"initial attempt digest")
            elif n.startswith("restart/"):req(sha(roots["replay"]/n.removeprefix("restart/"))==h,"restart input")
            else:req(sha(pathlib.Path(n))==h,"source input")
        r["persistence_pass"]=r["observed_exact"] and r["replay_exact"] and cons["rejected"]==reject==KINDS and cons["attempts"]==511
        r["corruptions_rejected"]=reject;r["members"]=members;r["counts"]=counts
        signals={};geometry={}
        for label in ("live","no_external"):
            signals[label]={};geometry[label]={}
            for k in (240,480,720):
                s=state(label,k);z=np.where(c,(vec(s["Mu"])+vec(s["Ms"])).sum(axis=1)/((1-params["phi"])*params["A_m2"]),params["z0"])
                o={"shape":[17,17],"dx_m":params["dx_m"],"z":z.tolist(),"H_m3":s["H"],"status":status.tolist()}
                h=digest(s);query=g.geom.query(o);result=g.check(o,query);req(digest(s)==h,"geometry mutation")
                geometry[label][str(k)]={"owner":h,"input":o,"query":query,"geometry":result,"ledger":s["ledger"]}
            for first,last in ((240,480),(480,720)):
                st=state(label,first);en=state(label,last);d={key:en["ledger"][key]-st["ledger"][key] for key in en["ledger"]}
                signals[label][str(last)]={"solid_gross_m3":math.fsum(row(label,k)["metrics"]["solid_gross_m3"] for k in range(first+1,last+1)),"gw_gross_m3":math.fsum(row(label,k)["metrics"]["gw_gross_m3"] for k in range(first+1,last+1)),"ledger_increment":d}
        r["signals"]=signals;r["E_difference_J"]=abs(math.fsum(state("live",720)["E"])-math.fsum(state("no_external",720)["E"]));r["max_H_difference_m3"]=maxabs(vec(state("live",720)["H"])-vec(state("no_external",720)["H"]))
        r["coexistence_supported"]=all(v["solid_gross_m3"]>1e-9 and v["gw_gross_m3"]>1e-8 for case in signals.values() for v in case.values()) and all(v["ledger_increment"]["vapor_kg"]>1e-5 and abs(v["ledger_increment"]["shortwave_J"]-5184000)<=1e-6 for v in signals["live"].values()) and all(all(v["ledger_increment"][k]==0 for k in EXT) for v in signals["no_external"].values())
        arc.save(out/"geometry.json",geometry)
        r["status"]="complete" if r["arithmetic_pass"] and r["persistence_pass"] else "inconclusive"
    except Exception as e:r["error"]=repr(e);(out/"error.log").write_text(traceback.format_exc())
    finally:r["wall_s"]=time.monotonic()-start;arc.save(out/"audit.json",r)
    return int(r["status"]!="complete")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
