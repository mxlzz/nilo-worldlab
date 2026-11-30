"""P7.2J: finite-column transient comparison, no production change."""
import json,pathlib,sys,time,resource,traceback,zipfile,hashlib
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq
from landlab import RasterModelGrid
from landlab.components import SoilInfiltrationGreenAmpt as Native
import p72i_closures as op
from p3_exner import req
from p3_water import sha
from p3_pore import geometry
A=4.;V=.48;K=1e-6;TEND=12.;PHI=.4;FILM=op.b.FILM
C=float(geometry(np.array([V]),A)[1][0])
def verify():
    z=pathlib.Path("evidence/P7/P72I/p72i-closures.zip")
    m=json.loads((z.parent/"archive_manifest.json").read_text())
    req(z.stat().st_size==170925 and sha(z)=="ad3fb372318026fe48402aa0b5087f5ad9fc69cb116136c9ba00d4b25a50ff8a" and m["zip_sha256"]==sha(z),"archive")
    with zipfile.ZipFile(z) as f:
        req(f.testzip() is None and set(f.namelist())==set(m["members"]),"members/CRC")
        for n,v in m["members"].items():
            q=f.read(n);req(len(q)==v["bytes"] and hashlib.sha256(q).hexdigest()==v["sha256"],"member")
        req(json.loads(f.read("result.json"))==json.loads((z.parent/"readback.json").read_text()) and m["candidate_pass"]=={"B":True,"G":True},"report")
def reference(F0,h0,psi,t,limit,constant):
    if limit<=0 or t==0:return 0.
    def duration(x):
        return quad(lambda u:(F0+u)/(K*(F0+u+PHI*(psi+h0-(0. if constant else u)))),0.,x,epsabs=1e-10,epsrel=1e-10)[0]
    if duration(limit)<=t:return limit
    return brentq(lambda x:duration(x)-t,0.,limit,xtol=1e-15,rtol=1e-14)
def series(kind,W0,H0,dt,psi,constant):
    w=np.array([W0]);h=np.array([H0]);v=np.array([V]);c=np.array([True])
    add=0.;rows=[[0.,W0,H0,0.,0.]]
    for i in range(1,round(TEND/dt)+1):
        q=op.solve(v,w,h,c,K,dt,psi,kind);w=q["W_after"];h=q["H_after"]
        if constant:
            add+=float(H0-h[0]);h=np.array([H0])
        bal=float(w[0]+h[0]-W0-H0-add)
        req(abs(bal)<=1e-10 and 0<=w[0]<=C and h[0]>=0,"series balance")
        rows.append([i*dt,float(w[0]),float(h[0]),add,bal])
    return np.asarray(rows)
def native(dt,psi):
    g=RasterModelGrid((3,3),xy_spacing=2.)
    c=np.zeros(9,dtype=bool);c[4]=True
    g.at_node["surface_water__depth"]=np.where(c,.04,FILM)
    g.at_node["soil_water_infiltration__depth"]=np.where(c,.0001,.01)
    n=Native(g,hydraulic_conductivity=np.where(c,K,0.),soil_bulk_density=1590.,rock_density=2650.,initial_soil_moisture_content=0.,soil_type="sandy loam",surface_water_minimum_depth=FILM)
    h=g.at_node["surface_water__depth"];f=g.at_node["soil_water_infiltration__depth"]
    rows=[[0.,f[4],0.]];supply=0.
    for i in range(1,round(TEND/dt)+1):
        old=f.copy();n.run_one_step(dt);d=.04-h[4];supply+=d
        req(abs(d-(f[4]-old[4]))<=1e-12 and np.array_equal(f[~c],old[~c]) and f[4]*A<=C,"native balance/cap")
        h[4]=.04;rows.append([i*dt,f[4],supply])
    return np.asarray(rows)
def main(dest):
    out=pathlib.Path(dest);out.mkdir();start=time.monotonic()
    rep={"experiment":"P7.2J","cases":{},"failed_gates":[],"instrument_errors":[]}
    fail=rep["failed_gates"]
    try:
        verify();psi=float(Native.calc_soil_pressure(soil_type="sandy loam"));rep["psi_m"]=psi
        for name,W0,H0,constant in [("ponded",A*.0001,A*.04,True),("finite_dry",0.,.16,False),("finite_water",0.,.0008,False),("finite_capacity",C-.00001,.16,False),("no_surface",.12,0.,False)]:
            lim=(C-W0)/A if constant else max(0.,min((C-W0)/A,H0/A-FILM))
            ref=reference(W0/A,H0/A,psi,TEND,lim,constant)
            rec={};rep["cases"][name]=rec
            for dt in (.1,.025):
                rr={};rec[str(dt)]=rr
                for kind in ("B","G"):
                    arr=series(kind,W0,H0,dt,psi,constant)
                    actual=(arr[-1,1]-W0)/A;target=min(lim,K*TEND) if kind=="B" else ref
                    err=abs(actual-target)
                    rr[kind]={"final_increment_m":actual,"reference_m":target,"error_m":err,"max_balance_m3":float(np.max(np.abs(arr[:,4])))}
                    if err>(1e-10 if kind=="B" or constant else 1e-6):fail.append(name+":"+kind+":"+str(dt)+":error")
                    if not constant and abs(target-lim)<=1e-12 and abs(actual-lim)*A>1e-10:fail.append(name+":"+kind+":limit")
                    if constant:
                        errors=[]
                        for t in (1.,3.,6.,12.):
                            target=min(lim,K*t) if kind=="B" else reference(W0/A,H0/A,psi,t,lim,True)
                            errors.append(abs((arr[round(t/dt),1]-W0)/A-target))
                        rr[kind]["cut_max_error_m"]=max(errors)
                        if max(errors)>1e-10:fail.append(name+":"+kind+":cuts")
                    np.savez_compressed(out/f"{name}-{kind}-{dt}.npz",series=arr,columns=np.array(["t_s","W_m3","H_m3","external_supply_m3","balance_m3"]))
                if constant:
                    arr=native(dt,psi);err=abs((arr[-1,1]-.0001)-ref)
                    rr["native"]={"final_increment_m":float(arr[-1,1]-.0001),"reference_m":ref,"relative_error":float(err/ref),"error_m":float(err)}
                    np.savez_compressed(out/f"native-{dt}.npz",series=arr)
            if not constant and rec["0.025"]["G"]["error_m"]>rec["0.1"]["G"]["error_m"]+1e-10:fail.append(name+":convergence")
        n=rep["cases"]["ponded"]
        if n["0.025"]["native"]["relative_error"]>.05 or n["0.025"]["native"]["error_m"]>=n["0.1"]["native"]["error_m"]:fail.append("native convergence")
        W=.12+.0004;H=.16;F0=W/A;Fw=.0001
        dry=K*(1+(psi+H/A)*PHI/F0);wet=K*(1+(psi+H/A)*.25/Fw)
        v=np.array([V]);w=np.array([W]);h=np.array([H]);c=np.ones(1,bool)
        history={"same_W_m3":W,"dry_reference_rate_m_s":dry,"wet_reference_rate_m_s":wet,"ratio":wet/dry}
        for kind in ("B","G"):
            q=op.solve(v,w,h,c,K,.1,psi,kind);q2=op.solve(v.copy(),w.copy(),h.copy(),c.copy(),K,.1,psi,kind)
            history[kind+"_same_stock_exact"]=bool(np.array_equal(q["delta"],q2["delta"]))
        rep["history"]=history
        if wet/dry<=2 or not all(history[k+"_same_stock_exact"] for k in ("B","G")):fail.append("history")
        v=np.full(225,V);w=np.full(225,.121);h=np.full(225,.16);c=np.ones(225,bool)
        rep["cost_median_s"]={}
        for kind in ("B","G"):
            times=[]
            for _ in range(5):
                t=time.perf_counter()
                for j in range(20):op.solve(v,w,h,c,K,.1,psi,kind)
                times.append((time.perf_counter()-t)/20)
            rep["cost_median_s"][kind]=float(np.median(times))
    except Exception as e:
        traceback.print_exc();rep["instrument_errors"].append(repr(e))
    rep["passed"]=not fail and not rep["instrument_errors"]
    rep["wall_seconds"]=time.monotonic()-start;rep["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rep["outputs"]={str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file()}
    (out/"result.json").write_text(json.dumps(rep,indent=2,sort_keys=True)+"\n")
    print("WORLD_P72J_JSON "+json.dumps(rep,sort_keys=True),flush=True)
    if rep["instrument_errors"]:raise SystemExit(1)
if __name__=="__main__":main(sys.argv[1])
