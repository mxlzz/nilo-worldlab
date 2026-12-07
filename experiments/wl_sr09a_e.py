"""SR09A-E driver; unchanged preflighted physical model, one seed/process.
No workflow dispatch; fixed trajectory population and attempt budget.
"""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback,subprocess
import numpy as np
import wl_sr09a_stratified as m
SEEDS=(26061203,26061204)
P=pathlib.Path("evidence/P2/WL_SR_09A_P_static_recovery")
PROTOCOL=pathlib.Path("research/P2/WL_SR_09A_PROTOCOLO.md")
MODEL=pathlib.Path("experiments/wl_sr09a_stratified.py")
def req(x,msg):
    if not bool(x):raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def write(p,x):
    q=p.with_suffix(p.suffix+".tmp");q.write_text(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n");q.replace(p)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):return subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
def init(seed,out):
    req(seed in SEEDS,"seed")
    req(blob(MODEL)=="4ac349b26a0a77181b963c02a09a9fbfa6de6e22","model identity")
    req(blob(PROTOCOL)=="bab43637be7ab367fbebc423799850c06de241f1","protocol identity")
    m.configure_s(seed);ref=read(P/str(seed)/"initial.json")
    req(ref["params"]==m.PARAMS and ref["params_sha256"]==m.digest(m.PARAMS) and ref["state"]==m.initial() and ref["owner"]==m.digest(m.initial()),"preflight exact")
    env=out/"provider";env.mkdir()
    return ref,m.load_provider(env)
def law(ref,mode,disabled,parent):
    return {"seed":m.SEED,"params_sha256":ref["params_sha256"],"model_sha256":sha(MODEL),"protocol_sha256":sha(PROTOCOL),"mode":mode,"K":0. if disabled else m.K,"parent_owner":m.digest(parent),"parent_epoch":parent["epoch"],"dt_s":m.DT}
def checkpoint(p,st,law):
    write(p,{"state":st,"owner":m.digest(st),"epoch":st["epoch"],"law":law,"law_sha256":m.digest(law)})
def load(p,expected_law,epoch):
    x=read(p);req(set(x)=={"state","owner","epoch","law","law_sha256"},"checkpoint keys")
    req(x["law"]==expected_law and x["law_sha256"]==m.digest(expected_law),"checkpoint law")
    req(x["epoch"]==epoch and x["owner"]==m.digest(x["state"]) and x["state"]["mode"]==expected_law["mode"],"checkpoint integrity")
    m.validate(x["state"],epoch);return x["state"]
def step(st,RBD,folder,countfile,label,disabled=False,observed=False):
    k=st["epoch"]+1;cnt=read(countfile);req(cnt["attempts"]<196,"budget")
    cnt["attempts"]+=1;cnt["by_case"][label]=cnt["by_case"].get(label,0)+1;write(countfile,cnt)
    arrays={};scalars={};targets={m.advance.__code__:"advance",m.old.Model.flow.__code__:"flow",m.old.proposal.__code__:"rbd"}
    def trace(fr,event,arg):
        name=targets.get(fr.f_code)
        if name is None:return None
        if event in ("return","exception"):
            for key,v in fr.f_locals.items():
                if isinstance(v,np.ndarray):arrays[name+"_"+key]=v.copy()
                elif isinstance(v,(float,int,np.integer,np.floating)) and not isinstance(v,bool) and math.isfinite(float(v)):scalars[name+"_"+key]=float(v)
        return trace
    try:
        old=sys.gettrace()
        try:
            sys.settrace(trace);n,row=m.advance(st,RBD,observed=observed,disable_gw=disabled)
        finally:sys.settrace(old)
        # Preserve committed physical result before testing instrumentation.
        write(folder/f"row{k:03d}.json",row);write(folder/"last_valid.json",n)
        req(all(x in arrays for x in ("flow_proposed","flow_q","flow_hh","flow_hl","flow_prev","flow_u","flow_scale","flow_G","advance_Hf","advance_Urem","advance_Ui","advance_Sr","advance_Ur","advance_R","advance_O","rbd_h","rbd_hl","rbd_u","rbd_prev")),"capture completeness")
        req(n["epoch"]==k and row["before"]==m.digest(st) and row["owner"]==m.digest(n),"step identity")
        np.savez_compressed(folder/f"capture{k:03d}.npz",**arrays)
        write(folder/f"scalars{k:03d}.json",scalars)
        return n
    except Exception:
        np.savez_compressed(folder/f"failure{k:03d}.npz",**arrays);(folder/f"error{k:03d}.log").write_text(traceback.format_exc());raise
def evolve(out,label,st,ref,RBD,last,disabled=False,observed=False):
    folder=out/label;folder.mkdir();law0=law(ref,st["mode"],disabled,st);write(folder/"law.json",law0);write(folder/"initial.json",st);write(folder/"last_valid.json",st)
    try:
        for k in range(st["epoch"]+1,last+1):
            st=step(st,RBD,folder,out/"attempts.json",label,disabled,observed)
            if label in ("pulse","no_rain") and k in (30,45):checkpoint(folder/f"checkpoint{k}.json",st,law0)
        result={"status":"passed","last":st["epoch"],"owner":m.digest(st)}
    except Exception as e:
        st=read(folder/"last_valid.json");result={"status":"failed","last":st["epoch"],"owner":m.digest(st),"error":repr(e)}
    write(folder/"result.json",result);return result
def produce(seed,out):
    out.mkdir();start=time.monotonic();write(out/"attempts.json",{"attempts":0,"by_case":{}})
    r={"seed":seed,"cases":{},"status":"inconclusive"}
    try:
        ref,RBD=init(seed,out);write(out/"preflight.json",ref)
        for label,mode in (("pulse","active"),("no_rain","no_rain")):
            st=copy.deepcopy(ref["state"]);st["mode"]=mode
            r["cases"][label]=evolve(out,label,st,ref,RBD,60)
            cp=out/label/"checkpoint30.json"
            if cp.exists():
                l=read(out/label/"law.json");parent=load(cp,l,30)
                r["cases"][label+"_K0"]=evolve(out,label+"_K0",parent,ref,RBD,60,True)
                if label=="pulse":r["cases"]["observed"]=evolve(out,"observed",parent,ref,RBD,31,False,True)
        r["status"]="passed" if set(r["cases"])=={"pulse","no_rain","pulse_K0","no_rain_K0","observed"} and all(x["status"]=="passed" for x in r["cases"].values()) else "inconclusive"
    except Exception as e:r["error"]=repr(e);(out/"producer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=read(out/"attempts.json")["attempts"]);write(out/"producer.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
def consume(seed,out):
    start=time.monotonic();r={"seed":seed,"status":"inconclusive","rejected":[]}
    try:
        env=out/"consumer-env";env.mkdir();ref,RBD=init(seed,env)
        folder=out/"pulse";l=read(folder/"law.json");req(l==law(ref,"active",False,ref["state"]),"pulse law identity")
        cp=folder/"checkpoint45.json";st=load(cp,l,45);badroot=env/"corruptions";badroot.mkdir()
        for kind in ("hash","epoch","schema","seed","duplicate","stock"):
            x=read(cp)
            if kind=="hash":x["owner"]="0"*64
            elif kind=="epoch":x["state"]["epoch"]=44
            elif kind=="schema":x["state"]["schema"]="wrong"
            elif kind=="seed":x["law"]["seed"]=0;x["law_sha256"]=m.digest(x["law"])
            elif kind=="duplicate":x["state"]["W"]=x["state"]["U"]
            else:x["state"]["S"][int(np.flatnonzero(m.C)[0])]=-1.
            if kind!="hash":x["owner"]=m.digest(x["state"])
            p=badroot/(kind+".json");write(p,x)
            before=read(out/"attempts.json")
            try:load(p,l,45)
            except ValueError:r["rejected"].append(kind)
            else:raise ValueError("accepted "+kind)
            req(read(out/"attempts.json")==before,"corruption advanced")
        r["replay"]=evolve(out,"replay",st,ref,RBD,60);r["status"]=r["replay"]["status"]
    except Exception as e:r["error"]=repr(e);(out/"consumer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=read(out/"attempts.json")["attempts"]);write(out/"consumer.json",r);print(json.dumps(r),flush=True);return int(r["status"]!="passed")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume}[sys.argv[1]](int(sys.argv[2]),pathlib.Path(sys.argv[3])))
