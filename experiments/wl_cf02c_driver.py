"""CF02C: reuse CF02B row capture, archive and checkpoint contract; three isolated counterfactual branches."""
import ast,copy,json,pathlib,resource,sys,time,traceback
import wl_cf02b_driver as d
import wl_cf02c_stratified as m
import wl_cf02_archive as arc
d.m=m
d.MODEL=pathlib.Path("experiments/wl_cf02c_stratified.py")
d.PROTOCOL=pathlib.Path("research/P2/WL_CF_02C_PROTOCOLO.md")
OLD=pathlib.Path("experiments/wl_cf02b_stratified.py")
KINDS=d.KINDS
def configure(ref):
    m.configure_s(26061208)
    d.req(ref["state"]==m.initial() and ref["owner"]==m.digest(ref["state"]) and ref["params_sha256"]==m.digest(ref["params"]) and ref["params"]==m.PARAMS,"new ref")
def law(ref,st):
    return d.law(ref,st)
def evolve(out,label,st,ref,RBD,last,observed=False):
    folder=out/label;folder.mkdir();l=law(ref,st);d.write(folder/"law.json",l);d.write(folder/"initial.json",st);d.write(folder/"last_valid.json",st)
    start=st["epoch"]
    if label=="live":d.checkpoint(folder/"checkpoint720.json",st,l)
    try:
        for k in range(start+1,last+1):
            st=d.step(st,RBD,folder,out/"attempts.json",label,False,observed)
            if label=="live" and k in (840,930,960):d.checkpoint(folder/f"checkpoint{k}.json",st,l)
            if (k-start)%10==0 or k==last:arc.pack_pending(out,label)
        result={"status":"passed","last":st["epoch"],"owner":m.digest(st)}
    except Exception as e:
        st=d.read(folder/"last_valid.json");result={"status":"failed","last":st["epoch"],"owner":m.digest(st),"error":repr(e)}
    d.write(folder/"result.json",result);arc.pack_pending(out,label);return result
def produce(arm,out,p0):
    out.mkdir();start=time.monotonic();d.write(out/"attempts.json",{"attempts":0,"by_case":{}})
    r={"arm":arm,"status":"inconclusive","cases":{}}
    try:
        d.req(d.read(p0/"result.json")["status"]=="passed","P0 gate")
        old=d.read(pathlib.Path("evidence/P2/WL_CF_02B/live-run/retained/preflight.json"))
        m.configure_s(26061208)
        params=copy.deepcopy(m.PARAMS);params["steps"]=720
        d.req(params==old["params"] and m.initial()==old["state"],"only horizon changed")
        def adv(p):return next(n for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=="advance")
        d.req(ast.dump(adv(OLD))==ast.dump(adv(d.MODEL)),"advance identity")
        ref={**old,"params":m.PARAMS,"params_sha256":m.digest(m.PARAMS)};d.write(out/"preflight.json",ref)
        event=d.read(p0/(arm+".json"));st=event["state"];d.req(st["epoch"]==720 and m.digest(st)==event["event"]["owner"],"intervention owner")
        m.validate(st,720);d.write(out/"intervention.json",event["event"]);env=out/"provider";env.mkdir();RBD=m.load_provider(env)
        r["cases"]["live"]=evolve(out,"live",st,ref,RBD,960)
        if arm=="reference" and r["cases"]["live"]["status"]=="passed":
            st=d.load(out/"live/checkpoint840.json",d.read(out/"live/law.json"),840)
            r["cases"]["observed"]=evolve(out,"observed",st,ref,RBD,841,True)
        r["status"]="passed" if r["cases"]["live"]["status"]=="passed" and (arm!="reference" or r["cases"].get("observed",{}).get("status")=="passed") else "inconclusive"
    except Exception as e:r["error"]=repr(e);(out/"producer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=d.read(out/"attempts.json")["attempts"]);d.write(out/"producer.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
def consume(out):
    start=time.monotonic();r={"status":"inconclusive","rejected":[]}
    try:
        ref=d.read(out/"preflight.json");configure(ref)
        cp=out/"checkpoint930.json";l=d.read(out/"producer-law.json");st=d.load(cp,l,930)
        d.req(l["parent_epoch"]==720 and l["parent_owner"]=="bc212ee28f02810cd6407ad969276674043e1666996f446ff9089b006fda99c4" and l["mode"]=="active" and l["params_sha256"]==ref["params_sha256"] and l["model_sha256"]==d.sha(d.MODEL) and l["protocol_sha256"]==d.sha(d.PROTOCOL),"law")
        before=d.read(out/"attempts.json");d.req(before=={"attempts":241,"by_case":{"live":240,"observed":1}},"consumer budget")
        r["rejected"]=d.corrupt(out/"corruptions",cp,l,930);d.req(d.read(out/"attempts.json")==before,"corruption advanced")
        env=out/"provider";env.mkdir();RBD=m.load_provider(env)
        r["replay"]=evolve(out,"replay",st,ref,RBD,960);r["status"]=r["replay"]["status"]
    except Exception as e:r["error"]=repr(e);(out/"consumer-error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,attempts=d.read(out/"attempts.json")["attempts"]);d.write(out/"consumer.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
if __name__=="__main__":
    raise SystemExit(produce(sys.argv[2],pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4])) if sys.argv[1]=="produce" else consume(pathlib.Path(sys.argv[2])))
