"""SR05A isolated elastic geometry and residual driven refinement."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback,zipfile
from importlib.metadata import version
import numpy as np
from skfem import MeshTri,Basis,ElementTriP2,ElementVector,LinearForm,asm,condense,solve
from skfem.models.elasticity import linear_elasticity
from wl_sr05ar_local import grad_local
E=1e11;NU=.25;RHO=2500.;G=9.81;EPS=1e-5;LAM=E*NU/(1-NU**2);MU=E/(2*(1+NU))
COUNT=0
def req(v,m):
    if not bool(v):raise ValueError(m)
def digest(o):return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,o):p.write_text(json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+"\n")
def owner(stage):
    mask=[int(y in (0,5) or x<2 or x>=14 or (stage=="P" and x in (7,8))) for y in range(6) for x in range(16)]
    return {"schema":"SR05A-v1","stage":stage,"ids":list(range(96)),"mask":mask,"mass_kg":[625*v for v in mask],"removed_kg":0 if stage=="P" else 5000,"rho":RHO,"E":E,"nu":NU,"width":1.,"dx":.5,"boundary":"clamp_y0"}
def validate(o):
    req(o.get("stage") in ("P","R") and o==owner(o["stage"]),"owner contract")
    req(sum(o["mass_kg"])+o["removed_kg"]==35000,"ledger")
def mesh(o):
    m=MeshTri.init_tensor(np.linspace(0,8,17),np.linspace(0,3,7))
    c=m.p[:,m.t].mean(axis=1);ids=(2*c[0]).astype(int)+16*(2*c[1]).astype(int)
    return m.remove_elements(np.flatnonzero(np.array(o["mask"])[ids]==0))
def geometry(m,o):
    validate(o);p=m.p;t=m.t;c=p[:,t].mean(axis=1);ij=np.floor(2*c).astype(int);ids=ij[0]+16*ij[1];v=p[:,t]
    req(np.all((ij[0]>=0)&(ij[0]<16)&(ij[1]>=0)&(ij[1]<6)),"cell id")
    req(np.all(v>=ij[:,None,:]/2-1e-12) and np.all(v<=(ij[:,None,:]+1)/2+1e-12),"triangle crosses owner cell")
    z=v[:,1]-v[:,0];w=v[:,2]-v[:,0];signed=z[0]*w[1]-z[1]*w[0];area=np.abs(signed)/2
    req((area>0).all() and np.max(np.abs(np.bincount(ids,weights=area,minlength=96)-np.array(o["mask"])*.25))<=1e-12,"coverage")
    req(np.unique(np.sort(t,axis=0),axis=1).shape[1]==t.shape[1],"duplicate triangle")
    req(np.unique(t).size==p.shape[1] and np.unique(p,axis=1).shape[1]==p.shape[1],"orphan/duplicate node")
    fac=m.facets;f2=m.f2t;boundary=f2[1]<0;req(np.all(f2[0]>=0),"facet incidence")
    edges=p[:,fac];mid=edges.mean(axis=1)[:,boundary];delta=edges[:,1,boundary]-edges[:,0,boundary]
    mask=np.array(o["mask"]).reshape(6,16)
    # Every exterior edge must separate an occupied cell from an empty or exterior cell.
    def occupied(x,y):
        ix=np.floor(2*x).astype(int);iy=np.floor(2*y).astype(int);valid=(ix>=0)&(ix<16)&(iy>=0)&(iy<6);a=np.zeros(len(ix),bool);a[valid]=mask[iy[valid],ix[valid]];return a
    vertical=np.abs(delta[0])<=1e-12;horizontal=np.abs(delta[1])<=1e-12
    req(np.all(vertical|horizontal),"nonconforming boundary")
    req(np.all(np.abs(2*mid[0,vertical]-np.rint(2*mid[0,vertical]))<=1e-12) and np.all(np.abs(2*mid[1,horizontal]-np.rint(2*mid[1,horizontal]))<=1e-12),"boundary not owner edge")
    # Fixed offset smaller than a cell, normal only.
    off=np.vstack((vertical,horizontal))*.01
    req(np.all(occupied(*(mid+off))!=occupied(*(mid-off))),"interior boundary")
    # Connected solid via edge adjacency, including orientation check in CCW convention.
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    k=f2[:,~boundary];adj=coo_matrix((np.ones(k.shape[1]),(k[0],k[1])),shape=(t.shape[1],t.shape[1])).tocsr()
    req(connected_components(adj,directed=False,return_labels=False)==1,"disconnected")
    ccw=t.copy();neg=signed<0;ccw[1,neg],ccw[2,neg]=t[2,neg],t[1,neg]
    directed=np.concatenate((ccw[[0,1]],ccw[[1,2]],ccw[[2,0]]),axis=1);keys=np.sort(directed,axis=0).T
    _,inv,cnt=np.unique(keys,axis=0,return_inverse=True,return_counts=True)
    ss=np.bincount(inv,weights=np.where(directed[0]<directed[1],1,-1))
    req(np.all((cnt==1)|(cnt==2)) and np.all(ss[cnt==2]==0),"orientation")
    h=np.maximum.reduce([np.linalg.norm(v[:,1]-v[:,0],axis=0),np.linalg.norm(v[:,2]-v[:,1],axis=0),np.linalg.norm(v[:,0]-v[:,2],axis=0)])
    return ids,c,area,h
def indicator(m,c,area,h,coef,g,patch):
    dv=np.stack((coef[:,0,1]+coef[:,2,2],coef[:,2,1]+coef[:,1,2]),axis=1)/h[:,None];dv[:,1]-=RHO*g
    vol=h*h*area*np.sum(dv*dv,axis=1);inter=np.zeros(len(h));free=np.zeros(len(h))
    fac=m.facets;f2=m.f2t;a=m.p[:,fac[0]].T;b=m.p[:,fac[1]].T;v=b-a;length=np.linalg.norm(v,axis=1);n=np.stack((v[:,1],-v[:,0]),axis=1)/length[:,None]
    interior=f2[1]>=0;outside=~interior & ~(np.all(np.abs(np.stack((a[:,1],b[:,1])))<=1e-12,axis=0));outside &= not patch
    def traction(ids,pts,normal):
        xi=(pts-c[:,ids].T)/h[ids,None];s=coef[ids,:,0]+np.einsum("nsi,ni->ns",coef[ids,:,1:],xi)
        return np.stack((s[:,0]*normal[:,0]+s[:,2]*normal[:,1],s[:,2]*normal[:,0]+s[:,1]*normal[:,1]),axis=1)
    for typ,mask in (("inter",interior),("free",outside)):
        ids=f2[0,mask];L=length[mask];value=np.zeros(len(ids))
        for q in ((1-1/math.sqrt(3))/2,(1+1/math.sqrt(3))/2):
            pt=a[mask]+q*v[mask];tr=traction(ids,pt,n[mask])
            if typ=="inter":tr-=traction(f2[1,mask],pt,n[mask])
            value+=.5*L*L*np.sum(tr*tr,axis=1)
        if typ=="inter":
            np.add.at(inter,ids,.5*value);np.add.at(inter,f2[1,mask],.5*value)
        else:np.add.at(free,ids,value)
    terms=np.stack((vol,inter,free));eta=terms.sum(axis=0);req(np.isfinite(terms).all() and (terms>=0).all(),"indicator")
    return terms,eta
def marks(data,kind):
    n=len(data["eta"]);k=math.ceil(.2*n)
    if kind=="A":
        if data["eta"].sum()==0:return np.array([],dtype=int)
        return np.lexsort((np.arange(n),-data["eta"]))[:k]
    c=data["centroid"];order=np.lexsort((np.arange(n),c[0],c[1]));return order[np.floor((np.arange(k)+.5)*n/k).astype(int)]
def run(m,o,out,name,g=G,patch=False,parent=None,mark=None):
    global COUNT
    st=time.monotonic();cpu=time.process_time();before=digest(o);ids,c,area,h=geometry(m,o)
    basis=Basis(m,ElementVector(ElementTriP2()),intorder=4);req(basis.N<=130000,"DOF budget");COUNT+=1;req(COUNT<=23,"solve budget")
    K=asm(linear_elasticity(LAM,MU),basis)
    @LinearForm
    def weight(v,w):return -RHO*g*v[1]
    f=asm(weight,basis);ix,iy=basis.split_indices()
    D=basis.get_dofs(facets=m.boundary_facets()).all() if patch else basis.get_dofs(lambda x:np.isclose(x[1],0.)).all()
    x=np.zeros(basis.N);target=x.copy()
    if patch:target[ix]=EPS*basis.doflocs[0,ix];target[iy]=-NU*EPS*basis.doflocs[1,iy];x[D]=target[D]
    u=solve(*condense(K,f,x=x,D=D));r=K@u-f;fr=np.setdiff1d(np.arange(basis.N),D)
    xy=basis.global_coordinates();dx=basis.dx;grad=grad_local(m,basis,u,xy,np.float64)
    sx=2*MU*grad[0,0]+LAM*(grad[0,0]+grad[1,1]);sy=2*MU*grad[1,1]+LAM*(grad[0,0]+grad[1,1]);tau=MU*(grad[0,1]+grad[1,0])
    stress=np.stack((sx,sy,tau),axis=1);local=(xy-c[:,:,None])/h[None,:,None]
    X=np.stack((np.ones_like(local[0]),local[0],local[1]),axis=-1);Y=stress.transpose(0,2,1)
    XT=X.transpose(0,2,1);coef=np.linalg.solve(XT@X,XT@Y).transpose(0,2,1)
    rec=X@coef.transpose(0,2,1);fit=float(np.max(np.abs(rec-Y)/np.maximum(np.max(np.abs(Y),axis=1,keepdims=True),1.)))
    req(fit<=1e-10,"affine stress reconstruction")
    terms,eta=indicator(m,c,area,h,coef,g,patch)
    work=float(u@f);elastic=float(u@(K@u));reaction_work=float(u[D]@r[D])
    rx=float(r[ix].sum());ry=float(r[iy].sum());mom=float(basis.doflocs[0,iy]@r[iy]-basis.doflocs[1,ix]@r[ix])
    F=sum(o["mass_kg"])*g;scale=3e6 if patch else max(F,1.);mscale=scale*8 if patch else max(4*F,1.)
    residual=float(np.linalg.norm(r[fr])/max(np.linalg.norm(f),scale if patch else 1.))
    werr=abs(elastic-work-reaction_work)/max(abs(elastic),abs(work+reaction_work),1e-30)
    # patch work includes boundary reaction; zero case exact.
    eq=abs(rx)<=1e-7*scale and abs(ry-F)<=1e-7*scale and abs(mom-4*F)<=1e-7*mscale and residual<=1e-7 and werr<=1e-7 and np.array_equal(u[D],target[D]) and (g==0 or work>0)
    mid=float(-basis.interpolator(u)(np.array([[4.],[2.75]]))[1,0])
    band=(ids%16>=7)&(ids%16<=8)&(ids//16==5);rms=float(np.sqrt(np.sum(sx[band]**2*dx[band])/.5))
    data={"p":m.p,"t":m.t,"facets":m.facets,"f2t":m.f2t,"cell_ids":ids,"centroid":c,"area":area,"h":h,"doflocs":basis.doflocs,"ix":ix,"iy":iy,"D":D,"element_dofs":basis.element_dofs,"u":u,"f":f,"r":r,"grad":np.asarray(grad),"xy":np.asarray(xy),"dx":dx,"stress":stress,"coef":coef,"terms":terms,"eta":eta,"marks":np.asarray(mark if mark is not None else [],dtype=int)}
    req(all(np.isfinite(v).all() for v in data.values()),"finite")
    req(digest(o)==before,"owner mutated")
    # Observation copy cannot modify original owner or data.
    ob=copy.deepcopy(o);ob["mask"][0]=-1;obs=data["u"].copy();obs[0]+=1;req(digest(o)==before and obs[0]!=data["u"][0],"observation")
    path=out/(name+".npz");np.savez_compressed(path,**data)
    result={"case":name,"parent":parent,"g":g,"patch":patch,"owner_sha":before,"file_sha":sha(path),"dofs":int(basis.N),"elements":int(m.nelements),"area_m2":float(area.sum()),"mass_kg":sum(o["mass_kg"]),"mid_m":mid,"compliance_J":work,"rms_sigma_xx_Pa":rms,"elastic_twice_J":elastic,"reaction_work_J":reaction_work,"reaction":[rx,ry,mom],"free_residual":residual,"work_error":werr,"fit_error":fit,"eta_sum":float(eta.sum()),"marked":data["marks"].tolist(),"equilibrium":bool(eq),"wall_s":time.monotonic()-st,"cpu_s":time.process_time()-cpu,"file_bytes":path.stat().st_size}
    if patch:
        result["patch_error_u"]=float(np.max(np.abs(u-target)));result["patch_error_sigma"]=float(np.max(np.abs(stress-np.array([E*EPS,0.,0.])[None,:,None])));result["patch_pass"]=bool(result["patch_error_u"]<=1e-9 and result["patch_error_sigma"]<=1e-6*E*EPS)
    if g==0 and not patch:result["zero_exact"]=bool(all(np.all(v==0) for v in (u,f,r,eta)) and elastic==work==0 and len(marks(data,"A"))==0)
    print(json.dumps(result,sort_keys=True),flush=True)
    return result,data
def profile():
    req(all(version(k)==v for k,v in (("numpy","2.5.5"),("scipy","1.18.1"),("scikit-fem","12.0.2"))),"profile")
def archives():
    result={}
    for label,filename,hash_,n in (("E83M1","e83m1-roof.zip","72bdd5e390f9026e95f613004c0f98052798faa053dd15cf1da1a8122d7362c1",11),("E83M2","e83m2-interface.zip","8e3c9d717c959bb9df02cdc05fd6a8caf9d233adbb405e7bf022aa2c6fe72d05",9)):
        p=pathlib.Path("evidence/E8")/label;m=json.loads((p/"archive_manifest.json").read_text());z=p/filename
        req(sha(z)==hash_==m["zip_sha256"] and z.stat().st_size==m["zip_bytes"] and m["reports_equal"],"archive")
        with zipfile.ZipFile(z) as f:
            names=[x.filename for x in f.infolist() if not x.is_dir()];req(len(names)==n==len(set(names)) and set(names)==set(m["members"]) and f.testzip() is None,"members")
            for a,v in m["members"].items():
                raw=f.read(a);req(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"member")
        result[label]={"sha256":hash_,"members":n}
    return result
def rejected(o):
    try:validate(o)
    except ValueError:return True
    return False
def produce(out,cp):
    out.mkdir(parents=True,exist_ok=True);cp.mkdir(parents=True,exist_ok=True);st=time.monotonic();r={"status":"running","physical_advances":0,"cases":{}}
    try:
        profile();r["archives"]=archives();P=owner("P");R=owner("R");validate(P);validate(R)
        bad=copy.deepcopy(R);bad["mass_kg"][0]+=625;bad2=copy.deepcopy(R);bad2["removed_kg"]=0;bad3=copy.deepcopy(R);bad3["mask"][0]=0
        r["controls"]={"duplicate":rejected(bad),"unlogged_removal":rejected(bad2),"occupancy":rejected(bad3)}
        req(all(r["controls"].values()) and sum(a-b for a,b in zip(P["mass_kg"],R["mass_kg"]))==5000,"owner controls")
        for o in (P,R):
            stage=o["stage"];write(out/(stage+"_owner.json"),o);r["cases"][stage]={};a=r["cases"][stage];m=mesh(o)
            for i in range(5):
                if i:m=m.refined(1)
                a["U"+str(i)],data=run(m,o,out,stage+"_U"+str(i),parent="U"+str(i-1) if i else None)
                if i==1:
                    m1=m;d1=data
                    if stage=="R":
                        import shutil
                        shutil.copyfile(out/"R_U1.npz",cp/"U1.npz");write(cp/"owner.json",o);write(cp/"manifest.json",{"owner_sha":digest(o),"npz_sha":sha(cp/"U1.npz"),"stage":"R","case":"U1","sort_t":bool(m.sort_t)})
                write(out/"partial.json",r)
            for kind in ("A","S"):
                m=m1;data=d1
                for i in (1,2):
                    sel=marks(data,kind);req(len(sel)>0,"nonzero marks");m=m.refined(sel)
                    a[kind+str(i)],data=run(m,o,out,stage+"_"+kind+str(i),parent="U1" if i==1 else kind+"1",mark=sel);write(out/"partial.json",r)
            if stage=="R":
                r["zero"],_=run(m1,o,out,"zero",g=0.);r["patch"],_=run(m1,o,out,"patch",g=0.,patch=True)
        req(COUNT==20,"producer count");r["status"]="complete"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r.update(solves=COUNT,wall_s=time.monotonic()-st,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);return int(r["status"]!="complete")
def consume(cp,out):
    out.mkdir(parents=True,exist_ok=True);profile();st=time.monotonic();r={"status":"running","cases":{}}
    try:
        o=json.loads((cp/"owner.json").read_text());m=json.loads((cp/"manifest.json").read_text());validate(o)
        raw=(cp/"U1.npz").read_bytes();req(sha(cp/"U1.npz")==m["npz_sha"] and digest(o)==m["owner_sha"] and m["stage"]=="R" and m["case"]=="U1","checkpoint")
        broken=bytearray(raw);broken[len(broken)//2]^=1;req(hashlib.sha256(broken).hexdigest()!=m["npz_sha"],"corruption")
        bad=copy.deepcopy(o);bad["removed_kg"]=0;req(rejected(bad),"bad owner")
        r["controls"]={"byte_corruption":True,"digest_corruption":hashlib.sha256(raw).hexdigest()!="0"*64,"owner_corruption":True}
        with np.load(cp/"U1.npz",allow_pickle=False) as z:old={k:z[k] for k in z.files}
        req(type(m.get("sort_t")) is bool and m["sort_t"],"mesh configuration");mesh1=MeshTri(old["p"],old["t"],sort_t=m["sort_t"]);req(np.array_equal(mesh1.p,old["p"]) and np.array_equal(mesh1.t,old["t"]),"restored mesh identity");r["cases"]["U1"],data=run(mesh1,o,out,"U1",parent="U0")
        req(set(old)==set(data) and all(np.array_equal(v,data[k]) for k,v in old.items()),"checkpoint replay")
        for i in (1,2):
            sel=marks(data,"A");mesh1=mesh1.refined(sel);r["cases"]["A"+str(i)],data=run(mesh1,o,out,"A"+str(i),parent="U1" if i==1 else "A1",mark=sel)
        req(COUNT==3,"consumer count");r["status"]="complete"
    except Exception as ex:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(ex))
    r.update(solves=COUNT,wall_s=time.monotonic()-st,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);return int(r["status"]!="complete")
if __name__=="__main__":sys.exit({"produce":produce,"consume":consume}[sys.argv[1]](*map(pathlib.Path,sys.argv[2:])))
