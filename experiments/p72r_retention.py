"""P7.2R: recover verified P7.2 parents, no replay, disjoint diagnostic masks."""
import json,pathlib,resource,sys,time,traceback,zipfile,hashlib,io
import numpy as np
import p62_territory as t
import p6_horizon_r as b
from p3_exner import req
from p3_water import digest,sha
TERRAINS={"seed26061107":26061107,"seed26061108":26061108}
MODES=tuple(n+"_"+v for n in TERRAINS for v in ("live","frozen","outlet"))
MID=480;STEPS=720;RESERVED="seed26061108_live"
Base=b.Model;physical_z=b.zphys;old_rate=b.rate;old_sun=b.sun
def initial(mode):
    ds=t.initial(mode);ds.attrs["thermal_schema"]="P7.2-v1";return ds
def near(ds):
    return ds.core.values.astype(bool)&(np.abs(ds.x.values-16.)+np.abs(ds.y.values)<=6.)
def interior(ds):
    raw=ds.core.values.astype(bool)&(ds.x.values>=6)&(ds.x.values<=26)&(ds.y.values>=6)&(ds.y.values<=26)
    overlap=raw&near(ds);roi=raw&~near(ds)
    req(raw.sum()==121 and overlap.sum()==1 and np.array_equal(ds.x.values[overlap],np.array([16.])) and np.array_equal(ds.y.values[overlap],np.array([6.])) and roi.sum()==120,"corrected regions")
    return roi
class Model(Base):
    def flow(self,k,freeze=False):
        ds=self.ds;kind=ds.attrs["thermal_mode"].rsplit("_",1)[1]
        if kind!="outlet" or k<=MID:
            return super().flow(k,freeze or (kind=="frozen" and k>MID))
        old=b.zphys;z=np.where(near(ds),physical_z(ds),ds.z0.values)
        req(np.isfinite(z).all(),"hybrid geometry")
        try:
            b.zphys=lambda x:z.copy()
            ans=super().flow(k,False)
            req(np.array_equal(self.g.at_node["topographic__elevation"],z),"outlet geometry installed")
            return ans
        finally:b.zphys=old
def configure():
    t.MODES=MODES;t.SEEDS={m:TERRAINS[m.rsplit("_",1)[0]] for m in MODES};t.configure()
    b.initial=initial;b.Model=Model;b.MODES=MODES;b.STEPS=STEPS;b.MID=MID;b.RESTART={RESERVED:MID}
    b.rate=lambda mode,k:old_rate("periodic",k) if k<=MID else 0.
    b.sun=lambda mode,k:old_sun("periodic",k) if k<=MID else False
    b.forcing_total=lambda mode,k:tuple(x*9 for x in t.old_total("periodic",min(k,MID)))
def measure(ds,base):
    c=ds.core.values.astype(bool);roi=interior(ds);n=near(ds);req(roi.sum()==120 and n.sum()>0 and not np.any(roi&n),"regions")
    out=ds.attrs["out"]-base.attrs["out"];vapor=(ds.attrs["vapor_kg"]-base.attrs["vapor_kg"])/b.RHOW
    H=ds.H.values;W=ds.W.values;stock=float((H+W).sum())
    req(abs(stock+out+vapor-float((base.H.values+base.W.values).sum()))<=1e-8,"dry fork balance")
    return {"H":float(H.sum()),"W":float(W.sum()),"H_interior":float(H[roi].sum()),"W_interior":float(W[roi].sum()),"H_near_outlet":float(H[n].sum()),"W_near_outlet":float(W[n].sum()),"out":out,"vapor_m3":vapor}
def save_case(rep,mode,folder,rows,snaps,cuts):
    b.series(rows,folder/"series.npz")
    if mode.endswith("_live") and len(rows)>=MID:
        with np.load(folder/"prefix-original.npz",allow_pickle=False) as a,np.load(folder/"series.npz",allow_pickle=False) as q:
            req(set(a.files)==set(q.files) and all(a[k].dtype==q[k].dtype and np.array_equal(a[k],q[k][:MID]) for k in a.files),"combined prefix exact")
    rep["cases"][mode]={"steps":len(rows),"snapshots":snaps,"cuts":cuts,"last":rows[-1] if rows else None,"max_residuals":{n:max(abs(v[n]) for v in rows) for n in ("class_res","solid_res","water_res","energy_res","max_energy_op")} if rows else {},"limited_steps":sum(v["limited_nodes"]>0 for v in rows)}
ARCH=pathlib.Path("evidence/P7/P72-original/p72-retention.zip")
ARCH_SHA="cb9a53430913fbb25e2b864425682dde10e349318f01c99bd4a6378932dea8fd"
def verify_archive():
    req(ARCH.stat().st_size==550774 and sha(ARCH)==ARCH_SHA,"original archive")
    manifest=json.loads((ARCH.parent/"archive_manifest.json").read_text())
    req(manifest["zip_sha256"]==ARCH_SHA and manifest["parent_paths_verified"] and manifest["checkpoint_verified"],"archive manifest")
    with zipfile.ZipFile(ARCH) as z:
        req(z.testzip() is None,"CRC")
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(len(names)==len(set(names)) and set(names)==set(manifest["members"]),"archive members")
        for n in names:
            data=z.read(n);meta=manifest["members"][n]
            req(len(data)==meta["bytes"] and hashlib.sha256(data).hexdigest()==meta["sha256"],"member "+n)
        report=json.loads(z.read("reference/result.json"))
        req(report==json.loads((ARCH.parent/"readback.json").read_text()) and report["scientific_outcome"]=="invalid_or_incomplete" and not report["pairs"],"original report")
        for n,h in report["outputs"].items():
            req(hashlib.sha256(z.read("reference/"+n)).hexdigest()==h,"original output "+n)
    return report
def recover(live,folder,cp,report):
    case=report["cases"][live];snaps={};base="reference/"+live+"/"
    req(case["steps"]==MID and not case["cuts"],"original development only")
    with zipfile.ZipFile(ARCH) as z:
        for k in (0,240,MID):
            name=f"step{k:04d}.nc";path=folder/name;path.write_bytes(z.read(base+name))
            meta=case["snapshots"][str(k)];ds=b.read(path,meta,k);b.observe(ds)
            if k==0:req(digest(ds)==digest(initial(live)),"original initial identity")
            snaps[str(k)]=meta
        parent=ds;parent_sha=digest(parent)
        req(parent_sha==case["last"]["owner_sha"],"parent identity")
        prefix=folder/"prefix-original.npz";prefix.write_bytes(z.read(base+"series.npz"))
        req(sha(prefix)==report["outputs"][live+"/series.npz"],"original prefix SHA")
        with np.load(prefix,allow_pickle=False) as a:
            req(np.array_equal(a["step"],np.arange(1,MID+1)) and str(a["owner_sha"][-1])==parent_sha,"prefix clock and owner")
            req(all(a[k].shape==(MID,) for k in a.files),"prefix fields")
            rows=[{k:a[k][i].item() for k in a.files} for i in range(MID)]
        check=folder/"prefix-reserialized.npz";b.series(rows,check)
        with np.load(prefix,allow_pickle=False) as a,np.load(check,allow_pickle=False) as q:
            req(set(a.files)==set(q.files) and all(a[k].dtype==q[k].dtype and np.array_equal(a[k],q[k]) for k in a.files),"prefix reserialization exact")
        if live==RESERVED:
            d=cp/live;d.mkdir()
            for n in ("owner.nc","manifest.json"):(d/n).write_bytes(z.read("checkpoint/"+live+"/"+n))
            meta=json.loads((d/"manifest.json").read_text())
            req(meta["step"]==MID and meta["mode"]==live and digest(b.read(d/"owner.nc",meta,MID))==parent_sha,"archived checkpoint exact")
    return parent,rows,snaps
def producer(dest,checkpoint):
    out=pathlib.Path(dest);out.mkdir();cp=pathlib.Path(checkpoint);cp.mkdir();start=time.monotonic();RBD=b.load_provider(out)
    original=verify_archive()
    rep={"experiment":"P7.2R","cases":{},"failed_preregistered_gates":[],"pairs":{},"source_archive_sha":ARCH_SHA,"recovered":{}};fail=rep["failed_preregistered_gates"]
    for terrain in TERRAINS:
        live=terrain+"_live";folder=out/live;folder.mkdir();m=None;k=0;rows=[];snaps={};cuts={}
        try:
            parent,rows,snaps=recover(live,folder,cp,original);parent_sha=digest(parent);k=MID
            rep["recovered"][live]={"steps_reused":MID,"parent_sha":parent_sha,"prefix_exact":True,"roi_nodes":int(interior(parent).sum())}
        except Exception as e:
            traceback.print_exc();fail.append(live+" recovery:"+repr(e))
            if m is not None:snaps["last_valid"]=b.snap(m.ds,folder/"last_valid.nc")
            save_case(rep,live,folder,rows,snaps,cuts);continue
        for kind in ("live","frozen","outlet"):
            mode=terrain+"_"+kind
            if kind!="live":
                folder=out/mode;folder.mkdir();rows=[];snaps={};cuts={}
            m=None;k=MID
            try:
                ds=parent.copy(deep=True);ds.attrs["thermal_mode"]=mode
                req(all(np.array_equal(ds[n].values,parent[n].values) for n in parent.variables),"fork arrays")
                req(all(ds.attrs[n]==parent.attrs[n] for n in parent.attrs if n!="thermal_mode"),"fork ledger")
                b.validate(ds,MID)
                if kind!="live":snaps[str(MID)]=b.snap(ds,folder/"step0480.nc")
                m=Model(ds,RBD);req(digest(m.ds)==digest(ds),"fork restore")
                cuts[str(MID)]=measure(ds,parent)
                for k in range(MID+1,STEPS+1):
                    row,_=m.advance(k);rows.append(row)
                    if k in (600,720):
                        cuts[str(k)]=measure(m.ds,parent);b.observe(m.ds)
                        snaps[str(k)]=b.snap(m.ds,folder/f"step{k:04d}.nc")
                        np.savez_compressed(folder/f"map{k:04d}.npz",H=m.ds.H.values,W=m.ds.W.values,z=physical_z(m.ds),z0=m.ds.z0.values,roi=interior(m.ds),near_outlet=near(m.ds))
                req(digest(parent)==parent_sha,"parent mutation")
            except Exception as e:
                traceback.print_exc();fail.append(mode+" dry:"+repr(e))
                if m is not None:snaps["last_valid"]=b.snap(m.ds,folder/"last_valid.nc")
            save_case(rep,mode,folder,rows,snaps,cuts)
        if all(len(rep["cases"][terrain+"_"+q]["cuts"])==3 for q in ("live","frozen","outlet")):
            checks={}
            for k in ("600","720"):
                a,f,o=(rep["cases"][terrain+"_"+q]["cuts"][k] for q in ("live","frozen","outlet"))
                d={"H_live_minus_frozen":a["H"]-f["H"],"H_interior_live_minus_frozen":a["H_interior"]-f["H_interior"],"out_frozen_minus_live":f["out"]-a["out"],"H_interior_live_minus_outlet":a["H_interior"]-o["H_interior"],"out_outlet_minus_live":o["out"]-a["out"]}
                d["pass"]=bool(d["H_live_minus_frozen"]>=.5 and d["H_interior_live_minus_frozen"]>=.25 and d["out_frozen_minus_live"]>=.5 and d["H_interior_live_minus_outlet"]>=.25 and d["out_outlet_minus_live"]>=.25);checks[k]=d
            rep["pairs"][terrain]={"parent_sha":parent_sha,"windows":checks,"joint_gate":all(x["pass"] for x in checks.values())}
        else:fail.append(terrain+" incomplete cuts")
    if len(rep["cases"])!=6 or len(rep["pairs"])!=2:fail.append("incomplete")
    rep["functional_pass_count"]=sum(v["joint_gate"] for v in rep["pairs"].values())
    rep["scientific_outcome"]="invalid_or_incomplete" if fail else {0:"negative_limited",1:"inconclusive",2:"positive_limited"}[rep["functional_pass_count"]]
    rep["wall_seconds"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["outputs"]={str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file()}
    (out/"result.json").write_text(json.dumps(rep,indent=2,sort_keys=True)+"\n");print("WORLD_RETENTION_R_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    if fail:raise SystemExit(1)
if __name__=="__main__":
    configure()
    {"produce":producer,"consume":b.consumer,"compare":b.compare}[sys.argv[1]](*sys.argv[2:])
