"""P4RG: two boundary evaluations on frozen G geometry, not G evolution."""
import copy,hashlib,io,json,math,pathlib,resource,sys,time,traceback
import numpy as np
import xarray as xr
from p3_water import digest,req
import p4rf_graph as graph
import p72k_integration as k
P=pathlib.Path(__file__).resolve().parent
def blob(p):
    b=p.read_bytes();return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
req(blob(P/"p4rg_vendor/p4rb_interface.py")=="3c0ce103852153854ee06c389a1e968284a08c8b" and blob(P/"p4rf_graph.py")=="11b838f3f478cfbf1be11b321875de520feebeeb","pinned operators")
sys.path.insert(0,str(P/"p4rg_vendor"))
import p4rb_interface as ix
def write(p,r):ix.write(p,r)
def read(p):return json.loads(p.read_text())
def sources():
    pf=pathlib.Path("evidence/P4/P4RF")
    with ix.verified(pf,"p4rf-graph.zip","3e96ba6447fa2f4e47b7f1904a5a605ffad29c74e877282b8a4adc3bff96c941",2460025,22) as f:
        r=json.loads(f.read("p4rf-comparison.json"));req(r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(pf/"supplemental_audit.json")["status"]=="passed","F report/audit")
        for x in list(r["producer"]["cases"].values())+[r["consumer"]]:x.pop("last_state")
        req(r==read(pf/"readback.json"),"F compact readback")
    pb=pathlib.Path("p4rb-source/evidence/P4/P4RB")
    with ix.verified(pb,"p4rb-interface.zip","a7c3720d1df70b9210d5d8f7d995c727fae95752de4c5e34db5ac1b5f7512ebf",61182,10) as f:
        b=json.loads(f.read("p4rb/result.json"));req(b==read(pb/"readback.json") and b["status"]=="passed_limited" and all(b["gates"].values()) and read(pb/"supplemental_audit.json")["status"]=="passed","B report/audit")
        refs={}
        for n in ("dry","mixed","sham"):
            with np.load(io.BytesIO(f.read("p4rb/"+n+".npz")),allow_pickle=False) as x:refs[n]={z:x[z].copy() for z in x.files}
    pg=pathlib.Path("evidence/P7/P72K")
    with ix.verified(pg,"p72k-integration.zip","87176adaf4362137873a71564aeced713be02d7db6b4bfbccfa05513c4cae4fe",925119,43) as f:
        r=json.loads(f.read("reference/result.json"));req(r==read(pg/"readback.json") and not r["failed_preregistered_gates"],"G report")
        raw=f.read("reference/seed26061109_live/step0240.nc");req(ix.sha(raw)==r["cases"]["seed26061109_live"]["snapshots"]["240"]["sha256"]=="5cedfeff62605994f65e85d437e7f7b7f9c5893f5eb9cca368ffac7a229f957f","G bytes")
        with xr.open_dataset(io.BytesIO(raw),engine="scipy") as d:ds=d.load()
    req(digest(ds)=="e9eb975439cee0dc77662f13580b58db3692dc411c58b0d6ef1dc0f32ae961fa","G owner")
    k.configure();k.validate(ds,240);return ds,b,refs
def mapping(ds):
    c=ds.core.values.astype(bool);ids=np.flatnonzero(c);ix0=np.full(len(c),-1,dtype=int);ix0[ids]=np.arange(len(ids))
    t=ds["tail"].values;h=ds["head"].values;act=ds["active"].values.astype(bool)&c[t]&c[h]
    x=ds["x"].values;y=ds["y"].values;edges=[]
    for i,j in zip(t[act],h[act]):
        req(abs(x[i]-x[j])+abs(y[i]-y[j])==2.,"four-neighbor geometry");edges.append((int(ix0[i]),int(ix0[j]),.006))
    req(len(ids)==225 and len(edges)==420 and len({tuple(sorted((i,j))) for i,j,_ in edges})==420,"topology")
    return c,ids,edges
def totals(W,H,E,v,U):return math.fsum([*(1000.*(W+H)).tolist(),*v.tolist()]),math.fsum([*E.tolist(),*U.tolist()])
def stage(V,W,H,E,D,v,U,edges,ce,hs,reverse=False):
    n=len(D);indices=list(range(n))
    if reverse:indices.reverse()
    old=[a.copy() for a in (V,W,H,E,D,v,U)];Hn=H.copy();En=E.copy();vn=v.copy();Un=U.copy();tr={name:np.empty(n) for name in ("proposal","mass","sensible","mass_enthalpy","surface_T")}
    for i in indices:
        ar={"dry_kg":float(D[i]),"vapor_kg":float(v[i]),"enthalpy_J":float(U[i])}
        x,r=ix.exchange(V[i:i+1],W[i:i+1],H[i:i+1],E[i:i+1],ar,ce,hs)
        Hn[i]=x["H_new"][0];En[i]=x["E_new"][0];vn[i]=r["air_final"]["vapor_kg"];Un[i]=r["air_final"]["enthalpy_J"]
        for z in tr:tr[z][i]=x[z][0]
    vn0=vn.copy();Un0=Un.copy()
    es=[(j,i,F) for i,j,F in reversed(edges)] if reverse else edges
    vn,Un,flux,ref=graph.mix(D,vn,Un,es)
    for i in indices:ix.fields(V[i:i+1],W[i:i+1],Hn[i:i+1],En[i:i+1],{"dry_kg":float(D[i]),"vapor_kg":float(vn[i]),"enthalpy_J":float(Un[i])})
    m0,e0=totals(W,H,E,v,U);m1,e1=totals(W,Hn,En,vn,Un)
    sw=abs(math.fsum([*(1000.*(Hn-H)).tolist(),*(vn-v).tolist()]));se=abs(math.fsum([*(En-E).tolist(),*(Un-U).tolist()]))
    req(abs(m1-m0)<=1e-7 and abs(e1-e0)<=.001 and sw<=1e-7 and se<=.001,"combined budget")
    req(all(np.array_equal(a,b) for a,b in zip(old,(V,W,H,E,D,v,U))),"source mutation")
    T,q=graph.fields(D,vn,Un)
    tr.update(H_new=Hn,E_new=En,v_before_mix=vn0,U_before_mix=Un0,v_new=vn,U_new=Un,edge_flux=np.array(flux),air_T=T,air_q=q)
    r={"water_residual_kg":abs(m1-m0),"enthalpy_residual_J":abs(e1-e0),"signed_water_kg":sw,"signed_enthalpy_J":se,"evaporated_kg":math.fsum(max(0.,float(x)) for x in tr["mass"]),"condensed_kg":math.fsum(max(0.,-float(x)) for x in tr["mass"]),"q_range":float(np.ptp(q)),"max_vapor_edge_kg":float(np.max(np.abs(tr["edge_flux"][:,2]))),**ref}
    return tr,r
def reference(tr,ref,ar):
    diffs={n:float(np.max(np.abs(tr[n]-ref[n]))) for n in ("H_new","E_new","mass","mass_enthalpy","sensible")}
    diffs["air_vapor_kg"]=abs(math.fsum(tr["v_before_mix"])-ar["vapor_kg"]);diffs["air_enthalpy_J"]=abs(math.fsum(tr["U_before_mix"])-ar["enthalpy_J"])
    tol={"H_new":1e-12,"E_new":1e-6,"mass":1e-12,"mass_enthalpy":1e-9,"sensible":1e-9,"air_vapor_kg":1e-10,"air_enthalpy_J":.001}
    return {"differences":diffs,"passed":all(v<=tol[n] for n,v in diffs.items())}
def main(out):
    out.mkdir();wall=time.monotonic();cpu=time.process_time();r={"experiment":"P4RG","G_steps":0,"gates":{},"cases":{}};g=r["gates"]
    try:
        ds,b,refs=sources();owner=digest(ds);c,ids,edges=mapping(ds);g["archives_mapping"]=True
        V=ds["V_class"].values[c].sum(axis=1);W,H,E=(ds[n].values[c].copy() for n in ("W","H","E_sensible_J"))
        D=np.full(225,.6);T=ix.TR+E/(ix.CS*V+ix.CW*W+ix.a.CPW*ix.RHO*H);wet=H*ix.RHO>ix.a.FILM
        Ta=float(T.max())+1.;q=.5*(ix.a.qsat(float(T.min()))+ix.a.qsat(float(T[wet].max())))
        ar={"dry":ix.air(135.,0.,Ta),"mixed":ix.air(135.,135.*q/(1-q),Ta)}
        req(ar["dry"]==b["cases"]["dry"]["air_initial"] and ar["mixed"]==b["cases"]["mixed"]["air_initial"],"B initial air")
        np.savez_compressed(out/"parent.npz",ids=ids,edges=np.array(edges),V=V,W=W,H=H,E=E,D=D)
        data={}
        for name,kind,ce,hs,ee in (("dry","dry",ix.a.CE,10.,edges),("no_mix","dry",ix.a.CE,10.,[(i,j,0.) for i,j,_ in edges]),("mixed","mixed",ix.a.CE,10.,edges),("sham","mixed",0.,0.,edges)):
            air=ar[kind];v=D/135.*air["vapor_kg"];U=D/135.*air["enthalpy_J"]
            req(abs(math.fsum(v)-air["vapor_kg"])<=1e-10 and abs(math.fsum(U)-air["enthalpy_J"])<=.001,"initial split")
            base=totals(W,H,E,v,U);h=H.copy();e=E.copy();rows=[];traces=[]
            for step in (1,2):
                tr,rep=stage(V,W,h,e,D,v,U,ee,ce,hs);tr2,rep2=stage(V,W,h,e,D,v,U,ee,ce,hs,True)
                req(set(tr)==set(tr2) and all(np.array_equal(tr[n],tr2[n]) for n in tr) and rep==rep2,"reverse order exact")
                np.savez_compressed(out/f"{name}-{step}.npz",H_old=h,E_old=e,v_old=v,U_old=U,**tr)
                if step==1:
                    refname="sham" if name=="sham" else kind
                    rep["B_reference"]=reference(tr,refs[refname],b["cases"][refname]["air_final"])
                h,e,v,U=(tr[n] for n in ("H_new","E_new","v_new","U_new"));now=totals(W,h,e,v,U)
                req(abs(now[0]-base[0])<=1e-7 and abs(now[1]-base[1])<=.001,"cumulative budget")
                rep.update(step=step,cumulative_water_kg=abs(now[0]-base[0]),cumulative_enthalpy_J=abs(now[1]-base[1]),reverse_exact=True)
                rows.append(rep);traces.append(tr);r["cases"][name]=rows;write(out/"result.json",r)
            copyds=ds.copy(deep=True);copyds["H"].values[c]=h;copyds["E_sensible_J"].values[c]=e
            req(copyds.attrs==ds.attrs and all(copyds[n].identical(ds[n]) for n in ds.variables if n not in ("H","E_sensible_J")) and np.array_equal(copyds.H.values[~c],ds.H.values[~c]) and np.array_equal(copyds.E_sensible_J.values[~c],ds.E_sensible_J.values[~c]),"frozen geometry/cache/history")
            data[name]=traces
        g["B_reduction"]=all(rows[0]["B_reference"]["passed"] for rows in r["cases"].values())
        a,z=data["dry"],data["no_mix"]
        g["same_first_surface"]=all(np.array_equal(a[0][n],z[0][n]) for n in ("H_new","E_new","mass","sensible","mass_enthalpy","v_before_mix","U_before_mix"))
        dif=float(np.max(np.abs(a[1]["mass"]-z[1]["mass"])));r["feedback_max_mass_kg"]=dif
        g["local_feedback"]=dif>1e-12 and np.any((a[1]["mass"]>0)&(z[1]["mass"]>0)) and r["cases"]["dry"][0]["q_range"]>1e-8 and r["cases"]["dry"][0]["max_vapor_edge_kg"]>1e-12
        g["mixed"]=r["cases"]["mixed"][0]["evaporated_kg"]>1e-12 and r["cases"]["mixed"][0]["condensed_kg"]>1e-12
        sh=data["sham"][-1];v0=D/135.*ar["mixed"]["vapor_kg"];U0=D/135.*ar["mixed"]["enthalpy_J"]
        g["sham"]=all(x["evaporated_kg"]==x["condensed_kg"]==0 for x in r["cases"]["sham"]) and np.array_equal(sh["H_new"],H) and np.array_equal(sh["E_new"],E) and np.max(np.abs(sh["v_new"]-v0))<=1e-12 and np.max(np.abs(sh["U_new"]-U0))<=1e-8
        g["complete_and_immutable"]=len(data)==4 and all(len(x)==2 for x in data.values()) and digest(ds)==owner
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except ValueError as ex:traceback.print_exc();r.update(status="guard_failure",error=str(ex))
    except Exception as ex:traceback.print_exc();r.update(status="instrument_failure",error=repr(ex))
    r["gates"]={n:bool(v) for n,v in g.items()};r["wall_s"]=time.monotonic()-wall;r["cpu_s"]=time.process_time()-cpu;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_P4RG_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
