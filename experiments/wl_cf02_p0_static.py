"""SR09C P0 static initial/constructor/geometry/checkpoint checks; no physics."""
import copy,hashlib,json,math,pathlib,resource,subprocess,sys,time,traceback
import numpy as np
from scipy.ndimage import gaussian_filter
import wl_cf02_stratified as m
import wl_cf02_driver as driver
import wl_sr09c_geometry as gcheck
import p3rq_geometry as q
import wl_cf02_archive as arc

def req(v,msg):
    if not bool(v):raise ValueError(msg)
def deny(*a,**k):raise AssertionError("physical advance forbidden in P0")
def blob(p):return subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
def main(seed,out):
    out.mkdir(parents=True,exist_ok=False);t=time.monotonic()
    r={"seed":seed,"physical_advances":0,"status":"failed","checks":{}}
    checks=r["checks"]
    try:
        req(blob(driver.MODEL)=="5af6bd241a1c2ef328889cd28159f88827c4cbed" and blob(driver.PROTOCOL)=="8fbdd0352465bb9aca6e7651d03b98c17b8c7068","model/protocol")
        m.advance=deny;m.old.Model.flow=deny;m.old.proposal=deny
        m.configure_s(seed)
        provider=out/"provider";provider.mkdir();RBD=m.load_provider(provider)
        checks["source"]=True
        st=m.initial();ref={"state":st,"owner":m.digest(st),"params":copy.deepcopy(m.PARAMS),"params_sha256":m.digest(m.PARAMS),"epoch":0}
        req(st==m.initial(),"initial repeat")
        ctl=m.initial("no_external");req(ctl=={**st,"mode":"no_external"},"control initial")
        Mu,Ms,U,S,H,E,q0,hl,T,bal=m.validate(st,0);m.validate(ctl,0);c=m.C
        checks["owners"]=True
        # Recreate P6.2B generation from the frozen formula, not model noise arrays.
        noise=gaussian_filter(np.random.Generator(np.random.PCG64(seed)).standard_normal((15,15)),2.,mode="reflect").ravel()
        noise-=noise.mean();noise*=.04/np.max(np.abs(noise))
        x=np.tile(np.arange(17)*2.,17);y=np.repeat(np.arange(17)*2.,17)
        core=(x>0)&(x<32)&(y>0)&(y<32)
        z=1.+.025*y+.003*x;z[core]+=noise
        req(np.array_equal(core,c) and np.array_equal(noise,np.array(m.PARAMS["noise_m"])) and np.array_equal(z,m.Z0),"P6.2B generator")
        req(m.N==289 and m.NL==544 and c.sum()==225 and m.ACT.sum()==421 and m.GA.sum()==420 and np.count_nonzero(m.BSIGN)==1 and m.G.status_at_node[8]==1,"topology")
        req(np.array_equal(m.G.node_x,x) and np.array_equal(m.G.node_y,y),"coordinates")
        req(np.max(np.abs(m.z(Mu,Ms)-z))<=1e-12 and np.all(m.B>0) and np.max(np.abs(Mu.sum(axis=1)[c]/2.4-.2))<=1e-12,"solid geometry")
        req(abs(float(Mu.sum())-108)<=1e-9 and abs(float(U.sum())-36)<=1e-9 and abs(float(H.sum())-36)<=1e-9,"initial totals")
        req(np.array_equal(U,np.where(c,.16,0.)) and np.array_equal(H,np.where(c,.16,0.)) and np.array_equal(S,.999*m.SC) and np.all(m.SC/(m.PHI*m.A)<=m.B),"water capacity")
        req(np.max(np.abs(T[c]-300))<=1e-10 and np.all(q0==0) and np.all(hl==m.FILM) and all(np.all(v[~c]==0) for v in (Mu,Ms,U,S,H,E)),"temperature/cache/halo")
        checks["generator_topology_stocks"]=True
        v=m.projection(st)
        req(np.array_equal(v["V_class"].values,Mu+Ms) and np.array_equal(v["W"].values,U+S) and np.array_equal(v["H"].values,H) and np.array_equal(v["E_sensible_J"].values,E),"projection")
        req(np.max(np.abs(m.old.zphys(v)-m.z(Mu,Ms)))<=1e-12,"projection geometry")
        m.observe(st);req(m.digest(st)==ref["owner"],"nonmutation")
        model=m.old.Model(v,RBD)
        req(model.of._theta==.8 and model.of._alpha==.7 and np.all(np.asarray(model.of._mannings_n)==.03) and model.of._h_init==m.FILM,"native parameters")
        req(np.array_equal(model.q,q0) and np.array_equal(model.of._h_links,hl) and np.array_equal(model.h,np.where(c,H/m.A,m.FILM)) and np.array_equal(model.t,m.TAIL) and np.array_equal(model.hd,m.HEAD),"constructor cache/topology")
        req(np.max(np.abs(model.g.at_node["topographic__elevation"]-m.z(Mu,Ms)))<=1e-12,"constructor geometry")
        req(m.digest(st)==ref["owner"],"constructor owner mutation")
        checks["projection_constructor"]=True
        for mode in ("active","no_external"):
            values=[(72. if k<=60 else 36. if 121<=k<=180 else 0.)/3.6e6 for k in range(1,241)]
            req(all(m.old.rate(mode,k)==v for k,v in enumerate(values,1)),"forcing rate")
            for k in range(241):
                rain=math.fsum(values[:k])*m.DT*m.A*225
                req(abs(m.rain_total(mode,k)-rain)<=1e-10,"forcing total")
            req(abs(m.rain_total(mode,240)-.162)<=1e-10,"forcing cycle")
        req(st["ledger"]=={"rain":0.,"out":0.,"rain_J":0.,"out_J":0.,**{k:0. for k in m.EXT}},"initial ledger")
        checks["forcing"]=True
        law=driver.law(ref,"active",False,st);cp=out/"checkpoint0.json"
        driver.checkpoint(cp,st,law);req(driver.load(cp,law,0)==st,"checkpoint roundtrip")
        reject=[];badroot=out/"corruptions";badroot.mkdir()
        for kind in ("hash","epoch","schema","seed","duplicate","stock"):
            b=driver.read(cp)
            if kind=="hash":b["owner"]="0"*64
            elif kind=="epoch":b["state"]["epoch"]=1
            elif kind=="schema":b["state"]["schema"]="wrong"
            elif kind=="seed":b["law"]["seed"]=0;b["law_sha256"]=m.digest(b["law"])
            elif kind=="duplicate":b["state"]["W"]=b["state"]["U"]
            else:b["state"]["S"][int(np.flatnonzero(c)[0])]=-1.
            if kind!="hash":b["owner"]=m.digest(b["state"])
            p=badroot/(kind+".json");driver.write(p,b)
            try:driver.load(p,law,0)
            except ValueError:reject.append(kind)
            else:raise ValueError("accepted "+kind)
        r["rejected"]=reject;checks["checkpoint_corruptions"]=len(reject)==6
        gcheck.verify_source()
        expected={"slope":[],"single":[([20],19,.03125)],"raised":[([20],19,.046875)],"separate":[([20,21],19,.046875),([23,24],25,.109375)],"connected":[([20,21,22,23,24],19,.140625)]}
        fixtures={}
        for name in q.FIX:
            o=q.owner(name)
            if name=="closed":
                grid,df=q.make(o);result=q.snapshot(grid,df,o)
                req("requires that there is at least one open boundary node" in result.get("error",""),"closed native rejection")
                try:gcheck.bfs(o)
                except ValueError:pass
                else:raise ValueError("closed BFS accepted")
                req(result["owner_before"]==result["owner_after"]==q.digest(o) and result["grid_z"]==o["z"] and result["grid_H_m3"]==o["H_m3"] and result["grid_status"]==o["status"] and not result["flow_fields"],"closed mutation")
                fixtures[name]={"input":o,"query":result}
            else:
                result=gcheck.geom.query(o);g=gcheck.check(o,result)
                req([(v["nodes"],v["sill"],v["capacity_m3"]) for v in g["groups"]]==expected[name],"analytic geometry "+name)
                fixtures[name]={"input":o,"query":result,"geometry":g}
        arc.save(out/"geometry_fixtures.json",fixtures);checks["geometry_fixtures"]=True
        arc.save(out/"initial.json",ref)
        r["initial_totals"]={"upper_m3":float(Mu.sum()),"U_m3":float(U.sum()),"S_m3":float(S.sum()),"H_m3":float(H.sum()),"rain240_m3":m.rain_total("active",240)}
        r["status"]="passed"
    except Exception as e:
        r["error"]=repr(e);(out/"error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    arc.save(out/"result.json",r);print(json.dumps(r),flush=True)
    return int(r["status"]!="passed")
if __name__=="__main__":raise SystemExit(main(int(sys.argv[1]),pathlib.Path(sys.argv[2])))
