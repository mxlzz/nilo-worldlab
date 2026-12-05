"""P4RE: bounded extension and instantaneous counterfactual accepted dry-air evaporation."""
import hashlib,json,math,pathlib,resource,shutil,sys,time,traceback,zipfile
import numpy as np
from p3_water import req
import p4re_coupled as c
import p4rb_interface as ix
P=pathlib.Path(__file__).resolve().parent
raw=(P/"p4rc_coupled.py").read_bytes()
req(c.gitblob(raw)=="7cd460f249fab696be55336b851634514b367f4c" and raw.count(b"240<=k<=260")==1 and (P/"p4re_coupled.py").read_bytes()==raw.replace(b"240<=k<=260",b"240<=k<=480"),"only administrative horizon extension")
VERSION="P4RE-v1";SAMPLES=(260,261,315,370,425,480)
def write(p,r):c.write(p,r)
def read(p):return c.read(p)
def parent(out):
    p=pathlib.Path("evidence/P4/P4RC")
    with ix.verified(p,"p4rc-coupled.zip","e93d50f8fa4abcd14e3def1910f9b3e92fd369240618b28bf971669faa62f7dc",7196254,416) as f:
        r=json.loads(f.read("p4rc-comparison.json"));req(r==read(p/"readback.json") and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","parent report")
        out.mkdir();parents={}
        for n in ("dry","mixed","sham"):
            d=out/n;d.mkdir()
            for name in ("territory.nc","sidecar.json","manifest.json"):(d/name).write_bytes(f.read(f"p4rc-producer/{n}/step260/{name}"))
            ds,s=c.load(d,260);req(c.combined(ds,s)==r["producer"]["cases"][n]["last_owner"] and s["case"]==n,"parent owner")
            parents[n]=(ds,s)
        return parents
def tracehash(tr):
    h=hashlib.sha256()
    for n in sorted(tr):
        a=np.ascontiguousarray(tr[n]);header=json.dumps([n,a.dtype.str,list(a.shape)],separators=(",",":")).encode()
        h.update(len(header).to_bytes(8,"little"));h.update(header);h.update(a.tobytes())
    return h.hexdigest()
def diagnostic(m,row,tr):
    before=c.combined(m.ds,m.side);core=m.ds.core.values.astype(bool);E=row["exchange"]
    T=tr["exchange_surface_T"];H=tr["H_before_evap"][core];q=E["initial_q"]
    proposal=[ix.a.DENS*m.side["ce"]*ix.a.WIND*ix.A*ix.DT*ix.a.qsat(float(t)) for t in T]
    dry=ix.a.limit(proposal,(H*ix.RHO).tolist(),[0.],[0]*len(H))
    dry_total=math.fsum(max(float(v),0.) for v in dry);actual=math.fsum(max(float(v),0.) for v in tr["exchange_mass"])
    req(q>=0 and actual<=dry_total+1e-12 and c.combined(m.ds,m.side)==before,"counterfactual/immutability")
    return {"air_q":q,"evap_real_kg":actual,"evap_dry_same_state_kg":dry_total,"suppression":1-actual/dry_total if dry_total>1e-12 else None}
def evolve(ds,side,RBD,out,last,deadline,checkpoint_dir=None,fork=False):
    out.mkdir();wall=time.monotonic();cpu=time.process_time();m=c.Coupled(ds,side,RBD);start=side["epoch"];before=c.combined(ds,side);rows=[];snaps={};r={"status":"running","attempted_step":None};streak=maxstreak=0
    try:
        snaps[str(start)]=c.save(m.ds,m.side,out/f"step{start}")
        for step in range(start+1,last+1):
            if time.monotonic()>=deadline:r["status"]="budget";break
            r["attempted_step"]=step
            row,tr=m.advance(step);row["trace_sha256"]=tracehash(tr);row["feedback"]=diagnostic(m,row,tr)
            if fork and step==start+1:
                other=c.Coupled(ds,side,RBD);c.observe(other.ds,other.side);rr,tt=other.advance(step);c.observe(other.ds,other.side)
                rr["trace_sha256"]=tracehash(tt);rr["feedback"]=diagnostic(other,rr,tt)
                r["observation_fork_exact"]=rr==row and c.combined(other.ds,other.side)==c.combined(m.ds,m.side) and all(np.array_equal(tr[n],tt[n]) for n in tr)
                req(r["observation_fork_exact"],"observation fork")
                np.savez_compressed(out/"fork_observed.npz",**tt)
            req(all(m.ds.attrs[n]==side["base_ledger"][n] for n in ("rain","rain_J","shortwave_J",*c.FROZEN)),"forcing/history")
            f=row["feedback"];ok=f["suppression"] is not None and f["suppression"]>=.01 and f["air_q"]>0 and f["evap_real_kg"]>0
            streak=streak+1 if ok else 0;maxstreak=max(streak,maxstreak)
            rows.append(row)
            if step in SAMPLES:
                snaps[str(step)]=c.save(m.ds,m.side,out/f"step{step}");np.savez_compressed(out/f"step{step}.npz",**tr)
                if step==370 and checkpoint_dir is not None:shutil.copytree(out/f"step{step}",checkpoint_dir)
        req(c.combined(ds,side)==before,"source mutation")
        if len(rows)==last-start:r["status"]="passed"
    except ValueError as e:traceback.print_exc();r.update(status="guard_failure",error=str(e))
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    if str(m.side["epoch"]) not in snaps:
        try:snaps["last_valid"]=c.save(m.ds,m.side,out/"last_valid")
        except Exception as e:r["snapshot_error"]=repr(e)
    r.update(steps=len(rows),last_epoch=m.side["epoch"],last_owner=c.combined(m.ds,m.side),last_sidecar=m.side,snapshots=snaps,max_feedback_streak=maxstreak,wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:
        fb=[z["feedback"] for z in rows];sup=[z["suppression"] for z in fb if z["suppression"] is not None]
        r.update(max_suppression=max(sup) if sup else None,first_feedback=fb[0],last_feedback=fb[-1],max_residuals={n:max(abs(x[n]) for x in rows) for n in ("solid_res_m3","water_res_kg","enthalpy_res_J","signed_step_water_kg","signed_step_enthalpy_J","max_energy_op")})
    write(out/"rows.json",rows);write(out/"result.json",r);return m.ds,m.side,r
def produce(out,cp):
    out.mkdir();t=time.monotonic();deadline=t+120;r={"experiment":"P4RE","gates":{},"cases":{},"status":"running"};g=r["gates"]
    try:
        c.setup();pp=parent(out/"parents");RBD=c.kernel.b.load_provider(out);g["parents"]=True;final={}
        for n in ("dry","mixed","sham"):
            ds,s=pp[n];d,z,rr=evolve(ds,s,RBD,out/n,480,deadline,cp if n=="dry" else None,n=="dry");r["cases"][n]=rr;final[n]=(d,z);write(out/"result.json",r)
        g["complete"]=all(x["status"]=="passed" and x["steps"]==220 for x in r["cases"].values())
        g["observation"]=r["cases"]["dry"].get("observation_fork_exact",False)
        g["feedback"]=r["cases"]["dry"]["max_feedback_streak"]>=10
        sh=final["sham"][1];g["sham"]=sh["air"]==sh["air_initial"] and all(v==0 for v in sh["internal"].values())
        if g["complete"]:
            z=final["sham"][0];r["effects_vs_sham"]={n:{"max_relief_m":float(np.max(np.abs(c.zphys(d)-c.zphys(z)))),"max_H_m3":float(np.max(np.abs(d.H.values-z.H.values))),"max_E_J":float(np.max(np.abs(d.E_sensible_J.values-z.E_sensible_J.values)))} for n,(d,s) in final.items() if n!="sham"}
        if cp.exists():
            m=read(cp/"manifest.json");write(cp/"extension.json",{"version":VERSION,"epoch":370,"owner":m["owner"]})
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_P4RE_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
    return int(r["cases"].get("dry",{}).get("status")!="passed" or not cp.exists() or r["status"]=="instrument_failure")
def load(cp):
    m=read(cp/"extension.json");req(set(m)=={"version","epoch","owner"} and m["version"]==VERSION and m["epoch"]==370,"extension identity")
    ds,s=c.load(cp,370);req(c.combined(ds,s)==m["owner"],"extension owner");return ds,s
def consume(cp,out):
    t=time.monotonic();c.setup();ds,s=load(cp);out.mkdir();RBD=c.kernel.b.load_provider(out);checks=[]
    for n in ("territory","sidecar","epoch","version"):
        p=out/("bad-"+n);shutil.copytree(cp,p)
        if n in ("territory","sidecar"):
            path=p/("territory.nc" if n=="territory" else "sidecar.json");raw=bytearray(path.read_bytes());raw[-1]^=1;path.write_bytes(raw)
        else:
            m=read(p/"extension.json");m[n]=369 if n=="epoch" else "wrong";write(p/"extension.json",m)
        try:load(p)
        except ValueError:checks.append(n)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);_,_,r=evolve(ds,s,RBD,out/"suffix",480,t+60);return int(r["status"]!="passed")
def compare(prod,cons,out):
    c.setup();p=read(prod/"result.json");q=read(cons/"suffix/result.json");a=prod/"dry";b=cons/"suffix";checks=read(cons/"corruptions.json")
    exact=read(a/"rows.json")[110:]==read(b/"rows.json") and p["cases"]["dry"]["last_owner"]==q["last_owner"]
    for step in (370,425,480):
        ds,s=c.load(a/f"step{step}",step);d,z=c.load(b/f"step{step}",step);exact=exact and c.combined(ds,s)==c.combined(d,z)
        if step>370:
            with np.load(a/f"step{step}.npz",allow_pickle=False) as x,np.load(b/f"step{step}.npz",allow_pickle=False) as y:exact=exact and set(x.files)==set(y.files) and all(np.array_equal(x[n],y[n]) for n in x.files)
    r={"producer":p,"consumer":q,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if p["status"]=="passed_limited" and q["status"]=="passed" and exact and checks==["territory","sidecar","epoch","version"] else "negative_or_inconclusive"}
    write(out,r);print("WORLD_P4RE_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
