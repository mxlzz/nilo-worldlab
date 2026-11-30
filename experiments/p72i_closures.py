"""P7.2I isolated finite-stock infiltration candidates, no production changes."""
import io,json,pathlib,hashlib,zipfile,resource,time,sys,traceback
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from landlab.components import SoilInfiltrationGreenAmpt as Native
import p72f_retention as f
import p6_horizon_r as b
import p3_pore as p
from p3_exner import req
from p3_water import sha
ARCH=pathlib.Path("evidence/P7/P72D/p72d-diagnosis.zip")
ASHA="83015cf7451ac746771616c3f1e8db6150f72bf6e375286ae2fac0c9621fda20"
A=4.;K=1e-6;DT=.1
def integral(d,F,a):
    # d - a*log1p(d/(F+a)), evaluated without cancellation at F=0.
    if a==0:return d
    x=d/(F+a)
    if x<1e-3:
        y=x*x*(.5+x*(-1/3+x*(.25+x*(-.2+x*(1/6+x*(-1/7+x*.125))))))
    else:y=x-np.log1p(x)
    return d*F/(F+a)+a*y
def increment(F,a,maximum,target):
    if maximum==0 or target==0:return 0.
    if integral(maximum,F,a)<=target:return maximum
    lo=0.;hi=maximum
    for _ in range(64):
        mid=(lo+hi)*.5
        if integral(mid,F,a)<=target:lo=mid
        else:hi=mid
    return lo
def independent(F,a,maximum,target):
    if maximum==0 or target==0:return 0.
    if a==0:return min(maximum,target)
    def fn(x):
        val,_=quad(lambda u:(F+u)/(F+u+a),0.,x,epsabs=1e-15,epsrel=1e-10)
        return val-target
    return maximum if fn(maximum)<=0 else brentq(fn,0.,maximum,xtol=1e-15,rtol=1e-14)
def solve(V,W,H,c,K,dt,psi,kind):
    req(all(np.isfinite(v).all() for v in (V,W,H)) and all(np.all(v>=0) and np.all(v[~c]==0) for v in (V,W,H)),"stock")
    req(np.isfinite(K) and np.isfinite(dt) and np.isfinite(psi) and K>=0 and dt>=0 and psi>=0,"parameters")
    C=p.geometry(V,A)[1];req(np.all(W<=C),"capacity")
    before=p.input_hash(V,W,H,c);D=np.minimum(np.maximum(H-A*b.FILM,0.),C-W);d=np.zeros_like(H)
    if kind=="B":d=np.minimum(D,A*K*dt)
    else:
        for i in np.flatnonzero(c&(D>0)):
            d[i]=A*increment(float(W[i]/A),float(b.PHI*(psi+H[i]/A)),float(D[i]/A),K*dt)
    wp=np.minimum(W+d,C);delta=wp-W;hp=H-delta
    req(np.all(delta>=0) and np.all(delta<=D+1e-12) and np.all(hp>=0) and np.all(wp<=C),"candidate")
    local=float(np.max(np.abs((wp+hp)-(W+H))));glob=abs(float((wp+hp).sum()-(W+H).sum()))
    req(local<=1e-12 and glob<=1e-10 and np.all(wp[~c]==0) and np.all(hp[~c]==0) and before==p.input_hash(V,W,H,c),"balance/identity")
    if K==0 or dt==0:req(np.array_equal(wp,W) and np.array_equal(hp,H),"zero")
    return {"delta":delta,"W_after":wp,"H_after":hp,"local_res":local,"global_res":glob,"D":D}
def check(V,W,H,c,K,dt,psi,kind):
    t=time.perf_counter();res=solve(V,W,H,c,K,dt,psi,kind);elapsed=time.perf_counter()-t
    again=solve(V,W,H,c,K,dt,psi,kind)
    req(all(np.array_equal(res[k],again[k]) for k in res),"deterministic")
    if kind=="B":ref=np.minimum(res["D"],A*K*dt)
    else:ref=np.array([A*independent(float(w/A),float(b.PHI*(psi+h/A)),float(d/A),K*dt) for w,h,d in zip(W,H,res["D"])])
    err=float(np.max(np.abs(ref-res["delta"])))/A
    req(err<=1e-11,"independent reference")
    return res,{"infiltration_m3":float(res["delta"].sum()),"local_res":res["local_res"],"global_res":res["global_res"],"reference_error_m":err,"solve_seconds":elapsed}
def sources():
    req(ARCH.stat().st_size==364965 and sha(ARCH)==ASHA,"archive identity")
    man=json.loads((ARCH.parent/"archive_manifest.json").read_text());req(man["zip_sha256"]==ASHA and man["D1_confirmed_limited"] and man["D2_remap_domain_counterexample"],"manifest")
    with zipfile.ZipFile(ARCH) as z:
        req(z.testzip() is None,"CRC");names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(len(names)==len(set(names)) and set(names)==set(man["members"]),"members")
        for n in names:
            raw=z.read(n);m=man["members"][n];req(len(raw)==m["bytes"] and hashlib.sha256(raw).hexdigest()==m["sha256"],"hash "+n)
        old=json.loads(z.read("result.json"));req(old==json.loads((ARCH.parent/"readback.json").read_text()),"diagnosis report")
        for mode in sorted(old["cases"]):
            with np.load(io.BytesIO(z.read(mode+"/diagnostic.npz")),allow_pickle=False) as a:
                yield mode,{k:a[k].copy() for k in a.files},old["cases"][mode]["diagnostic"]
def main(dest):
    start=time.monotonic();out=pathlib.Path(dest);out.mkdir()
    f.configure();psi=float(Native.calc_soil_pressure(soil_type="sandy loam"))
    req(np.isfinite(psi) and psi>0,"native psi")
    rep={"experiment":"P7.2I","psi_m":psi,"K_m_s":K,"dt_s":DT,"cases":{},"fixtures":{},"candidate_failures":{"B":[],"G":[]},"instrument_errors":[]}
    fixtures=[("dry_pore",.48,0.,.16,K,DT),("partial",.48,.121,.16,K,DT),("saturated",.48,float(p.geometry(np.array([.48]),A)[1][0]),.16,K,DT),("no_surface",.48,.12,0.,K,DT),("film",.48,.12,A*b.FILM,K,DT),("no_soil",0.,0.,.16,K,DT),("K0",.48,.12,.16,0.,DT),("dt0",.48,.12,.16,K,0.)]
    try:
        for kind in ("B","G"):
            fail=rep["candidate_failures"][kind];fx={};rep["fixtures"][kind]=fx
            for name,v,w,h,k,dt in fixtures:
                try:
                    V=np.array([v,0.]);W=np.array([w,0.]);H=np.array([h,0.]);c=np.array([True,False])
                    a,m=check(V,W,H,c,k,dt,psi,kind)
                    req(m["infiltration_m3"]>0 if name in ("dry_pore","partial") else m["infiltration_m3"]==0,"expected direction")
                    fx[name]=m
                except Exception as e:traceback.print_exc();fail.append(name+":"+repr(e))
            c=np.array([True,False]);v=np.array([.48,0.]);w=np.array([.12,0.]);h=np.array([.16,0.])
            for name,vv,ww,hh,kk,tt in [("nan",v,np.array([np.nan,0.]),h,K,DT),("negative",v,np.array([-.1,0.]),h,K,DT),("capacity",v,np.array([1.,0.]),h,K,DT),("halo",v,w,np.array([.16,.01]),K,DT),("negative_K",v,w,h,-K,DT),("negative_dt",v,w,h,K,-DT)]:
                try:solve(vv,ww,hh,c,kk,tt,psi,kind)
                except ValueError:fx["reject_"+name]=True
                else:fail.append("accepted corruption "+name)
            if kind=="G":
                for name,w0,w1 in (("dry_continuity",0.,1e-10),("old_threshold",.12-1e-10,.12+1e-10)):
                    try:
                        aa=solve(v,np.array([w0,0.]),h,c,K,DT,psi,kind)["delta"]
                        bb=solve(v,np.array([w1,0.]),h,c,K,DT,psi,kind)["delta"]
                        err=float(np.max(np.abs(aa-bb)));req(err<=1e-7,"continuity")
                        fx[name]=err
                    except Exception as e:fail.append(name+":"+repr(e))
                try:req(abs(increment(0.,0.,.01,K*DT)-K*DT)<=1e-15,"zero head limit");fx["zero_head_limit"]=True
                except Exception as e:fail.append(repr(e))
        for mode,a,d in sources():
            c=a["core"];V=a["V_after"];W=a["W_after"];H=a["H_after"];case={};rep["cases"][mode]=case
            valid,F=p.domain(V,W,A,c);req(valid==d["guard"]["remap"]["GA_domain_valid"],"historical domain")
            invalid=c&((F<=b.FILM)|(a["thickness_after"]<=0))
            case["legacy_domain_valid"]=valid
            if valid:
                g,_=p.ga(a,a["h"],K);case["legacy_infiltration_m3"]=g["infiltration_m3"]
            for kind in ("B","G"):
                try:
                    result,m=check(V,W,H,c,K,DT,psi,kind)
                    eligible=invalid&(result["D"]>1e-12)
                    req(not np.any(eligible) or np.any(result["delta"][eligible]>0),"previously excluded wet node")
                    m["previously_invalid_eligible_nodes"]=int(eligible.sum());m["infiltration_invalid_nodes_m3"]=float(result["delta"][invalid].sum())
                    case[kind]=m
                    np.savez_compressed(out/(mode+"-"+kind+".npz"),V=V,W=W,H=H,core=c,F_old=F,**result)
                except Exception as e:traceback.print_exc();rep["candidate_failures"][kind].append(mode+":"+repr(e))
        req(len(rep["cases"])==6,"samples")
    except Exception as e:traceback.print_exc();rep["instrument_errors"].append(repr(e))
    rep["candidate_pass"]={k:not v and not rep["instrument_errors"] for k,v in rep["candidate_failures"].items()}
    rep["wall_seconds"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["outputs"]={str(q.relative_to(out)):sha(q) for q in out.rglob("*") if q.is_file()}
    (out/"result.json").write_text(json.dumps(rep,indent=2,sort_keys=True)+"\n")
    print("WORLD_P72I_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    if rep["instrument_errors"]:raise SystemExit(1)
if __name__=="__main__":main(sys.argv[1])
