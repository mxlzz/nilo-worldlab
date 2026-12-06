"""WL-SR-03A prospective formation; unmodified P72K candidate and P6R restart."""
import hashlib,inspect,json,pathlib,resource,sys,time,traceback,zipfile
from importlib.metadata import version
import numpy as np
import xarray as xr
import p72k_integration as k
import p6_horizon_r as b
import p62_territory as t
import wl_sr02_geometry as geom
import p3rq_geometry as q
MODES=("seed26061201_live","seed26061202_live"); RESERVED=MODES[1]
def req(x,m):
    if not bool(x):raise ValueError(m)
def write(p,o):p.write_text(json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+"\n")
def configure():
    k.NEW=k.MODES=MODES;k.RESERVED=RESERVED;k.configure()
    req((b.DX,b.A,b.PHI,b.DT,b.STEPS,b.MID,b.CYCLE)==(2.,4.,.4,.1,480,240,240),"profile")
    req(b.RESTART=={RESERVED:240},"restart")
def check_archive():
    p=pathlib.Path("evidence/P7/P72K");m=json.loads((p/"archive_manifest.json").read_text())
    raw=(p/"p72k-integration.zip").read_bytes()
    req(hashlib.sha256(raw).hexdigest()==m["zip_sha256"]=="87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe" and len(raw)==m["zip_bytes"],"P72K archive")
    with zipfile.ZipFile(p/"p72k-integration.zip") as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names)) and set(names)==set(m["members"]),"P72K members")
        for n,v in m["members"].items():
            a=z.read(n);req(len(a)==v["bytes"] and hashlib.sha256(a).hexdigest()==v["sha256"],"P72K member "+n)
    return {"zip_sha256":m["zip_sha256"],"members":len(names)}
def initial(mode):
    ds=k.initial(mode);c=ds.core.values.astype(bool);z=1.+.025*ds.y.values+.003*ds.x.values;delta=ds.z0.values-z
    req(b.digest(ds)==b.digest(k.initial(mode)),"generation")
    req(c.sum()==225 and len(c)==289 and np.flatnonzero(ds.status.values==1).tolist()==[8],"topology")
    req(np.array_equal(ds.z0.values[~c],z[~c]) and abs(delta[c].sum())<=1e-10 and abs(np.max(np.abs(delta[c]))-.04)<=1e-12,"terrain")
    req(np.max(np.abs(b.zphys(ds)-ds.z0.values))<=1e-12,"derived terrain")
    V=b.total(ds)
    req(np.allclose(V[c],.48,rtol=0,atol=1e-12) and np.all(V[~c]==0),"solid")
    req(all(np.all(x[c]==.16) and np.all(x[~c]==0) for x in (ds.W.values,ds.H.values)),"water")
    req(np.allclose(b.fraction(ds),t.fractions(ds),rtol=0,atol=1e-12),"composition")
    req(np.max(np.abs(b.temp(ds.E_sensible_J.values,b.capacity(V,ds.W.values,ds.H.values),c)[c]-300.))<=1e-12,"temperature")
    for step in range(1,481):
        rr,sw=k.forcing_total(mode,step)
        # Forcing totals from unmodified P72K clock, compared to direct sum.
        rain=sum(k.rate(mode,i)*b.DT*b.A*225 for i in range(1,step+1))
        solar=sum(.8*600*b.A*b.DT*225 for i in range(1,step+1) if k.sun(mode,i))
        req(abs(rr-rain)<=1e-10 and abs(sw-solar)<=1e-6,"forcing")
    req(all(k.rate(mode,i)==0. and not k.sun(mode,i) for i in range(241,481)),"dry forcing")
    k.validate(ds,0);return ds
def produce(out,cp):
    out.mkdir(parents=True);cp.mkdir(parents=True);start=time.monotonic();cpu=time.process_time()
    r={"experiment":"WL-SR-03A","cases":{},"failed_preregistered_gates":[],"attempted_advances":0}
    try:
        req(version("landlab")=="2.11.0","provider");r["prior_archive"]=check_archive();k.verify_j()
        configure();RBD=b.load_provider(out)
        for mode in MODES:
            f=out/mode;f.mkdir();rows=[];snaps={};m=None;st=time.monotonic()
            try:
                ds=initial(mode);m=k.Candidate(ds,RBD);b.observe(m.ds)
                snaps["0"]=b.snap(m.ds,f/"step0000.nc")
                for i in range(1,481):
                    r["attempted_advances"]+=1
                    row,_=m.advance(i);rows.append(row)
                    if i in (240,480):
                        b.observe(m.ds);snaps[str(i)]=b.snap(m.ds,f/f"step{i:04d}.nc")
                    if i==240 and mode==RESERVED:
                        meta=b.snap(m.ds,cp/"owner.nc");meta.update(mode=mode,step=240);write(cp/"manifest.json",meta)
                        for n,v in (("thermal_schema","P7.2-v1"),("infiltration_model","legacy"),("infiltration_K_m_s",0.)):
                            alt=m.ds.copy(deep=True);alt.attrs[n]=v
                            try:k.validate(alt,240)
                            except ValueError:r.setdefault("schema_controls",{})[n]=True
                            else:raise ValueError("accepted bad metadata "+n)
                measures=t.measures(m.ds)
                req(measures["max_dz_m"]>1e-4 and measures["fine_change"]>1e-5 and all(m.ds.attrs[n]>0 for n in ("infiltration","erosion","vapor_kg","out")),"evolution")
            except Exception as e:
                traceback.print_exc();r["failed_preregistered_gates"].append(mode+":"+repr(e))
                if m is not None:
                    try:snaps["last_valid"]=b.snap(m.ds,f/"last_valid.nc")
                    except Exception:traceback.print_exc()
            finally:
                b.series(rows,f/"series.npz")
                r["cases"][mode]={"steps":len(rows),"snapshots":snaps,"last":rows[-1] if rows else None,"limited_steps":sum(x["limited_nodes"]>0 for x in rows),"max_residuals":{n:max(abs(x[n]) for x in rows) for n in ("class_res","solid_res","water_res","energy_res","max_energy_op")} if rows else {},"wall_seconds":time.monotonic()-st}
                if len(rows)==480:r["cases"][mode]["measures"]=t.measures(m.ds)
                write(out/"partial.json",r)
        req(len(r["cases"])==2 and r["attempted_advances"]==960 and len(r.get("schema_controls",{}))==3,"coverage")
    except Exception as e:traceback.print_exc();r["failed_preregistered_gates"].append("setup:"+repr(e))
    r.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    r["outputs"]={str(p.relative_to(out)):b.sha(p) for p in out.rglob("*") if p.is_file()}
    write(out/"result.json",r);print(json.dumps(r,sort_keys=True));return int(bool(r["failed_preregistered_gates"]))
def consume(cp,out):
    configure();start=time.monotonic();cpu=time.process_time();b.consumer(str(cp),str(out))
    write(out/"cost.json",{"wall_s":time.monotonic()-start,"cpu_s":time.process_time()-cpu,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
def compare(p,c,out):
    configure();b.compare(str(p),str(c),str(out))
def geometry(p,out):
    out.mkdir(parents=True);start=time.monotonic()
    raw=pathlib.Path(inspect.getsourcefile(geom.DepressionFinderAndRouter)).read_bytes()
    source=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
    req(version("landlab")=="2.11.0" and source=="3205fa8d9ace6de64f02d10f9537a00b98d48697","DFR source")
    r={"version":version("landlab"),"source_blob":source,"physical_advances":0,"calls":0,"fixtures":{},"trajectories":{}}
    expected={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
    for name in q.FIX:
        o=q.owner(name);g,d=q.make(o);x=q.snapshot(g,d,o);r["calls"]+=1
        req(x["owner_before"]==x["owner_after"]==q.digest(o) and x["grid_z"]==o["z"] and x["grid_H_m3"]==o["H_m3"] and x["grid_status"]==o["status"] and not x["flow_fields"],"fixture immutable "+name)
        if name!="closed":
            x["oracle_depth"],x["oracle_escape"]=geom.oracle(o)
            req("error" not in x and np.max(np.abs(np.array(x["depth"])-x["oracle_depth"]))<=1e-12,"fixture oracle "+name)
            req([(v["nodes"],v["sill"],v["capacity_m3"]) for v in x["groups"]]==expected[name],"fixture analytical "+name)
        else:req("requires that there is at least one open boundary node" in x.get("error",""),"closed fixture")
        r["fixtures"][name]={"input":o,"query":x}
    write(out/"partial.json",r)
    report=json.loads((p/"result.json").read_text())
    for mode in MODES:
        rows=[];base=None
        for step in (0,240,480):
            path=p/mode/f"step{step:04d}.nc";raw=path.read_bytes();meta=report["cases"][mode]["snapshots"][str(step)]
            req(hashlib.sha256(raw).hexdigest()==meta["sha256"],"snapshot bytes")
            ds,before,o,z0,bed=geom.read_owner(raw,17,step)
            req(b.digest(ds)==meta["owner_sha"],"snapshot owner")
            if base is None:
                base=(z0,bed,o["status"]);req(np.max(np.abs(np.array(z0)-o["z"]))<=1e-12,"z0")
            req(base==(z0,bed,o["status"]),"fixed geometry")
            x=geom.query(o);r["calls"]+=1;req(geom.signature(ds)==before,"owner mutation")
            rows.append({"step":step,"sha256":meta["sha256"],"owner_sha":meta["owner_sha"],"owner_before":before,"owner_after":geom.signature(ds),"input":o,"query":x})
            if step==0:
                fresh=geom.query(o);r["calls"]+=1
                hz={**o,"H_m3":[0.]*len(o["z"])};hzero=geom.query(hz);r["calls"]+=1
        r["trajectories"][mode]={"rows":rows,"fresh":fresh,"hzero":{"input":hz,"query":hzero}}
        write(out/"partial.json",r)
    req(r["calls"]==16,"query budget");r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(out/"result.json",r)
if __name__=="__main__":
    action=sys.argv[1];args=list(map(pathlib.Path,sys.argv[2:]))
    sys.exit({"produce":produce,"consume":consume,"compare":compare,"geometry":geometry}[action](*args))
