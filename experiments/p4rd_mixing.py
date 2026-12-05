"""P4RD: two finite air reservoirs, reciprocal nominal mixing, no territorial integration."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback,zipfile
import p4ra_moisture as a
from p3_water import req
VERSION="P4RD-v1";ALPHA=.01
def write(p,r):a.write(p,r)
def read(p):return json.loads(p.read_text())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def archive():
    p=pathlib.Path("evidence/P4/P4RA");z=p/"p4ra-moisture.zip";m=read(p/"archive_manifest.json")
    req(z.stat().st_size==m["zip_bytes"]==542584 and sha(z.read_bytes())==m["zip_sha256"]=="e046d4bfa0a273a14d0283124eb7810ae08fd1521d6544fc7914e6cce4264faa","archive")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==21 and set(names)==set(m["members"]),"members")
        for n,v in m["members"].items():
            raw=f.read(n);req(len(raw)==v["bytes"] and sha(raw)==v["sha256"],"member "+n)
        r=json.loads(f.read("p4ra-comparison.json"))
        req(r==read(p/"readback.json") and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","parent report")
        return {n:json.loads(f.read("p4ra-producer/"+n+"/trajectory.json")) for n in ("shared","separate")}
def mix(s,alpha):
    req(math.isfinite(alpha) and 0<=alpha<=.5,"mix fraction")
    a.validate(s);req(s["mode"]=="separate" and s["dry_air_kg"]==[.6,.6],"two boxes")
    before=a.digest(s);M,H=a.total(s);n=copy.deepcopy(s)
    dv=alpha*(s["vapor_kg"][1]-s["vapor_kg"][0]);dh=alpha*(s["air_enthalpy_J"][1]-s["air_enthalpy_J"][0])
    if dv!=0:n["vapor_kg"]=[s["vapor_kg"][0]+dv,s["vapor_kg"][1]-dv]
    if dh!=0:n["air_enthalpy_J"]=[s["air_enthalpy_J"][0]+dh,s["air_enthalpy_J"][1]-dh]
    a.validate(n);m,e=a.total(n)
    mw=max(abs(n["vapor_kg"][0]-s["vapor_kg"][0]-dv),abs(n["vapor_kg"][1]-s["vapor_kg"][1]+dv))
    me=max(abs(n["air_enthalpy_J"][0]-s["air_enthalpy_J"][0]-dh),abs(n["air_enthalpy_J"][1]-s["air_enthalpy_J"][1]+dh))
    req(mw<=1e-12 and me<=1e-9 and abs(m-M)<=1e-10 and abs(e-H)<=.001,"mix balance")
    req(all(min(s[k])<=v<=max(s[k]) for k in ("vapor_kg","air_enthalpy_J") for v in n[k]),"convexity")
    req(a.digest(s)==before,"mutation")
    return n,{"vapor_to_cold_kg":-dv,"enthalpy_to_cold_J":-dh,"local_water_kg":mw,"local_enthalpy_J":me}
def fixtures():
    g={};s=a.initial("separate");g["zero_gradient"]=mix(s,.01)[0]==s
    s["vapor_kg"]=[.001,.003];s["air_enthalpy_J"]=[a.hair(.6,v,300.) for v in s["vapor_kg"]]
    g["alpha_zero"]=mix(s,0.)[0]==s
    g["analytic"]=True
    for alpha in (.01,.5):
        n,row=mix(s,alpha);z=copy.deepcopy(s)
        for k in ("vapor_kg","air_enthalpy_J"):z[k]=z[k][::-1]
        q,rr=mix(z,alpha)
        for k,tol in (("vapor_kg",1e-14),("air_enthalpy_J",1e-9)):
            u,v=s[k];expected=[(1-alpha)*u+alpha*v,alpha*u+(1-alpha)*v]
            g["analytic"] &= all(abs(x-y)<=tol for x,y in zip(n[k],expected)) and all(abs(x-y)<=tol for x,y in zip(n[k],q[k][::-1]))
    for name,alpha,state in (("negative_alpha",-1.,s),("excess_alpha",.6,s),("negative_stock",.01,{**s,"vapor_kg":[-.1,0.]}),("supersaturated",.01,{**s,"vapor_kg":[1.,0.],"air_enthalpy_J":[a.hair(.6,1.,300.),a.hair(.6,0.,300.)]})):
        try:mix(state,alpha)
        except ValueError:g["reject_"+name]=True
        else:g["reject_"+name]=False
    return g
def run(s,alpha,out,last=600,observed=False):
    out.mkdir();t=time.monotonic();cpu=time.process_time();before=a.digest(s);states=[copy.deepcopy(s)];rows=[];M,H=a.total(s);r={"status":"running","alpha":alpha,"attempted_step":None}
    try:
        for step in range(s["step"]+1,last+1):
            r["attempted_step"]=step
            if observed:a.observe(s)
            n,row=a.advance(s);n,mixrow=mix(n,alpha)
            if observed:a.observe(n)
            mm,hh=a.total(n);T,Ta,q=a.fields(n)
            row.update(mixrow,owner=a.digest(n),postmix_air_K=Ta,postmix_q=q,mass_residual_kg=abs(mm-M),enthalpy_residual_J=abs(hh-H))
            req(row["mass_residual_kg"]<=1e-10 and row["enthalpy_residual_J"]<=.001,"trajectory budget")
            states.append(n);rows.append(row);s=n
        r["status"]="passed"
    except ValueError as e:traceback.print_exc();r.update(status="guard_failure",error=str(e))
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    req(a.digest(states[0])==before,"parent")
    r.update(steps=len(rows),last_state=s,last_owner=a.digest(s),wall_s=time.monotonic()-t,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:r.update(max_water_kg=max(x["mass_residual_kg"] for x in rows),max_enthalpy_J=max(x["enthalpy_residual_J"] for x in rows),net_vapor_to_cold_kg=math.fsum(x["vapor_to_cold_kg"] for x in rows),net_enthalpy_to_cold_J=math.fsum(x["enthalpy_to_cold_J"] for x in rows),max_q_difference=max(abs(x["postmix_q"][0]-x["postmix_q"][1]) for x in rows),first_evap=next((x["step"] for x in rows if x["accepted_kg"][0]>0),None),first_condensation=next((x["step"] for x in rows if x["accepted_kg"][1]<0),None),cold_condensed_kg=math.fsum(max(-x["accepted_kg"][1],0.) for x in rows))
    write(out/"trajectory.json",{"states":states,"rows":rows});write(out/"result.json",r);return r,states,rows
def compare_ref(states,reference,shared):
    req(len(states)==len(reference),"reference length")
    m=e=0.
    for s,z in zip(states,reference):
        req(s["step"]==z["step"],"reference clock")
        for k in ("liquid_kg","vapor_kg","surface_enthalpy_J","air_enthalpy_J"):
            x=s[k];y=z[k]
            if shared and k in ("vapor_kg","air_enthalpy_J"):x=[math.fsum(x)]
            err=max(abs(u-v) for u,v in zip(x,y))
            if k.endswith("_kg"):m=max(m,err)
            else:e=max(e,err)
    return {"mass_kg":m,"enthalpy_J":e,"passed":m<=1e-10 and e<=.001}
def checkpoint(p,s):
    p.mkdir();write(p/"checkpoint.json",{"version":VERSION,"epoch":300,"alpha":ALPHA,"state":s,"digest":a.digest(s)})
def load(p):
    d=read(p/"checkpoint.json");req(set(d)=={"version","epoch","alpha","state","digest"} and d["version"]==VERSION and d["epoch"]==300 and d["alpha"]==ALPHA,"checkpoint identity")
    s=d["state"];req(s["step"]==300 and s["mode"]=="separate" and a.digest(s)==d["digest"],"checkpoint state");a.validate(s);return s
def produce(out,cp):
    out.mkdir();t=time.monotonic();r={"experiment":"P4RD","gates":{},"cases":{}};g=r["gates"]
    try:
        refs=archive();g["parent"]=True;r["fixtures"]=fixtures();g["fixtures"]=all(r["fixtures"].values());data={}
        for name,alpha in (("separate",0.),("shared_limit",.5),("finite",ALPHA),("observed",ALPHA)):
            case,st,rows=run(a.initial("separate"),alpha,out/name,observed=name=="observed");r["cases"][name]=case;data[name]=(st,rows)
        g["complete"]=all(v["steps"]==600 and v["status"]=="passed" for v in r["cases"].values())
        if g["complete"]:
            r["reference_controls"]={"separate":compare_ref(data["separate"][0],refs["separate"]["states"],False),"shared":compare_ref(data["shared_limit"][0],refs["shared"]["states"],True)}
            g["reference_controls"]=all(x["passed"] for x in r["reference_controls"].values()) and r["cases"]["separate"]["last_state"]["liquid_kg"][1]==0.
            g["observed_exact"]=data["finite"]==data["observed"]
            f=r["cases"]["finite"];c=r["cases"]["shared_limit"]
            g["finite_discrimination"]=f["net_vapor_to_cold_kg"]>1e-5 and f["max_q_difference"]>1e-5 and f["cold_condensed_kg"]>1e-5 and f["last_state"]["liquid_kg"][1]>1e-5 and f["first_condensation"] is not None and f["first_evap"] is not None and c["first_condensation"] is not None and f["first_condensation"]>f["first_evap"] and f["first_condensation"]>=c["first_condensation"]
            checkpoint(cp,data["finite"][0][300])
        r["status"]="passed_limited" if len(g)==6 and all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;write(out/"result.json",r);print("WORLD_P4RD_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir();s=load(cp);checks=[]
    for n in ("mass","epoch","version"):
        p=out/("bad-"+n);p.mkdir();d=read(cp/"checkpoint.json")
        if n=="mass":d["state"]["vapor_kg"][0]+=.001
        elif n=="epoch":d["epoch"]=299
        else:d["version"]="wrong"
        write(p/"checkpoint.json",d)
        try:load(p)
        except ValueError:checks.append(n)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);r,_,_=run(s,ALPHA,out/"suffix");return int(r["status"]!="passed")
def compare(prod,cons,out):
    p=read(prod/"result.json");c=read(cons/"suffix/result.json");x=read(prod/"finite/trajectory.json");y=read(cons/"suffix/trajectory.json")
    def physical(row):return {k:v for k,v in row.items() if k not in ("mass_residual_kg","enthalpy_residual_J")}
    exact=x["states"][300:]==y["states"] and [physical(z) for z in x["rows"][300:]]==[physical(z) for z in y["rows"]] and p["cases"]["finite"]["last_owner"]==c["last_owner"]
    checks=read(cons/"corruptions.json");r={"producer":p,"consumer":c,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if p["status"]=="passed_limited" and c["status"]=="passed" and exact and checks==["mass","epoch","version"] else "negative_or_inconclusive"}
    write(out,r);print("WORLD_P4RD_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
