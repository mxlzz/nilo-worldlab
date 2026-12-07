"""One-solve diagnostic of SR05A affine stress fit; not an adaptive experiment."""
import hashlib,json,pathlib,sys,time,traceback,resource
import numpy as np
from skfem import MeshTri,Basis,ElementTriP2,ElementVector,LinearForm,asm,condense,solve
from skfem.models.elasticity import linear_elasticity
import wl_sr05a_mechanics as old
E=old.E;MU=old.MU;LAM=old.LAM;G=old.G;RHO=old.RHO
def grad_local(m,basis,u,xy,dtype):
    # Barycentric P2 basis, use differences of DOFs within each element
    # to avoid cancellation of rigid displacement.
    p=m.p.astype(dtype);t=m.t;v=p[:,t];a=v[:,0];B=v[:,1]-a;C=v[:,2]-a
    det=B[0]*C[1]-B[1]*C[0]
    g1=np.stack((C[1],-C[0]))/det;g2=np.stack((-B[1],B[0]))/det
    gl=np.stack((-g1-g2,g1,g2),axis=0) # (3,2,nel)
    def bary(points):
        d=points-a[:,:,None]
        l1=np.sum(g1[:,:,None]*d,axis=0);l2=np.sum(g2[:,:,None]*d,axis=0)
        return np.stack((1-l1-l2,l1,l2))
    l=bary(xy.astype(dtype));ed=basis.element_dofs;ix,iy=basis.split_indices()
    result=np.zeros((2,2,t.shape[1],xy.shape[2]),dtype=dtype)
    for comp,indices in enumerate((ix,iy)):
        mask=np.isin(ed,indices);old.req(np.all(mask.sum(axis=0)==6),"P2 component population")
        j0=np.argmax(mask,axis=0);ref=u[ed[j0,np.arange(ed.shape[1])]].astype(dtype)
        for j in range(ed.shape[0]):
            loc=basis.doflocs[:,ed[j]].astype(dtype)
            at=bary(loc[:,:,None])[:,:,0]
            # dyadic geometry, barycentric nodes exactly (or within roundoff)
            at2=np.rint(2*at).astype(int)
            old.req(np.max(np.abs(2*at-at2))<=1e-12 and np.all(at2.sum(axis=0)==2) and np.all(at2>=0),"P2 node classification")
            dN=np.zeros((2,t.shape[1],xy.shape[2]),dtype=dtype)
            for k in range(3):
                vertex=at2[k]==2
                dN+=gl[k,:,:,None]*(4*l[k]-1)[None,:,:]*vertex[None,:,None]
            for k,q in ((0,1),(0,2),(1,2)):
                edge=(at2[k]==1)&(at2[q]==1)
                dN+=4*(gl[k,:,:,None]*l[q][None,:,:]+gl[q,:,:,None]*l[k][None,:,:])*edge[None,:,None]
            diff=(u[ed[j]].astype(dtype)-ref)*mask[j]
            result[comp]+=dN*diff[None,:,None]
    return result
def stress(grad):
    return np.stack((2*MU*grad[0,0]+LAM*(grad[0,0]+grad[1,1]),2*MU*grad[1,1]+LAM*(grad[0,0]+grad[1,1]),MU*(grad[0,1]+grad[1,0])),axis=1)
def fit(s,X):
    Y=np.asarray(s,dtype=np.float64).transpose(0,2,1);XT=X.transpose(0,2,1);coef=np.linalg.solve(XT@X,XT@Y).transpose(0,2,1)
    rec=X@coef.transpose(0,2,1);err=np.abs(rec-Y);scale=np.maximum(np.max(np.abs(Y),axis=1,keepdims=True),1.);rel=err/scale
    i,j,k=np.unravel_index(np.argmax(rel),rel.shape)
    return {"fit":float(rel[i,j,k]),"worst_element":int(i),"quadrature":int(j),"component":int(k),"abs_error_Pa":float(err[i,j,k]),"scale_Pa":float(scale[i,0,k]),"max_absolute_Pa":float(err.max()),"fail_count":int(np.count_nonzero(np.max(rel,axis=(1,2))>1e-10))},coef
def scaled(a,b):
    return float(np.max(np.abs(a-b)/np.maximum(np.max(np.abs(b),axis=2,keepdims=True),1.)))
def main(src,out):
    start=time.monotonic();out.mkdir(parents=True,exist_ok=True);r={"status":"running","solves":0,"physical_advances":0}
    try:
        old.profile();manifest={}
        for l in (src/"manifest.sha256").read_text().splitlines():
            h,p=l.split("  ",1);n=p.removeprefix("evidence/P2/WL_SR_05A/");old.req(n!=p and n not in manifest and old.sha(src/n)==h,"archive "+n);manifest[n]=h
        old.req(len(manifest)==15,"manifest count")
        o=json.loads((src/"reference/P_owner.json").read_text());old.validate(o)
        # Regenerate exact historical geometry before any solve; do not change the failed gate.
        original=old.mesh(o);history=[]
        for level in range(3):
            with np.load(src/("reference/P_U"+str(level)+".npz"),allow_pickle=False) as z:
                same_p=np.array_equal(original.p,z["p"]);same_t=np.array_equal(original.t,z["t"])
                history.append({"level":level,"p_exact":bool(same_p),"t_exact":bool(same_t),"sort_t":bool(original.sort_t)})
                r["mesh_history"]=history
                old.req(same_p and same_t,"historical mesh identity")
                if level==2:
                    p=z["p"].copy();t=z["t"].copy()
            if level<2:original=original.refined(1)
        m=original.refined(1)
        def canonical(mesh):
            v=mesh.p[:,mesh.t].transpose(2,1,0)
            return sorted(tuple(sorted(tuple(float(a) for a in point) for point in tri)) for tri in v)
        ref=canonical(m);comparisons={}
        for flag in (False,True):
            restored=MeshTri(p.copy(),t.copy(),sort_t=flag);nxt=restored.refined(1)
            comparisons[str(flag)]={"u2_p_exact":bool(np.array_equal(restored.p,original.p)),"u2_t_exact":bool(np.array_equal(restored.t,original.t)),"u2_facets_exact":bool(np.array_equal(restored.facets,original.facets)),"sort_t":bool(restored.sort_t),"u3_sort_t":bool(nxt.sort_t),"u3_p_exact":bool(np.array_equal(nxt.p,m.p)),"u3_t_exact":bool(np.array_equal(nxt.t,m.t)),"u3_facets_exact":bool(np.array_equal(nxt.facets,m.facets)),"u3_geometric_equivalent":canonical(nxt)==ref}
            old.geometry(nxt,o)
        r["mesh_restore"]=comparisons
        old.req(all(comparisons["True"][k] for k in ("u2_p_exact","u2_t_exact","u3_p_exact","u3_t_exact","u3_facets_exact")),"corrected mesh identity")
        ids,c,area,h=old.geometry(m,o);basis=Basis(m,ElementVector(ElementTriP2()),intorder=4);old.req(basis.N<=130000,"budget")
        K=asm(linear_elasticity(LAM,MU),basis)
        @LinearForm
        def weight(v,w):return -RHO*G*v[1]
        f=asm(weight,basis);D=basis.get_dofs(lambda x:np.isclose(x[1],0.)).all();r["solves"]=1;u=solve(*condense(K,f,D=D));reaction=K@u-f;ix,iy=basis.split_indices();free=np.setdiff1d(np.arange(basis.N),D)
        xy=basis.global_coordinates();local=(xy-c[:,:,None])/h[None,:,None];X=np.stack((np.ones_like(local[0]),local[0],local[1]),axis=-1)
        ga=basis.interpolate(u).grad;gb=grad_local(m,basis,u,xy,np.float64);gc=grad_local(m,basis,u,xy,np.longdouble)
        sa,sb,sc=stress(ga),stress(gb),stress(gc)
        fa,ca=fit(sa,X);fb,cb=fit(sb,X);fc,cc=fit(sc,X)
        patch=np.zeros_like(u);patch[ix]=1e-5*basis.doflocs[0,ix];patch[iy]=-.25e-5*basis.doflocs[1,iy]
        sp=stress(grad_local(m,basis,patch,xy,np.float64));rigid=np.zeros_like(u);rigid[ix]=.123;rigid[iy]=-.234
        rigidgrad=grad_local(m,basis,rigid,xy,np.float64);patcherr=float(np.max(np.abs(sp-np.array([1e6,0,0])[None,:,None])))
        F=sum(o["mass_kg"])*G;rx=float(reaction[ix].sum());ry=float(reaction[iy].sum());mom=float(basis.doflocs[0,iy]@reaction[iy]-basis.doflocs[1,ix]@reaction[ix]);res=float(np.linalg.norm(reaction[free])/max(np.linalg.norm(f),1.));work=float(u@f);energy=float(u@(K@u));we=abs(energy-work)/max(abs(energy),abs(work),1e-30)
        eq=abs(rx)<=1e-7*F and abs(ry-F)<=1e-7*F and abs(mom-4*F)<=1e-7*4*F and res<=1e-7 and we<=1e-7 and np.all(u[D]==0) and work>0
        r.update(archive_members=len(manifest),owner_sha=old.digest(o),dofs=int(basis.N),elements=int(m.nelements),old=fa,local=fb,longdouble=fc,local_vs_extended=scaled(sb,sc),old_vs_extended=scaled(sa,sc),old_vs_local_abs_Pa=float(np.max(np.abs(sa-sb))),fit_condition_max=float(np.max(np.linalg.cond(X))),longdouble_eps=float(np.finfo(np.longdouble).eps),patch_error_Pa=patcherr,rigid_exact=bool(np.all(rigidgrad==0)),equilibrium={"pass":bool(eq),"reaction":[rx,ry,mom],"residual":res,"work_error":we})
        checks={"original_reproduced":fa["fit"]>1e-10,"local_fit":fb["fit"]<=1e-10,"local_reference":r["local_vs_extended"]<=1e-10,"patch":patcherr<=1.,"rigid":r["rigid_exact"],"equilibrium":bool(eq)}
        r["checks"]=checks;r["status"]="supports_instrument_correction" if all(checks.values()) else "diagnostic_inconclusive"
        np.savez_compressed(out/"diagnostic.npz",p=m.p,t=m.t,u=u,f=f,r=reaction,D=D,ix=ix,iy=iy,doflocs=basis.doflocs,element_dofs=basis.element_dofs,xy=xy,dx=basis.dx,grad_original=ga,grad_local=gb,grad_extended=gc,stress_original=sa,stress_local=sb,stress_extended=sc,coef_original=ca,coef_local=cb,coef_extended=cc)
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);old.write(out/"result.json",r);print(json.dumps(r,sort_keys=True),flush=True);return int(r["status"]=="instrument_failure")
if __name__=="__main__":sys.exit(main(*map(pathlib.Path,sys.argv[1:])))
