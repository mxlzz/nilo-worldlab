"""SR05A readback: independent algebraic and geometric checks, no solver."""
import hashlib,json,math,pathlib,sys,time,traceback
import numpy as np
P=pathlib.Path(sys.argv[1]);C=pathlib.Path(sys.argv[2]);O=pathlib.Path(sys.argv[3]);E=1e11;NU=.25;RHO=2500.;MU=E/(2*(1+NU));LAM=E*NU/(1-NU**2)
checks={};metrics={};scientific={}
def ck(k,v):checks[k]=bool(v)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dg(o):return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def near(a,b,t=1e-10):return abs(a-b)<=t*max(abs(a),abs(b),1.)
def read(p):
    with np.load(p,allow_pickle=False) as x:return {k:x[k] for k in x.files}
def check_case(key,a,o,m):
    p,t=a["p"],a["t"];v=p[:,t];c=v.mean(axis=1);ij=np.floor(2*c).astype(int);ids=ij[0]+16*ij[1]
    area=np.abs((v[0,1]-v[0,0])*(v[1,2]-v[1,0])-(v[1,1]-v[1,0])*(v[0,2]-v[0,0]))*.5
    ck(key+"_coverage",np.all((ij[0]>=0)&(ij[0]<16)&(ij[1]>=0)&(ij[1]<6)) and np.all(v>=ij[:,None,:]/2-1e-12) and np.all(v<=(ij[:,None,:]+1)/2+1e-12) and (area>0).all() and np.max(np.abs(np.bincount(ids,weights=area,minlength=96)-np.array(o["mask"])*.25))<=1e-12 and np.array_equal(ids,a["cell_ids"]) and np.unique(np.sort(t,axis=0),axis=1).shape[1]==t.shape[1] and np.unique(t).size==p.shape[1])
    ed=np.sort(np.concatenate((t[[0,1]],t[[1,2]],t[[2,0]]),axis=1),axis=0).T;edges,cnt=np.unique(ed,axis=0,return_counts=True)
    ck(key+"_facets",np.all((cnt==1)|(cnt==2)) and np.array_equal(edges,a["facets"].T) and np.array_equal(cnt==1,a["f2t"][1]<0))
    boundary=edges[cnt==1];points=p[:,boundary].mean(axis=2);delta=p[:,boundary[:,1]]-p[:,boundary[:,0]]
    # exact grid edge membership and opposite occupancy
    def occ(x,y):
        i=np.floor(x*2).astype(int);j=np.floor(y*2).astype(int);valid=(i>=0)&(i<16)&(j>=0)&(j<6);r=np.zeros(len(i),int);r[valid]=np.asarray(o["mask"])[16*j[valid]+i[valid]];return r
    vert=delta[0]==0;hor=delta[1]==0;off=np.vstack((vert,hor))*.01
    ck(key+"_boundary",np.all(vert|hor) and np.all(occ(*(points+off))!=occ(*(points-off))))
    u,f,r,ix,iy,D=[a[k] for k in ("u","f","r","ix","iy","D")];g=m["g"];patch=m["patch"];F=sum(o["mass_kg"])*g
    free=np.setdiff1d(np.arange(len(u)),D);xy=a["doflocs"];rx=r[ix].sum();ry=r[iy].sum();moment=xy[0,iy]@r[iy]-xy[1,ix]@r[ix]
    scale=3e6 if patch else max(F,1.);mscale=scale*8 if patch else max(4*F,1.)
    work=float(u@f);elastic=float(u@(f+r));bd=float(u[D]@r[D])
    resid=np.linalg.norm(r[free])/max(np.linalg.norm(f),scale if patch else 1.)
    ck(key+"_equilibrium",abs(rx)<=1e-7*scale and abs(ry-F)<=1e-7*scale and abs(moment-4*F)<=1e-7*mscale and resid<=1e-7 and abs(elastic-work-bd)<=1e-7*max(abs(elastic),abs(work+bd),1e-30) and (g==0 or work>0) and m["equilibrium"] and near(elastic,m["elastic_twice_J"],1e-7))
    target=np.zeros(len(u))
    if patch:target[ix]=1e-5*xy[0,ix];target[iy]=-NU*1e-5*xy[1,iy]
    ck(key+"_clamp",np.array_equal(u[D],target[D]) and len(u)<=130000 and m["dofs"]==len(u) and m["owner_sha"]==dg(o) and all(np.isfinite(v).all() for v in a.values()))
    grad=a["grad"];s=np.stack((E/(1-NU**2)*(grad[0,0]+NU*grad[1,1]),E/(1-NU**2)*(grad[1,1]+NU*grad[0,0]),MU*(grad[0,1]+grad[1,0])),axis=1)
    ck(key+"_stress",np.max(np.abs(s-a["stress"])/np.maximum(np.abs(s),1.))<=1e-8)
    strain_energy=np.sum((s[:,0]*grad[0,0]+s[:,1]*grad[1,1]+s[:,2]*(grad[0,1]+grad[1,0]))*a["dx"])
    ck(key+"_energy_quadrature",near(strain_energy,m["elastic_twice_J"],1e-7))
    h=np.max(np.stack([np.linalg.norm(v[:,i]-v[:,j],axis=0) for i,j in ((0,1),(1,2),(2,0))]),axis=0);coef=a["coef"]
    local=(a["xy"]-c[:,:,None])/h[None,:,None];re=coef[:,:,0,None]+np.einsum("nsi,inq->nsq",coef[:,:,1:],local)
    ck(key+"_affine",np.max(np.abs(re-a["stress"])/np.maximum(np.max(np.abs(a["stress"]),axis=2,keepdims=True),1.))<=1e-10)
    dx=coef[:,:,1]/h[:,None];dy=coef[:,:,2]/h[:,None];vol=h*h*area*((dx[:,0]+dy[:,2])**2+(dx[:,2]+dy[:,1]-RHO*g)**2)
    fac=a["facets"];f2=a["f2t"];left=p[:,fac[0]].T;right=p[:,fac[1]].T;direction=right-left;L=np.linalg.norm(direction,axis=1);n=np.stack((direction[:,1],-direction[:,0]),axis=1)/L[:,None]
    def traction(k,pts,normal):
        local=(pts-c[:,k].T)/h[k,None];sig=coef[k,:,0]+np.einsum("nsi,ni->ns",coef[k,:,1:],local)
        return np.stack((sig[:,0]*normal[:,0]+sig[:,2]*normal[:,1],sig[:,2]*normal[:,0]+sig[:,1]*normal[:,1]),axis=1)
    inter=f2[1]>=0;boundary=~inter & ~((left[:,1]==0)&(right[:,1]==0));boundary &= not patch
    terms=[vol]
    for internal,mask in ((True,inter),(False,boundary)):
        k=f2[0,mask];tr0=traction(k,left[mask],n[mask]);tr1=traction(k,right[mask],n[mask])
        if internal:
            j=f2[1,mask];tr0-=traction(j,left[mask],n[mask]);tr1-=traction(j,right[mask],n[mask])
        q=L[mask]**2/3*np.sum(tr0**2+tr0*tr1+tr1**2,axis=1)
        z=np.bincount(k,weights=q*(.5 if internal else 1),minlength=len(h))
        if internal:z+=np.bincount(j,weights=.5*q,minlength=len(h))
        terms.append(z)
    terms=np.stack(terms);eta=terms.sum(axis=0)
    # Compare with scale of total indicator, avoiding relative cancellation at tiny terms.
    ck(key+"_indicator",np.max(np.abs(terms-a["terms"]))<=1e-9*max(float(np.max(a["terms"])),1.) and np.max(np.abs(eta-a["eta"]))<=1e-9*max(float(np.max(a["eta"])),1.))
    # Recompute displacement at target by quadratic polynomial from the local P2 vertical DOFs.
    pt=np.array([4.,2.75]);origin=v[:,0].T;B=(v[:,1]-v[:,0]).T;Q=(v[:,2]-v[:,0]).T;d=pt-origin;det=B[:,0]*Q[:,1]-B[:,1]*Q[:,0];l1=(d[:,0]*Q[:,1]-d[:,1]*Q[:,0])/det;l2=(B[:,0]*d[:,1]-B[:,1]*d[:,0])/det
    K=int(np.flatnonzero((l1>=-1e-10)&(l2>=-1e-10)&(l1+l2<=1+1e-10))[0]);dofs=a["element_dofs"][:,K];dofs=dofs[np.isin(dofs,iy)];coords=(xy[:,dofs].T-pt)/h[K];X=np.column_stack((np.ones(len(dofs)),coords,coords[:,0]**2,coords[:,0]*coords[:,1],coords[:,1]**2));mid=-float(np.linalg.solve(X,u[dofs])[0])
    band=(ids%16>=7)&(ids%16<=8)&(ids//16==5);rms=float(np.sqrt(np.sum(a["stress"][band,0]**2*a["dx"][band])/.5))
    ck(key+"_metrics",near(mid,m["mid_m"],1e-10) and near(rms,m["rms_sigma_xx_Pa"]) and near(work,m["compliance_J"]))
    if patch:ck(key+"_patch",np.max(np.abs(u-target))<=1e-9 and np.max(np.abs(a["stress"]-np.array([1e6,0.,0.])[None,:,None]))<=1 and m["patch_pass"])
    if g==0 and not patch:ck(key+"_zero",all(np.all(a[k]==0) for k in ("u","f","r","eta")) and m["zero_exact"])
    return {"mid_m":mid,"compliance_J":work,"rms_sigma_xx_Pa":rms,"dofs":len(u),"eta_sum":float(a["eta"].sum())}
start=time.monotonic()
try:
    pr=json.loads((P/"result.json").read_text());cr=json.loads((C/"result.json").read_text())
    ck("budget",pr["status"]==cr["status"]=="complete" and pr["solves"]==20 and cr["solves"]==3 and pr["physical_advances"]==0)
    ck("controls",len(pr["controls"])==3 and all(pr["controls"].values()) and len(cr["controls"])==3 and all(cr["controls"].values()))
    ck("archive",pr["archives"]=={"E83M1":{"sha256":"72bdd5e390f9026e95f613004c0f98052798faa053dd15cf1da1a8122d7362c1","members":11},"E83M2":{"sha256":"8e3c9d717c959bb9df02cdc05fd6a8caf9d233adbb405e7bf022aa2c6fe72d05","members":9}})
    for stage in ("P","R"):
        o=json.loads((P/(stage+"_owner.json")).read_text());mask=[int(y in (0,5) or x<2 or x>=14 or (stage=="P" and x in (7,8))) for y in range(6) for x in range(16)]
        ck(stage+"_owner",o["mask"]==mask and o["mass_kg"]==[625*i for i in mask] and sum(o["mass_kg"])+o["removed_kg"]==35000 and o["removed_kg"]==(0 if stage=="P" else 5000) and o["ids"]==list(range(96)))
        cases=pr["cases"][stage];ck(stage+"_population",set(cases)=={"U0","U1","U2","U3","U4","A1","A2","S1","S2"})
        metrics[stage]={}
        for k,m in cases.items():
            file=P/(stage+"_"+k+".npz");ck(stage+"_"+k+"_hash",sha(file)==m["file_sha"]);a=read(file);metrics[stage][k]=check_case(stage+"_"+k,a,o,m)
            if k[0] in "AS":
                parent=read(P/(stage+"_"+m["parent"]+".npz"));n=len(parent["eta"]);j=math.ceil(.2*n)
                if k[0]=="A":expected=np.lexsort((np.arange(n),-parent["eta"]))[:j]
                else:
                    c=parent["centroid"];order=np.lexsort((np.arange(n),c[0],c[1]));expected=order[np.floor((np.arange(j)+.5)*n/j).astype(int)]
                ck(stage+"_"+k+"_marks",np.array_equal(a["marks"],expected) and a["marks"].tolist()==m["marked"])
        ref=metrics[stage]["U4"];names=("mid_m","compliance_J","rms_sigma_xx_Pa");positive=all(metrics[stage][k][n]>0 for k in cases for n in names)
        err={k:[abs(v[n]-ref[n])/abs(ref[n]) if ref[n]!=0 else 1e100 for n in names] for k,v in metrics[stage].items()}
        en={k:max(x/y for x,y in zip(v,(.02,.02,.05))) for k,v in err.items()}
        dof={k:v["dofs"] for k,v in metrics[stage].items()}
        scientific[stage]={"positive_metrics":positive,"reference_converged":all(x<=y for x,y in zip(err["U3"],(.01,.01,.02))),"accuracy":all(x<=y for x,y in zip(err["A2"],(.02,.02,.05))),"errors":err,"normalized_errors":en,"dof_ratio":dof["A2"]/dof["S2"],"trajectory_dof_ratio":sum(dof[k] for k in ("U1","A1","A2"))/sum(dof[k] for k in ("U1","S1","S2")),"fine_dof_ratio":dof["A2"]/dof["U4"],"improve_U1":en["U1"]>0 and en["A2"]<=.8*en["U1"],"improve_S2":en["S2"]>0 and en["A2"]<=.8*en["S2"]}
        if stage=="R":
            for k in ("zero","patch"):
                file=P/(k+".npz");ck(k+"_hash",sha(file)==pr[k]["file_sha"]);check_case(k,read(file),o,pr[k])
            for k in ("U1","A1","A2"):
                a=read(P/("R_"+k+".npz"));b=read(C/(k+".npz"));ck("replay_"+k,set(a)==set(b) and all(np.array_equal(v,b[n]) for n,v in a.items()))
    s=scientific["R"];causal=metrics["R"]["U4"]["mid_m"]>=2*metrics["P"]["U4"]["mid_m"];comparable=.8<=s["dof_ratio"]<=1.25 and .8<=s["trajectory_dof_ratio"]<=1.25
    scientific["causal_support"]=causal;scientific["comparable"]=comparable
    valid=all(checks.values());reference=all(scientific[k]["reference_converged"] and scientific[k]["positive_metrics"] for k in ("P","R"))
    status="instrument_review_required" if not valid else "inconclusive_reference_or_cost" if not reference or not comparable else "passed_limited" if causal and all(scientific[k]["accuracy"] for k in ("P","R")) and s["improve_U1"] and s["improve_S2"] and s["fine_dof_ratio"]<=.5 else "negative_utility_or_response"
except Exception as e:
    traceback.print_exc();checks["exception"]=False;status="instrument_review_required";scientific["error"]=repr(e)
out={"status":status,"checks":checks,"metrics":metrics,"scientific":scientific,"wall_s":time.monotonic()-start};O.write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+"\n");print(json.dumps({"status":status,"failed":[k for k,v in checks.items() if not v]}));sys.exit(not all(checks.values()))
