"""No-solve regression guard for SR05AR, using archived displacement and native mesh."""
import json,pathlib,sys,time,traceback,hashlib
import numpy as np
from skfem import MeshTri,Basis,ElementTriP2,ElementVector
import wl_sr05a_mechanics as m
from wl_sr05ar_local import grad_local,stress,fit,scaled
src=pathlib.Path(sys.argv[1]);diag=pathlib.Path(sys.argv[2]);out=pathlib.Path(sys.argv[3]);start=time.monotonic()
r={"status":"running","solves":0,"physical_advances":0,"cases":{}}
def rehash(root,prefix,count):
    rows=(root/"manifest.sha256").read_text().splitlines();m.req(len(rows)==count,"manifest count")
    seen=set()
    for line in rows:
        h,p=line.split("  ",1);name=p.removeprefix(prefix+"/");m.req(name!=p and name not in seen and m.sha(root/name)==h,"archive hash "+name);seen.add(name)
    return len(seen)
try:
    m.profile();r["archive_members"]={"A":rehash(src,"evidence/P2/WL_SR_05A",15),"ADR":rehash(diag,"evidence/P2/WL_SR_05AD_R",11)}
    parent=json.loads((diag/"result.json").read_text());m.req(parent["status"]=="supports_instrument_correction" and len(parent["checks"])==6 and all(parent["checks"].values()),"diagnostic gate")
    o=json.loads((src/"reference/P_owner.json").read_text());m.validate(o);mesh=m.mesh(o)
    for i in range(3):
        if i:mesh=mesh.refined(1)
        k="P_U"+str(i)
        with np.load(src/"reference"/(k+".npz"),allow_pickle=False) as z:a={n:z[n] for n in z.files}
        b=Basis(mesh,ElementVector(ElementTriP2()),intorder=4);xy=b.global_coordinates()
        ids,c,area,h=m.geometry(mesh,o)
        exact=all(np.array_equal(x,y) for x,y in ((mesh.p,a["p"]),(mesh.t,a["t"]),(b.doflocs,a["doflocs"]),(b.element_dofs,a["element_dofs"]),(xy,a["xy"]),(b.dx,a["dx"]),(ids,a["cell_ids"])))
        m.req(exact,"mesh/dof identity")
        u=a["u"];ga=b.interpolate(u).grad;gb=grad_local(mesh,b,u,xy,np.float64);gc=grad_local(mesh,b,u,xy,np.longdouble);sa,sb,sc=stress(ga),stress(gb),stress(gc)
        local=(xy-c[:,:,None])/h[None,:,None];X=np.stack((np.ones_like(local[0]),local[0],local[1]),axis=-1);fb,cb=fit(sb,X);fa,ca=fit(sa,X)
        terms,eta=m.indicator(mesh,c,area,h,cb,m.G,False);band=(ids%16>=7)&(ids%16<=8)&(ids//16==5)
        r["cases"][k]={"identity":exact,"original_fit":fa,"local_fit":fb,"local_vs_extended":scaled(sb,sc),"original_vs_local":scaled(sa,sb),"archived_vs_original":scaled(a["stress"],sa),"work_J":float(u@a["f"]),"rms_original_Pa":float(np.sqrt(np.sum(a["stress"][band,0]**2*a["dx"][band])/.5)),"rms_local_Pa":float(np.sqrt(np.sum(sb[band,0]**2*a["dx"][band])/.5)),"eta_original_sum":float(a["eta"].sum()),"eta_local_sum":float(eta.sum()),"eta_delta_max":float(np.max(np.abs(eta-a["eta"])))}
        row=r["cases"][k];row["pass"]=bool(fb["fit"]<=1e-10 and row["local_vs_extended"]<=1e-10 and row["original_vs_local"]<=1e-9 and row["archived_vs_original"]<=1e-9)
        m.req(row["pass"],"regression "+k)
    r["status"]="passed"
except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
r["wall_s"]=time.monotonic()-start;m.write(out,r);print(json.dumps(r,sort_keys=True));sys.exit(r["status"]!="passed")
