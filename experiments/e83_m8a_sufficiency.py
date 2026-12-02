"""M8A: diagnose state sufficiency; no physical integration or conversion."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
import xarray as xr
from p3_water import digest
from p3_exner import PHI,DX,req
from p4_energy import CS,CW,TR
P=pathlib.Path("evidence/E8")
def sha(raw):return hashlib.sha256(raw).hexdigest()
def verify(folder,name,expected,n,report):
    p=P/folder;z=p/name;m=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==m["zip_bytes"] and sha(z.read_bytes())==expected==m["zip_sha256"],"archive digest")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==n and set(names)==set(m["members"]),"archive members")
        for k,v in m["members"].items():
            b=f.read(k);req(len(b)==v["bytes"] and sha(b)==v["sha256"],"member "+k)
        r=json.loads(f.read(report));req(r==json.loads((p/"readback.json").read_text()),"report")
    return z,r
def hcase(v,w,h,e,bed,top):
    v=np.asarray(v);V=float(v.sum());cap=PHI/(1-PHI)*V;theta=e/(CS*V+CW*(w+h))
    m=np.stack([v/2,v/2]);a=np.array([top,w-top]);E=(CS*m.sum(axis=1)+CW*a)*theta
    surf=CW*h*theta
    return {"classes":m.tolist(),"pore_water":a.tolist(),"surface_water":h,"sensible_energy":E.tolist(),"surface_energy":surf,"surface_z":bed+V/((1-PHI)*DX**2),"T_K":TR+theta,"upper_free_capacity":cap/2-top}
def balanced(q,v,w,h,e,cap):
    m=np.array(q["classes"]);a=np.array(q["pore_water"]);return bool(np.max(np.abs(m.sum(axis=0)-v))<=1e-12 and abs(a.sum()-w)<=1e-12 and np.all(a>=-1e-12) and np.all(a<=cap/2+1e-12) and q["surface_water"]==h and abs(sum(q["sensible_energy"])+q["surface_energy"]-e)<=.001)
def potential(x,edge):
    i,j=edge;return .5*10.*(abs(x[j]-x[i])-1.)**2
def force0(x,edge):
    i,j=edge
    if i==0:return 10.*(abs(x[j]-x[i])-1.)*np.sign(x[j]-x[i])
    if j==0:return 10.*(abs(x[j]-x[i])-1.)*np.sign(x[i]-x[j])
    return 0.
def coarse(x,edge):
    return {"mass":3.,"positions":x.tolist(),"COM":float(x.mean()),"momentum":0.,"kinetic":0.,"elastic":potential(x,edge),"bond_count":1}
def preflight(fields,unit,vertical=False):
    # Only structural presence; not a validator of constitutive or dimensional truth.
    needed={"vertical_water_profile"} if vertical else {"particle_id","position","solid_velocity","constitutive_state","bonds","reference_lengths"}
    return needed<=set(fields) and unit in ({"SI"} if vertical else {"LJ"})
def main(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M8A","gates":{},"new_physics_steps":0};g=r["gates"]
    try:
        z,er=verify("E82","e82-contract.zip","73a3310cb9d3f1d369d02738580aad42f64963d8abd4da6897496d2e6af78370",48,"e82-comparison.json")
        g["E82_archive"]=er["status"]=="passed_limited" or (er["status"]=="passed" and er["suffix_exact"])
        m,mr=verify("E83M7V","e83m7v-checkpoints.zip","c0368ddf24d01ea851bb16f49532aa482b97be76c582cc806d4ff2c7d4b9bb3f",60,"e83m7v/result.json")
        g["M7V_archive"]=mr["status"]=="passed_limited" and len(mr["gates"])==16 and all(mr["gates"].values())
        with zipfile.ZipFile(m) as f:
            for s in (200,350):
                req(sha(f.read(f"e83m7v/weak/step{s}.restart"))==mr["cases"][str(s)]["checkpoint_sha256"],"checkpoint hash")
        g["phase_coverage"]=mr["cases"]["200"]["initial_bonds"]==323 and 251<mr["cases"]["350"]["initial_bonds"]<323
        with zipfile.ZipFile(z) as f:
            raw=f.read("e82-input/owner.nc");meta=json.loads(f.read("e82-input/manifest.json"))
            req(sha(raw)==meta["sha256"] and meta==er["producer"]["checkpoint"],"owner file")
            req(sha(f.read("e82-input/events.json"))==meta["events_sha256"],"events digest")
        p=out/"source_owner.nc";p.write_bytes(raw)
        with xr.open_dataset(p,engine="scipy") as f:d=f.load()
        before=digest(d);g["owner_digest"]=before==meta["owner_sha"]=="868f22927220a8a0ec39485645f9e5f1d7825a7fe3cb1b491a15a3575a7e9861" and d.attrs["step"]==124
        r["schema"]={n:{"dims":list(d[n].dims),"units":d[n].attrs.get("units"),"dtype":str(d[n].dtype)} for n in d.variables}
        fields=set(d.variables);required={"V_class","W","H","E_sensible_J","q","hl","bedrock","z0","core"};latent={"bonds","reference_lengths","stress","solid_velocity","vertical_water_profile"}
        g["schema"]=required<=fields and not (latent&fields)
        M=d.V_class.values;V=M.sum(axis=1);W=d.W.values;cap=PHI/(1-PHI)*V
        ids=np.flatnonzero(d.core.values.astype(bool)&(V>0)&(np.minimum(W,cap-W)>1e-6));req(len(ids)>0,"no valid partially saturated cell");i=int(ids[0])
        v=M[i].copy();w=float(W[i]);h=float(d.H.values[i]);e=float(d.E_sensible_J.values[i]);bed=float(d.bedrock.values[i]);c=float(cap[i])
        g["selection"]=0<w<c and min(w,c-w)>1e-6
        top=[min(w,c/2),max(0.,w-c/2),w/2]
        a,b,u=[hcase(v,w,h,e,bed,x) for x in top]
        r["hydraulic"]={"node":i,"source":{"V_class":v.tolist(),"W":w,"H":h,"E":e,"cap":c},"upper":a,"lower":b,"uniform":u}
        g["hydraulic_balance"]=all(balanced(q,v,w,h,e,c) for q in (a,b,u)) and a["surface_z"]==b["surface_z"]==u["surface_z"] and a["T_K"]==b["T_K"]==u["T_K"]
        g["hydraulic_contrast"]=abs(a["upper_free_capacity"]-b["upper_free_capacity"])>1e-6
        g["hydraulic_sham"]=u==hcase(v,w,h,e,bed,w/2)
        x=np.arange(3,dtype=float);ea=(0,1);eb=(1,2);y=x.copy();y[0]=-.001
        ca,cb=coarse(x,ea),coarse(x,eb);fa,fb=force0(y,ea),force0(y,eb);pa,pb=potential(y,ea),potential(y,eb)
        eps=1e-7;yp=y.copy();ym=y.copy();yp[0]+=eps;ym[0]-=eps
        fd=[-(potential(yp,ed)-potential(ym,ed))/(2*eps) for ed in (ea,eb)]
        r["mechanical"]={"coarse_A":ca,"coarse_B":cb,"edges":[list(ea),list(eb)],"perturbed_positions":y.tolist(),"forces":[fa,fb],"energies":[pa,pb],"finite_difference":fd}
        g["mechanical_projection"]=ca==cb and ea!=eb and ca["elastic"]==0
        g["mechanical_contrast"]=abs(fa-fb)>.005 and abs(fa-.01)<=1e-12 and abs(pa-5e-6)<=1e-12 and fb==pb==0
        g["mechanical_reference"]=max(abs(fa-fd[0]),abs(fb-fd[1]))<=1e-8
        g["mechanical_sham"]=force0(y,ea)==fa and potential(y,ea)==pa
        fixture={"particle_id","position","solid_velocity","constitutive_state","bonds","reference_lengths"}
        checks={"real_mechanical_rejected":not preflight(fields,"SI"),"real_vertical_rejected":not preflight(fields,"SI",True),"missing_units_rejected":not preflight(fixture,None),"missing_reference_rejected":not preflight(fixture-{"reference_lengths"},"LJ"),"fixture_structural_pass":preflight(fixture,"LJ")}
        r["preflight"]=checks;g["preflight"]=all(checks.values())
        g["source_unchanged"]=digest(d)==before and sha(p.read_bytes())==meta["sha256"]
        r["gates"]={k:bool(v) for k,v in g.items()};req(len(g)==15,"gate count")
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as ex:
        traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r["wall_s"]=time.perf_counter()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (out/"result.json").write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("WORLD_E83M8A_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
