"""P7.2D: local causal diagnosis, exact historical operators, no changed guard."""
import hashlib,json,pathlib,zipfile,time,sys,traceback,resource
import numpy as np
import p72f_retention as f
import p6_horizon_r as b
import p3_pore as pore
from p3_water import digest,sha
from p3_exner import req
ARCH=pathlib.Path("evidence/P7/P72F/p72f-retention.zip")
ASHA="d669054f69aeade531f3611bd93d7ccf7b2cdf58badab1db5d0056aaa2ee2a7f"
def parents(out):
    req(ARCH.stat().st_size==908718 and sha(ARCH)==ASHA,"archive identity")
    man=json.loads((ARCH.parent/"archive_manifest.json").read_text())
    req(man["zip_sha256"]==ASHA and man["reports_equal"],"manifest")
    with zipfile.ZipFile(ARCH) as z:
        req(z.testzip() is None,"CRC")
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(len(names)==len(set(names)) and set(names)==set(man["members"]),"members")
        for n in names:
            raw=z.read(n);m=man["members"][n]
            req(len(raw)==m["bytes"] and hashlib.sha256(raw).hexdigest()==m["sha256"],"member "+n)
        old=json.loads(z.read("reference/result.json"))
        req(old==json.loads((ARCH.parent/"readback.json").read_text()) and old["scientific_outcome"]=="invalid_or_incomplete","report")
        result={}
        for seed in f.TERRAINS:
            mode=seed+"_live";path=out/(seed+"-parent.nc")
            path.write_bytes(z.read("reference/"+mode+"/step0480.nc"))
            result[seed]=b.read(path,old["cases"][mode]["snapshots"]["480"],480)
    return result
class Probe(f.Model):
    def flow(self,k,freeze=False):
        ans=super().flow(k,freeze)
        self.flow_diag={n:np.asarray(v).copy() for n,v in zip(("h","q","hl","u","prev","rain","out","inc","local"),ans)}
        self.flow_diag["hydraulic_z"]=self.g.at_node["topographic__elevation"].copy()
        return ans
def attempt(parent,mode,RBD,folder,instrument):
    ds=parent.copy(deep=True);ds.attrs["thermal_mode"]=mode;b.validate(ds,480)
    initial_sha=digest(ds);m=(Probe if instrument else f.Model)(ds,RBD)
    orig_remap=b.remap;orig_transfer=b.transfer;capt={};diag={}
    def remap(*args,**kw):
        r,a=orig_remap(*args,**kw)
        diag["remap"]=r.copy()
        capt.update({n:np.asarray(v).copy() for n,v in a.items()})
        return r,a
    def transfer(*args,**kw):
        v=orig_transfer(*args,**kw)
        if args[-1]==b.CS:diag["solid_transfer"]={"sout_m3":float(v[3]),"esout_J":float(v[2])}
        return v
    error=None;row=None
    try:
        if instrument:b.remap=remap;b.transfer=transfer
        row,_=f.Base.advance(m,481)
    except Exception as e:
        error={"type":type(e).__name__,"message":str(e)}
        traceback.print_exc()
    finally:
        b.remap=orig_remap;b.transfer=orig_transfer
    result={"error":error,"last_valid_step":int(m.ds.attrs["step"]),"input_sha":initial_sha,"output_sha":digest(m.ds)}
    req(digest(ds)==initial_sha,"input mutation")
    if row is not None:result["metrics"]=row
    if instrument:
        result["guard"]=diag
        arrays=dict(getattr(m,"flow_diag",{}));arrays.update(capt)
        if capt:
            c=capt["core"];V=capt["V_before"];W=capt["W_before"];gross=capt["gross"];incoming=capt["incoming"]
            T0,_=pore.geometry(V,b.A);F0=W/b.A-pore.THETA*T0;F1=capt["F_equiv_m"];T1=capt["thickness_after"]
            frac=np.divide(gross,V,out=np.zeros_like(V),where=V>0)
            erosion_term=(1-frac)*F0;deposit_term=pore.THETA*incoming/((1-b.PHI)*b.A)
            predicted=erosion_term-deposit_term
            err=float(np.max(np.abs(predicted[c]-F1[c])))
            result["identity_max_error_m"]=err
            result["min_F_before_m"]=float(F0[c].min())
            result["invalid_nodes"]=[{"node":int(i),"x_m":float(ds.x.values[i]),"y_m":float(ds.y.values[i]),"F_before_m":float(F0[i]),"F_after_m":float(F1[i]),"T_after_m":float(T1[i]),"gross_m3":float(gross[i]),"incoming_m3":float(incoming[i]),"V_before_m3":float(V[i]),"W_before_m3":float(W[i]),"V_after_m3":float(capt["V_after"][i]),"W_after_m3":float(capt["W_after"][i]),"erosion_margin_m":float(erosion_term[i]),"deposition_term_m":float(deposit_term[i])} for i in np.flatnonzero(c&((F1<=b.FILM)|(T1<=0)))]
            arrays.update(F_before=F0,F_predicted=predicted,erosion_margin=erosion_term,deposition_term=deposit_term)
        np.savez_compressed(folder/"diagnostic.npz",**arrays)
        (folder/"diagnostic.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result
def fixture(flow,wet):
    V=np.array([.48,.48]);W=np.array([.16,.16 if wet else .121]);H=np.array([.16,.16]);c=np.ones(2,dtype=bool)
    valid,F0=pore.domain(V,W,4.,c);req(valid,"fixture initially valid")
    rem,a=pore.remap(V,W,H,np.array([flow]),np.array([0]),np.array([1]),c,np.ones(1,dtype=bool),4.)
    expected=float(F0[1]-pore.THETA*flow/((1-b.PHI)*4.))
    return {"F_before":float(F0[1]),"F_after":float(a["F_equiv_m"][1]),"F_expected":expected,"domain":rem["GA_domain_valid"],"error":abs(float(a["F_equiv_m"][1])-expected),"solid_res":rem["solid_residual_m3"],"water_res":rem["water_residual_m3"]}
def main(dest):
    start=time.monotonic();out=pathlib.Path(dest);out.mkdir();rep={"experiment":"P7.2D","cases":{},"failed_instrument_gates":[]}
    fail=rep["failed_instrument_gates"]
    try:
        f.configure();RBD=b.load_provider(out);pp=parents(out)
        for seed,parent in pp.items():
            ph=digest(parent)
            for kind in ("live","frozen","outlet"):
                mode=seed+"_"+kind;folder=out/mode;folder.mkdir()
                try:
                    ref=attempt(parent,mode,RBD,folder,False)
                    diag=attempt(parent,mode,RBD,folder,True)
                    equal=all(ref[k]==diag[k] for k in ("error","last_valid_step","input_sha","output_sha")) and ref.get("metrics")==diag.get("metrics")
                    req(equal,"instrumentation equivalence");req(digest(parent)==ph,"parent mutation")
                    rep["cases"][mode]={"reference":ref,"diagnostic":diag,"instrumentation_exact":equal}
                except Exception as e:
                    traceback.print_exc();fail.append(mode+":"+repr(e))
        rep["fixtures"]={n:fixture(x,w) for n,x,w in (("dry_deposition",.01,False),("zero_transfer",0.,False),("wet_deposition",.01,True))}
        q=rep["fixtures"]
        rep["D2_remap_domain_counterexample"]=bool(not q["dry_deposition"]["domain"] and q["zero_transfer"]["domain"] and q["wet_deposition"]["domain"] and all(v["error"]<=1e-12 and abs(v["solid_res"])<=1e-9 and abs(v["water_res"])<=1e-10 for v in q.values()))
        gates={}
        for mode,c in rep["cases"].items():
            d=c["diagnostic"];g=d["guard"];r=g.get("remap",{});s=g.get("solid_transfer",{})
            if mode.endswith("_frozen"):
                gates[mode]=bool(d["error"]=={"type":"ValueError","message":"pore/solid boundary"} and d["last_valid_step"]==480 and r.get("GA_domain_valid") is False and r.get("solid_out_m3")==s.get("sout_m3")==s.get("esout_J")==0 and bool(d.get("invalid_nodes")) and d.get("identity_max_error_m",1.)<=1e-12)
            else:
                gates[mode]=bool(d["error"] is None and d["last_valid_step"]==481 and r.get("GA_domain_valid") is True and d.get("identity_max_error_m",1.)<=1e-12)
        rep["D1_gates"]=gates;rep["D1_confirmed_limited"]=bool(len(gates)==6 and all(gates.values()) and not fail)
    except Exception as e:
        traceback.print_exc();fail.append("setup/fixture:"+repr(e))
    rep["wall_seconds"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["outputs"]={str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file()}
    (out/"result.json").write_text(json.dumps(rep,indent=2,sort_keys=True)+"\n")
    print("WORLD_P72D_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    if fail:raise SystemExit(1)
if __name__=="__main__":main(sys.argv[1])
