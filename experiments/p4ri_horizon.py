"""P4RI: same H physics, limited horizon and independent causal outcomes."""
import hashlib,json,math,pathlib,resource,shutil,sys,time,traceback
import numpy as np
import p4ri_coupled as c
from p3_water import req
ix=c.ix
P=pathlib.Path(__file__).resolve().parent
raw=(P/"p4rh_coupled.py").read_bytes()
req(c.gitblob(raw)=="dc0ae9edfde46ab36d4a1ed361ad34aa0e300579" and raw.count(b"240<=k<=260")==1 and (P/"p4ri_coupled.py").read_bytes()==raw.replace(b"240<=k<=260",b"240<=k<=480"),"only horizon")
SAMPLES=(260,261,315,370,425,480)
read=c.read;write=c.write
def parents(out):
    p=pathlib.Path("evidence/P4/P4RH");out.mkdir()
    with ix.verified(p,"p4rh-coupled.zip","80852ea987d4fe91d6aef6dc01922ca5bc08f42673ededbec77bf57002c504c5",11986230,508) as f:
        r=json.loads(f.read("p4rh-comparison.json"));req(r==read(p/"readback.json") and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","parent report")
        pp={}
        for n in ("dry","no_mix"):
            d=out/n;d.mkdir()
            for name in ("territory.nc","sidecar.json","manifest.json"):(d/name).write_bytes(f.read(f"p4rh-producer/{n}/step260/{name}"))
            ds,s=c.load(d,260);req(c.combined(ds,s)==r["producer"]["cases"][n]["last_owner"] and s["case"]==n,"parent owner");pp[n]=(ds,s)
        return pp
def tracehash(tr):
    h=hashlib.sha256()
    for n in sorted(tr):
        a=np.ascontiguousarray(tr[n]);header=json.dumps([n,a.dtype.str,list(a.shape)],separators=(",",":")).encode()
        h.update(len(header).to_bytes(8,"little"));h.update(header);h.update(a.tobytes())
    return h.hexdigest()
def step(m,k,observed=False):
    old=m.side["air"];q=np.asarray(old["v"])/(np.asarray(old["D"])+np.asarray(old["v"]))
    if observed:c.observe(m.ds,m.side)
    row,tr=m.advance(k)
    if observed:c.observe(m.ds,m.side)
    before=c.combined(m.ds,m.side);core=m.ds.core.values.astype(bool)
    T=tr["exchange_surface_T"];H=tr["H_before_evap"][core];mass=tr["exchange_mass"]
    proposal=np.array([ix.a.DENS*m.side["ce"]*ix.a.WIND*ix.A*ix.DT*ix.a.qsat(float(t)) for t in T])
    dry=np.array([ix.a.limit([float(p)],[float(h*ix.RHO)],[0.],[0])[0] for p,h in zip(proposal,H)])
    pos=np.maximum(mass,0.);actual=math.fsum(pos.tolist());ref=math.fsum(dry.tolist());cond=math.fsum(np.maximum(-mass,0.).tolist())
    req(np.all(q>=0) and np.all(pos<=dry+1e-12) and c.combined(m.ds,m.side)==before,"diagnostic")
    row["trace_sha256"]=tracehash(tr);row["feedback"]={"q_range":float(np.ptp(q)),"q_max":float(q.max()),"evap_real_kg":actual,"evap_dry_same_state_kg":ref,"suppression":1-actual/ref if ref>1e-12 else None,"condensed_kg":cond,"condensing_ids":[int(j) for j in np.flatnonzero(core)[mass<0]],"gross_edge_vapor_kg":math.fsum(np.abs(tr["exchange_edge_flux"][:,2]).tolist())}
    return row,tr
def evolve(ds,side,RBD,out,last,deadline,cp=None,fork=False):
    out.mkdir();t=time.monotonic();cpu=time.process_time();m=c.Coupled(ds,side,RBD);start=side["epoch"];before=c.combined(ds,side);rows=[];snaps={};r={"status":"running","attempted_step":None}
    try:
        snaps[str(start)]=c.save(m.ds,m.side,out/f"step{start}")
        for k in range(start+1,last+1):
            if time.monotonic()>=deadline:r["status"]="budget";break
            r["attempted_step"]=k;row,tr=step(m,k)
            if fork and k==start+1:
                other=c.Coupled(ds,side,RBD);rr,tt=step(other,k,True)
                r["observation_fork_exact"]=rr==row and c.combined(other.ds,other.side)==c.combined(m.ds,m.side) and all(np.array_equal(tr[n],tt[n]) for n in tr)
                req(r["observation_fork_exact"],"observation");np.savez_compressed(out/"fork_observed.npz",**tt)
            req(all(m.ds.attrs[n]==side["base_ledger"][n] for n in ("rain","rain_J","shortwave_J",*c.FROZEN)),"forcing/history")
            rows.append(row)
            if k in SAMPLES:
                snaps[str(k)]=c.save(m.ds,m.side,out/f"step{k}");np.savez_compressed(out/f"step{k}.npz",**tr)
                if k==370 and cp is not None:shutil.copytree(out/f"step{k}",cp)
        req(c.combined(ds,side)==before,"source mutation")
        if len(rows)==last-start:r["status"]="passed"
    except ValueError as e:traceback.print_exc();r.update(status="guard_failure",error=str(e))
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    if str(m.side["epoch"]) not in snaps:
        try:snaps["last_valid"]=c.save(m.ds,m.side,out/"last_valid")
        except Exception as e:r["snapshot_error"]=repr(e)
    f=[x["feedback"] for x in rows];streak=maxstreak=0
    for x in f:
        ok=x["suppression"] is not None and x["suppression"]>=.01 and x["q_max"]>0 and x["evap_real_kg"]>0
        streak=streak+1 if ok else 0;maxstreak=max(streak,maxstreak)
    r.update(steps=len(rows),last_epoch=m.side["epoch"],last_owner=c.combined(m.ds,m.side),last_sidecar=m.side,snapshots=snaps,max_feedback_streak=maxstreak,evap_kg=math.fsum(x["evap_real_kg"] for x in f),cond_kg=math.fsum(x["condensed_kg"] for x in f),first_cond_epoch=next((x["step"] for x in rows if x["feedback"]["condensed_kg"]>0),None),condensing_ids=sorted(set(j for x in f for j in x["condensing_ids"])),wall_s=time.monotonic()-t,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:r["max_residuals"]={n:max(abs(x[n]) for x in rows) for n in ("solid_res_m3","water_res_kg","enthalpy_res_J","signed_step_water_kg","signed_step_enthalpy_J","max_energy_op")}
    write(out/"rows.json",rows);write(out/"result.json",r);return m.ds,m.side,r
def produce(out,cp):
    out.mkdir();t=time.monotonic();deadline=t+120;r={"experiment":"P4RI","cases":{},"gates":{},"status":"running"};g=r["gates"]
    try:
        c.setup();pp=parents(out/"parents");RBD=c.kernel.b.load_provider(out);g["parents"]=True;final={}
        for n in ("dry","no_mix"):
            ds,s=pp[n];d,z,rr=evolve(ds,s,RBD,out/n,480,deadline,cp if n=="dry" else None,n=="dry");r["cases"][n]=rr;final[n]=(d,z);write(out/"result.json",r)
        g["complete"]=all(x["status"]=="passed" and x["steps"]==220 for x in r["cases"].values());g["observation"]=r["cases"]["dry"].get("observation_fork_exact",False)
        if g["complete"]:
            x,y=(r["cases"][n] for n in ("dry","no_mix"));den=y["evap_kg"];delta=abs(x["evap_kg"]-den)/den if den>1e-12 else None
            r["hypotheses"]={"F":("supported" if delta>=.01 else "not_supported") if delta is not None else "inconclusive","relative_evap_difference":delta,"R":"supported" if x["cond_kg"]>1e-8 else "not_supported","no_mix_return_kg":y["cond_kg"]}
            a,b=final["dry"][0],final["no_mix"][0]
            r["effects"]={"max_relief_m":float(np.max(np.abs(c.zphys(a)-c.zphys(b)))),"max_H_m3":float(np.max(np.abs(a.H.values-b.H.values))),"max_E_J":float(np.max(np.abs(a.E_sensible_J.values-b.E_sensible_J.values)))}
        else:r["hypotheses"]={"F":"inconclusive","R":"inconclusive"}
        r["status"]="completed_limited" if all(g.values()) else "inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;write(out/"result.json",r);print("WORLD_P4RI_PRODUCER "+json.dumps({k:v for k,v in r.items() if k!="cases"},sort_keys=True,allow_nan=False),flush=True)
    return int(not cp.exists() or r.get("cases",{}).get("dry",{}).get("status")!="passed")
def consume(cp,out):
    c.setup();t=time.monotonic();ds,side=c.load(cp,370);out.mkdir();RBD=c.kernel.b.load_provider(out);checks=[]
    for kind in ("territory","sidecar","graph","epoch","version"):
        p=out/("bad-"+kind);shutil.copytree(cp,p)
        if kind in ("territory","sidecar"):
            f=p/("territory.nc" if kind=="territory" else "sidecar.json");raw=bytearray(f.read_bytes());raw[-1]^=1;f.write_bytes(raw)
        elif kind=="graph":
            s=read(p/"sidecar.json");s["air"]["edges"][0][2]+=.001;write(p/"sidecar.json",s);m=read(p/"manifest.json");m["sidecar_sha256"]=c.filehash(p/"sidecar.json");m["owner"]=c.combined(ds,s);write(p/"manifest.json",m)
        else:
            m=read(p/"manifest.json");m[kind]=369 if kind=="epoch" else "wrong";write(p/"manifest.json",m)
        try:c.load(p,370)
        except ValueError as e:
            if kind=="graph":req(str(e)=="air graph identity","semantic rejection reason")
            checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);_,_,r=evolve(ds,side,RBD,out/"suffix",480,t+60);return int(r["status"]!="passed")
def compare(prod,cons,out):
    c.setup();p=read(prod/"result.json");q=read(cons/"suffix/result.json");a=prod/"dry";b=cons/"suffix";checks=read(cons/"corruptions.json")
    exact=read(a/"rows.json")[110:]==read(b/"rows.json") and p["cases"]["dry"]["last_owner"]==q["last_owner"]
    for k in (370,425,480):
        ds,s=c.load(a/f"step{k}",k);d,z=c.load(b/f"step{k}",k);exact=exact and c.combined(ds,s)==c.combined(d,z)
        if k>370:
            with np.load(a/f"step{k}.npz",allow_pickle=False) as x,np.load(b/f"step{k}.npz",allow_pickle=False) as y:exact=exact and set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files)
    r={"producer":p,"consumer":q,"restart_exact":exact,"corruptions_rejected":checks,"status":"completed_limited" if p["status"]=="completed_limited" and q["status"]=="passed" and exact and checks==["territory","sidecar","graph","epoch","version"] else "inconclusive"}
    write(out,r);print("WORLD_P4RI_JSON "+json.dumps({"status":r["status"],"restart_exact":exact,"corruptions_rejected":checks,"hypotheses":p.get("hypotheses"),"effects":p.get("effects"),"cases":{n:{k:v for k,v in x.items() if k not in ("snapshots","last_sidecar","condensing_ids")} for n,x in p["cases"].items()}},sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="completed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
