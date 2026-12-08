"""CF02B producer; immutable parent checkpoints, incremental lossless chunks."""
import ast,copy,hashlib,json,math,pathlib,resource,sys,time,traceback,subprocess,shutil,io
import numpy as np
import wl_cf02b_stratified as m
import wl_cf02_archive as archive
PARENT=pathlib.Path("evidence/P2/WL_CF_02A_R/retained")
MODEL=pathlib.Path("experiments/wl_cf02b_stratified.py")
PROTOCOL=pathlib.Path("research/P2/WL_CF_02B_PROTOCOLO.md")
OLD_MODEL=pathlib.Path("experiments/wl_cf02_stratified.py")
OLD_PROTOCOL=pathlib.Path("research/P2/WL_CF_02A_PROTOCOLO.md")
OWNERS={"live":"598450085bb5be1803a0af66453349de26886afe3e6ae16472ccfda561684d47","no_external":"5f551d9c3f84de8a4f163d7f79889754acbdc4c8ffa23325942788a163ff8325"}
BLOBS={"live":"e17b67cd17d7d2c8d7379fe9f5debbaddca2272e","no_external":"24a105d23036da0ff0db27e743da9099064114f8"}
KINDS=("hash","epoch","schema","seed","duplicate","stock")
def req(v,msg):
    if not bool(v):raise ValueError(msg)
def read(p):return json.loads(p.read_text())
def write(p,x):archive.atomic(p,(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def law(ref,st):
    return {"seed":26061208,"params_sha256":ref["params_sha256"],"model_sha256":sha(MODEL),"protocol_sha256":sha(PROTOCOL),"mode":st["mode"],"K":m.K,"parent_owner":m.digest(st),"parent_epoch":st["epoch"],"dt_s":m.DT}
def checkpoint(p,st,l):write(p,{"state":st,"owner":m.digest(st),"epoch":st["epoch"],"law":l,"law_sha256":m.digest(l)})
def load(p,l,epoch):
    x=read(p);req(set(x)=={"state","owner","epoch","law","law_sha256"} and x["law"]==l and x["law_sha256"]==m.digest(l),"checkpoint law")
    req(x["epoch"]==epoch and x["owner"]==m.digest(x["state"]) and x["state"]["mode"]==l["mode"],"checkpoint integrity")
    m.validate(x["state"],epoch);return x["state"]
def configure(ref):
    req(blob(MODEL)=="c7f366102d496660cbfaf9822cb2d58c91ae49a7" and blob(PROTOCOL)=="bbb27f101b55006286134990e6c08b1eeff2faa5","source identity")
    m.configure_s(26061208)
    req(ref["state"]==m.initial() and ref["owner"]==m.digest(ref["state"]) and ref["params"]==m.PARAMS and ref["params_sha256"]==m.digest(m.PARAMS),"reference")
def preflight(out,label):
    old=read(PARENT/"preflight.json")
    req(blob(OLD_MODEL)=="5af6bd241a1c2ef328889cd28159f88827c4cbed" and blob(OLD_PROTOCOL)=="8fbdd0352465bb9aca6e7651d03b98c17b8c7068","parent source")
    m.configure_s(26061208)
    req(old["state"]==m.initial() and old["owner"]==m.digest(old["state"]) and old["params_sha256"]==m.digest(old["params"]),"parent generation")
    p=copy.deepcopy(m.PARAMS);p["steps"]=240;p["rain_schedule"]=old["params"]["rain_schedule"];p["external"]["active"]=old["params"]["external"]["active"]
    req(p==old["params"],"only schedule/horizon params changed")
    def advance(source):return next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=="advance")
    req(ast.dump(advance(OLD_MODEL.read_text().replace("if k<=120:sw[C]","if phase(k)<=120:sw[C]")))==ast.dump(advance(MODEL.read_text())),"only advance SW predicate changed")
    for k in range(1,721):
        phase=(k-1)%240+1;rate=(72. if phase<=60 else 36. if 121<=phase<=180 else 0.)/3.6e6
        req(m.phase(k)==phase and m.old.rate("active",k)==m.old.rate("no_external",k)==rate,"phase/rate")
        prefix=math.fsum((72. if (j-1)%240+1<=60 else 36. if 121<=(j-1)%240+1<=180 else 0.)/3.6e6 for j in range(1,k+1))*m.DT*m.A*225
        req(abs(m.rain_total("active",k)-prefix)<=1e-10,"rain total")
        if k<=240:req(phase==k,"first cycle identity")
    ref={**old,"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)}
    write(out/"preflight.json",ref)
    cp=PARENT/label/"checkpoint240.json";req(blob(cp)==BLOBS[label],"parent blob")
    envelope=read(cp);st=envelope["state"];mode="active" if label=="live" else "no_external"
    orig=copy.deepcopy(old["state"]);orig["mode"]=mode
    original={"seed":26061208,"params_sha256":old["params_sha256"],"model_sha256":sha(OLD_MODEL),"protocol_sha256":sha(OLD_PROTOCOL),"mode":mode,"K":m.K,"parent_owner":m.digest(orig),"parent_epoch":0,"dt_s":m.DT}
    req(st==load(cp,original,240) and envelope["owner"]==OWNERS[label],"parent identity")
    archive.atomic(out/"parent240.json",cp.read_bytes())
    new=law(ref,st);checkpoint(out/"boundary240.json",st,new);req(load(out/"boundary240.json",new,240)==st and m.digest(st)==OWNERS[label],"law boundary without state change")
    rejected=corrupt(out/"preflight-corruptions",out/"boundary240.json",new,240)
    write(out/"preflight-result.json",{"status":"passed","physical_advances":0,"parent_owner":m.digest(st),"rejected":rejected,"schedule_steps_checked":720,"advance_ast":"only SW predicate"})
    return ref,st
def corrupt(root,cp,l,epoch):
    root.mkdir();rejected=[]
    for kind in KINDS:
        x=read(cp)
        if kind=="hash":x["owner"]="0"*64
        elif kind=="epoch":x["state"]["epoch"]=epoch-1
        elif kind=="schema":x["state"]["schema"]="wrong"
        elif kind=="seed":x["law"]["seed"]=0;x["law_sha256"]=m.digest(x["law"])
        elif kind=="duplicate":x["state"]["W"]=x["state"]["U"]
        else:x["state"]["S"][int(np.flatnonzero(m.C)[0])]=-1.
        if kind!="hash":x["owner"]=m.digest(x["state"])
        p=root/(kind+".json");write(p,x)
        try:load(p,l,epoch)
        except ValueError:rejected.append(kind)
        else:raise ValueError("corruption accepted "+kind)
    return rejected
def step(st,RBD,folder,countfile,label,disabled=False,observed=False):
    k=st["epoch"]+1;cnt=read(countfile);req(cnt["attempts"]<(480 if label=="no_external" else 511),"budget")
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
        req(all(x in arrays for x in ("flow_proposed","flow_q","flow_hh","flow_hl","flow_prev","flow_u","flow_scale","flow_G","advance_Hf","advance_Urem","advance_Ui","advance_Sr","advance_Ur","advance_R","advance_O","advance_Hp","advance_Ucap","advance_S","advance_prop","advance_I","advance_D","advance_Hi","advance_icorr","advance_dcorr","advance_Hhyd","advance_Ehyd","rbd_h","rbd_hl","rbd_u","rbd_prev")),"capture completeness")
        req(n["epoch"]==k and row["before"]==m.digest(st) and row["owner"]==m.digest(n),"step identity")
        buf=io.BytesIO();np.savez_compressed(buf,**arrays);archive.atomic(folder/f"capture{k:03d}.npz",buf.getvalue())
        write(folder/f"scalars{k:03d}.json",scalars)
        return n
    except Exception:
        buf=io.BytesIO();np.savez_compressed(buf,**arrays);archive.atomic(folder/f"failure{k:03d}.npz",buf.getvalue());archive.atomic(folder/f"error{k:03d}.log",traceback.format_exc().encode());raise

def evolve(out,label,st,ref,RBD,last,observed=False):
    folder=out/label;folder.mkdir();l=law(ref,st);write(folder/"law.json",l);write(folder/"initial.json",st);write(folder/"last_valid.json",st)
    start=st["epoch"]
    if label in ("live","no_external"):checkpoint(folder/"checkpoint240.json",st,l)
    try:
        for k in range(start+1,last+1):
            st=step(st,RBD,folder,out/"attempts.json",label,False,observed)
            if label in ("live","no_external") and k in (480,690,720):checkpoint(folder/f"checkpoint{k}.json",st,l)
            if (k-start)%10==0 or k==last:archive.pack_pending(out,label)
        result={"status":"passed","last":st["epoch"],"owner":m.digest(st)}
    except Exception as e:
        st=read(folder/"last_valid.json");result={"status":"failed","last":st["epoch"],"owner":m.digest(st),"error":repr(e)}
    write(folder/"result.json",result);archive.pack_pending(out,label);return result
def produce(label,out):
    out.mkdir();start=time.monotonic();write(out/"attempts.json",{"attempts":0,"by_case":{}})
    r={"status":"inconclusive","cases":{}}
    try:
        ref,st=preflight(out,label);env=out/"provider";env.mkdir();RBD=m.load_provider(env)
        r["cases"][label]=evolve(out,label,st,ref,RBD,720)
        if label=="live" and (out/"live/checkpoint480.json").exists():
            l=read(out/"live/law.json");st=load(out/"live/checkpoint480.json",l,480)
            r["cases"]["observed"]=evolve(out,"observed",st,ref,RBD,481,True)
        r["status"]="passed" if r["cases"][label]["status"]=="passed" and (label!="live" or r["cases"].get("observed",{}).get("status")=="passed") else "inconclusive"
    except Exception as e:r["error"]=repr(e);(out/"producer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=read(out/"attempts.json")["attempts"]);write(out/"producer.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
def consume(out):
    start=time.monotonic();r={"status":"inconclusive","rejected":[]}
    try:
        ref=read(out/"preflight.json");configure(ref)
        cp=out/"checkpoint690.json";l=read(out/"producer-law.json");st=load(cp,l,690)
        req(l["parent_epoch"]==240 and l["parent_owner"]==OWNERS["live"] and l["mode"]=="active" and l["params_sha256"]==ref["params_sha256"] and l["model_sha256"]==sha(MODEL) and l["protocol_sha256"]==sha(PROTOCOL),"producer law")
        before=read(out/"attempts.json");req(before=={"attempts":481,"by_case":{"live":480,"observed":1}},"consumer budget")
        r["rejected"]=corrupt(out/"corruptions",cp,l,690);req(read(out/"attempts.json")==before,"corruption advanced")
        env=out/"provider";env.mkdir();RBD=m.load_provider(env)
        r["replay"]=evolve(out,"replay",st,ref,RBD,720);r["status"]=r["replay"]["status"]
    except Exception as e:r["error"]=repr(e);(out/"consumer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=read(out/"attempts.json")["attempts"]);write(out/"consumer.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
if __name__=="__main__":
    raise SystemExit(produce(sys.argv[2],pathlib.Path(sys.argv[3])) if sys.argv[1]=="produce" else consume(pathlib.Path(sys.argv[2])))
