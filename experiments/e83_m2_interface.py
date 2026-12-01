"""M2: nonmatching P2 elastic trace constraint benchmark, no new constitutive law."""
import json,hashlib,pathlib,zipfile,sys,time,traceback,resource
import numpy as np
from scipy import sparse,linalg
from scipy.sparse.linalg import spsolve
from skfem import MeshTri,Basis,ElementTriP2,ElementVector,LinearForm,asm
from skfem.models.elasticity import linear_elasticity
L,h,b,rho,E,nu,g=8.,.4,1.,2500.,1e11,.25,9.81
F=rho*g*L*h*b;eps=1e-5;P=E*eps*h*b
ROOT=pathlib.Path(__file__).resolve().parents[1]
def req(ok,msg):
    if not ok:raise ValueError(msg)
def rel(a,b):return abs(a-b)/abs(b)
def sha(x):return hashlib.sha256(x).hexdigest()
def reference():
    p=ROOT/"evidence/E8/E83M1";zpath=p/"e83m1-roof.zip";man=json.loads((p/"archive_manifest.json").read_text())
    req(zpath.stat().st_size==2231325 and sha(zpath.read_bytes())==man["zip_sha256"]=="72bdd5e390f9026e95f613004c0f98052798faa053dd15cf1da1a8122d7362c1","M1 archive")
    with zipfile.ZipFile(zpath) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        req(z.testzip() is None and len(names)==len(set(names))==11 and set(names)==set(man["members"]),"M1 members")
        for n,a in man["members"].items():
            raw=z.read(n);req(len(raw)==a["bytes"] and sha(raw)==a["sha256"],"M1 member "+n)
        r=json.loads(z.read("e83m1/result.json"));req(r==json.loads((p/"readback.json").read_text()) and r["status"]=="passed_limited" and all(r["gates"].values()),"M1 gates")
    return r["cases"]["fine"]
def region(x0,x1,ys,gravity):
    m=MeshTri.init_tensor(np.linspace(x0,x1,81),ys)
    B=Basis(m,ElementVector(ElementTriP2()),intorder=4)
    mu=E/(2*(1+nu));lam=E*nu/(1-nu**2)
    K=asm(linear_elasticity(lam,mu),B).tocsr()
    @LinearForm
    def load(v,w):return -rho*gravity*b*v[1]
    f=asm(load,B)
    ix,iy=B.split_indices()
    return m,B,K,f,(ix,iy)
def trace_row(B,component,ys,y):
    ids=component[np.isclose(B.doflocs[0,component],4.,rtol=0,atol=1e-12)]
    k=int(np.clip(np.searchsorted(ys,y,side="right")-1,0,len(ys)-2))
    a,c=ys[k:k+2];mid=(a+c)/2;t=(y-a)/(c-a)
    row=np.zeros(B.N)
    for yy,w in zip((a,mid,c),(2*(t-.5)*(t-1),4*t*(1-t),2*t*(t-.5))):
        j=ids[np.isclose(B.doflocs[1,ids],yy,rtol=0,atol=1e-12)]
        req(len(j)==1,"P2 trace dof")
        row[j[0]]=w
    return row
def run(name,yr,ref,out):
    start=time.perf_counter();patch=name=="patch";connected=name!="disconnected";gravity=0. if patch else g
    yl=np.linspace(0,h,5);left=region(0,4,yl,gravity);right=region(4,8,yr,gravity)
    m1,B1,K1,f1,comp1=left;m2,B2,K2,f2,comp2=right
    n1=B1.N;n2=B2.N;K=sparse.block_diag((K1,K2),format="csr");f=np.r_[f1,f2]
    ys=np.unique(np.round(np.r_[yl,yr],12));samples=np.sort(np.r_[ys,(ys[1:]+ys[:-1])/2])
    C=np.stack([np.r_[trace_row(B1,comp1[j],yl,y),-trace_row(B2,comp2[j],yr,y)] for y in samples for j in (0,1)])
    _,R,piv=linalg.qr(C.T,mode="economic",pivoting=True)
    diag=np.abs(np.diag(R));rank=int(np.count_nonzero(diag>1e-10*diag.max()));keep=np.sort(piv[:rank]);Cr=C[keep]
    D1=B1.get_dofs(lambda x:np.isclose(x[0],0.)).all();D2=B2.get_dofs(lambda x:np.isclose(x[0],8.)).all()+n1;D=np.r_[D1,D2]
    U=np.setdiff1d(np.arange(n1+n2),D);u=np.zeros(n1+n2);affine=np.zeros_like(u)
    coords=np.concatenate((B1.doflocs,B2.doflocs),axis=1)
    comp=[np.r_[comp1[j],comp2[j]+n1] for j in (0,1)]
    affine[comp[0]]=eps*coords[0,comp[0]];affine[comp[1]]=-nu*eps*(coords[1,comp[1]]-h/2)
    if patch:u[D]=affine[D]
    rhs=(f[U]-K[U][:,D]@u[D])/E;A=K[U][:,U]/E
    if connected:
        Q=sparse.csr_matrix(Cr[:,U]);mat=sparse.bmat([[A,Q.T],[Q,None]],format="csc")
        sol=spsolve(mat,np.r_[rhs,-Cr[:,D]@u[D]]);u[U]=sol[:len(U)];multipliers=sol[len(U):]*E
    else:u[U]=spsolve(A.tocsc(),rhs);multipliers=np.zeros(rank)
    r=K@u-f
    J1=np.flatnonzero(np.isclose(B1.doflocs[0],4.));J2=np.flatnonzero(np.isclose(B2.doflocs[0],4.))+n1;J=np.r_[J1,J2]
    free=np.setdiff1d(U,J)
    def forces(ids):return np.array([r[np.intersect1d(ids,c)].sum() for c in comp])
    def moment(ids):
        ix=np.intersect1d(ids,comp[0]);iy=np.intersect1d(ids,comp[1])
        return float(np.sum((coords[0,iy]-4)*r[iy])-np.sum((coords[1,ix]-h/2)*r[ix]))
    scale=P if patch else F
    external=forces(D)+np.array([f[c].sum() for c in comp])
    seam=forces(J);seam_moment=moment(J)
    work=float(u@f+u[D]@r[D]);elastic=float(u@(K@u));seam_work=float(u[J]@r[J])
    area1=float(B1.dx.sum());area2=float(B2.dx.sum());mass=(area1+area2)*b*rho
    gap=float(np.max(np.abs(C@u)))
    mid1=-float(trace_row(B1,comp1[1],yl,h/2)@u[:n1]);mid2=-float(trace_row(B2,comp2[1],yr,h/2)@u[n1:])
    mid=(mid1+mid2)/2.;M=moment(J1)
    mu=E/(2*(1+nu));lam=E*nu/(1-nu**2)
    stress=[]
    for B,z in ((B1,u[:n1]),(B2,u[n1:])):
        gr=B.interpolate(z).grad;div=gr[0,0]+gr[1,1]
        stress.append(np.stack((2*mu*gr[0,0]+lam*div,2*mu*gr[1,1]+lam*div,mu*(gr[0,1]+gr[1,0]))))
    finite=all(np.isfinite(z).all() for z in [u,f,r,K.data,C,multipliers,*stress])
    disjoint=bool(m1.p[0].max()==m2.p[0].min()==4. and m1.p[0].min()==0. and m2.p[0].max()==8.)
    gates={"finite":finite,"mass":rel(mass,8000)<=1e-9 and disjoint,"free_residual":np.linalg.norm(r[free])<=1e-7*scale,"external_equilibrium":np.max(np.abs(external))<=1e-7*scale,"interface_force_balance":np.max(np.abs(seam))<=1e-7*scale,"interface_moment_balance":abs(seam_moment)<=1e-7*scale*h,"work":abs(elastic-work)<=1e-7*max(abs(elastic),1e-30)}
    if connected:
        gates.update(trace_continuity=gap<=1e-10,interface_work=abs(seam_work)<=1e-7*max(abs(elastic),1))
    stress_err=None
    if patch:
        target=np.array([E*eps,0.,0.])[:,None,None]
        stress_err=max(float(np.max(np.abs(s-target))) for s in stress)
        gates.update(affine_displacement=np.max(np.abs(u-affine))<=1e-9,uniform_stress=stress_err<=1e-6*E*eps,axial_transfer=rel(forces(J1)[0],P)<=1e-6)
    elif connected:
        gates.update(mid_reference=rel(mid,ref["mid_m"])<=.1,moment_reference=rel(M,ref["mid_moment_Nm"])<=.1,nonzero_transfer=abs(M)>0)
    else:gates.update(no_interface_force=np.max(np.abs(r[J]))<=1e-7*F,greater_deflection=mid>2*ref["mid_m"])
    data={"left_points":m1.p,"left_triangles":m1.t,"right_points":m2.p,"right_triangles":m2.t,"doflocs":coords,"left_ys":yl,"right_ys":yr,"samples":samples,"C":C,"C_keep":keep,"multipliers_N":multipliers,"u":u,"f":f,"r":r,"fixed_dofs":D,"interface_left":J1,"interface_right":J2,"stress_left":stress[0],"stress_right":stress[1],"K_data":K.data,"K_indices":K.indices,"K_indptr":K.indptr,"K_shape":np.array(K.shape)}
    p=out/(name+".npz");np.savez_compressed(p,**data)
    return {"case":name,"connected":connected,"patch":patch,"dofs":int(n1+n2),"trace_rows":int(len(C)),"rank":rank,"trace_dofs":int(len(J)),"trace_modes_remaining":int(len(J)-rank),"mass_kg":mass,"mid_m":mid,"mid_left_m":mid1,"mid_right_m":mid2,"left_interface_moment_Nm":M,"left_interface_force_N":forces(J1).tolist(),"right_interface_force_N":forces(J2).tolist(),"interface_force_residual_N":seam.tolist(),"interface_moment_residual_Nm":seam_moment,"external_residual_N":external.tolist(),"free_residual_N":float(np.linalg.norm(r[free])),"gap_m":gap,"interface_work_J":seam_work,"elastic_twice_J":elastic,"work_J":work,"patch_max_error_m":float(np.max(np.abs(u-affine))) if patch else None,"patch_stress_error_Pa":stress_err,"file_bytes":int(p.stat().st_size),"payload_bytes":int(sum(v.nbytes for v in data.values())),"wall_s":time.perf_counter()-start,"gates":{k:bool(v) for k,v in gates.items()}}
def main(out):
    out.mkdir();start=time.perf_counter();r={"experiment":"E8.3-M2","cases":{}}
    try:
        ref=reference();r["reference"]={k:ref[k] for k in ("mid_m","mid_moment_Nm","dofs")}
        for name in ("nested","nonnested","patch","disconnected"):
            yr=np.linspace(0,h,9) if name=="nested" else np.array([0.,.05,.2,.35,.4])
            a=run(name,yr,ref,out);r["cases"][name]=a
            print("CASE "+json.dumps(a,sort_keys=True,allow_nan=False),flush=True)
        r["status"]="passed_limited" if all(all(a["gates"].values()) for a in r["cases"].values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (out/"result.json").write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print("WORLD_E83M2_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
