"""E8.1R-A: isolated representable discharge acceptance, no new dynamics."""
import hashlib,io,json,pathlib,sys,time,resource,traceback,zipfile
from fractions import Fraction
import numpy as np
import e81d_diagnose as d
from p3_exner import req
DX=2.;DT=.1;A=4.;FILM=1e-8;MAX=64
def rational(x):return Fraction(float(x))
def flux(q):return q*DX*DT
def totals(q,t,h,N):
    f=flux(q);src=np.where(f>=0,t,h);dst=np.where(f>=0,h,t)
    g=np.zeros(N);inc=np.zeros(N);np.add.at(g,src,np.abs(f));np.add.at(inc,dst,np.abs(f))
    exact=[Fraction(0) for _ in range(N)]
    for i,v in zip(src,f):exact[int(i)]+=rational(abs(v))
    return f,src,g,inc,exact
def correct(H,q,scale,t,h,active):
    req(np.isfinite(q).all() and np.isfinite(H).all() and np.all(H>=0) and np.all(q[~active]==0),"input")
    q0=q.copy();q=q.copy();f,src,g,inc,exact=totals(q,t,h,len(H));changed=[]
    for i in range(len(H)):
        if exact[i]<=rational(H[i]) and g[i]<=H[i]:continue
        req(scale[i]<1,"nonlimited donor overdraw")
        idx=np.flatnonzero((src==i)&(f!=0));req(len(idx)>0,"missing outgoing")
        # Local sums in global link order, same additions as np.add.at.
        def local():
            v=np.abs(flux(q[idx]));return sum(map(rational,v),Fraction(0)),sum(map(float,v),0.)
        # Python sum on float may be compensated; explicit sequential accumulation below.
        def valid():
            v=np.abs(flux(q[idx]));a=0.
            for x in v:a+=float(x)
            return sum(map(rational,v),Fraction(0))<=rational(H[i]) and a<=H[i]
        steps=0;before=exact[i]
        while not valid():
            req(steps<MAX,"decrement limit")
            j=int(idx[np.argmax(np.abs(flux(q[idx])))])
            new=np.nextafter(q[j],0.);req(new!=q[j],"no progress")
            q[j]=new;steps+=1
        changed.append({"node":i,"decrements":steps,"old_excess_m3":float(before-rational(H[i]))})
    ff,ss,gg,ii,ex=totals(q,t,h,len(H))
    req(all(x<=rational(v) for x,v in zip(ex,H)) and np.all(gg<=H),"corrected budget")
    req(np.all(np.abs(q)<=np.abs(q0)) and np.all((q==0)|(np.signbit(q)==np.signbit(q0))) and np.array_equal(q[~active],q0[~active]),"direction/inactive")
    mask=np.isin(src,[x["node"] for x in changed])
    req(q[~mask].tobytes()==q0[~mask].tobytes(),"safe donor identity")
    removed=float(np.abs(ff-f).sum());req(removed<=1e-12,"volume correction bound")
    return q,ff,gg,ii,changed,removed
def fixtures():
    def run(H,q,scale,tail,head):
        H,q,scale,t,h=map(np.array,(H,q,scale,tail,head));a=np.ones(len(q),dtype=bool)
        orig=q.tobytes();z=correct(H,q,scale,t,h,a);req(q.tobytes()==orig,"fixture mutation");return z
    results={}
    cases=[("dry",[0.,0.],[0.],[0.,1.],[0],[1],False),("wet",[1.,0.],[.5],[1.,1.],[0],[1],False),("two_signs",[1.,0.,0.],[2.5,-2.5],[.5,1.,1.],[0,2],[1,0],False),("excess",[1.,0.],[np.nextafter(5.,np.inf)],[.5,1.],[0],[1],True),("subnormal",[np.nextafter(0.,1.),0.],[1e-322],[.5,1.],[0],[1],True)]
    for name,H,q,s,t,h,change in cases:
        a=run(H,q,s,t,h);b=run(H,q,s,t,h)
        req(bool(a[4])==change and a[0].tobytes()==b[0].tobytes() and a[4]==b[4],"fixture "+name)
        results[name]={"q":a[0].tolist(),"changes":a[4],"removed_m3":a[5]}
    try:run([1.,0.],[np.nextafter(5.,np.inf)],[1.,1.],[0],[1])
    except ValueError as e:req(str(e)=="nonlimited donor overdraw","reject reason")
    else:raise ValueError("nonlimited excess accepted")
    results["nonlimited_rejected"]=True
    return results
def main(out):
    out.mkdir();start=time.monotonic();r={"experiment":"E8.1R-A","cases":{},"gates":{},"new_physics_steps":0};g=r["gates"]
    try:
        parents,ref=d.load()
        p=pathlib.Path("evidence/E8/E81D");z=p/"e81d-diagnosis.zip";man=json.loads((p/"archive_manifest.json").read_text())
        req(z.stat().st_size==man["zip_bytes"]==1243265 and hashlib.sha256(z.read_bytes()).hexdigest()==man["zip_sha256"]=="105051dd48072308759d04dc887b6f5e007053ad357ac5691c8341c72bad3a88","diagnostic archive")
        with zipfile.ZipFile(z) as f:
            names=[x.filename for x in f.infolist() if not x.is_dir()]
            req(f.testzip() is None and len(names)==len(set(names))==16 and set(names)==set(man["members"]),"members")
            for k,v in man["members"].items():
                raw=f.read(k);req(len(raw)==v["bytes"] and hashlib.sha256(raw).hexdigest()==v["sha256"],"member")
            old=json.loads(f.read("e81d/result.json"));req(old==json.loads((p/"readback.json").read_text()) and not old["failed_gates"],"readback")
            caps={}
            for step in (121,235):
                with np.load(io.BytesIO(f.read(f"e81d/{step}/hydraulic.npz")),allow_pickle=False) as a:caps[step]={k:a[k].copy() for k in a.files}
        g["archives"]=True;r["fixtures"]=fixtures();g["fixtures"]=True
        for step,x in caps.items():
            parent=parents[step-1];before=d.digest(parent);H=x["final_H"];q=x["final_q"];scale=x["final_scale"];rr=float(x["final_rr"])
            c=parent.core.values.astype(bool);act=parent.active.values.astype(bool);t=parent["tail"].values;h=parent["head"].values
            req(np.array_equal(H,parent.H.values) and np.array_equal(flux(q),x["final_ff"]),"captured roundtrip")
            orig=totals(q,t,h,len(H));oldh=x["final_hh"];prior=[int(i) for i in np.flatnonzero(orig[2]>H)];exact_prior=[i for i,v in enumerate(orig[4]) if v>rational(H[i])]
            if step==235:g["negative_reproduced"]=609 in prior and 609 in exact_prior and oldh[609]<0 and orig[4][609]>rational(H[609])
            else:g["control_old_valid"]=bool(np.all(oldh>=0) and old["cases"]["121"]["archive_owner121_exact"])
            y=correct(H,q,scale,t,h,act);yy=correct(H,q,scale,t,h,act)
            qq,ff,gross,incoming,changes,removed=y
            rain=np.where(c,rr*DT*A,0.);Hn=H-gross+incoming+rain;hh=np.where(c,Hn/A,FILM)
            if not changes:hh=oldh.copy()
            boundary=c[t].astype(int)-c[h].astype(int);boundary[~act]=0
            bf=ff*boundary;outflow=float(bf[bf>0].sum());inflow=float(-bf[bf<0].sum())
            residual=float((hh[c]*A-H[c]).sum()+outflow-inflow-rain.sum())
            local=float(np.max(np.abs((hh[c]*A-Hn[c])/A)))
            identity=qq.tobytes()==q.tobytes() and ff.tobytes()==orig[0].tobytes() and hh.tobytes()==oldh.tobytes()
            g[f"{step}_identity_or_correction"]=identity if step==121 else bool(changes) and any(v["node"]==609 for v in changes) and hh[609]>=0
            g[f"{step}_conservation"]=bool(np.all(hh>=0) and np.all(hh[~c]==FILM) and np.all(qq[~act]==0) and np.all(gross<=H) and abs(residual)<=1e-8 and local<=1e-10 and inflow==0)
            g[f"{step}_repeat_immutable"]=all(np.array_equal(y[i],yy[i]) for i in range(4)) and changes==yy[4] and d.digest(parent)==before and np.array_equal(q,x["final_q"])
            r["cases"][str(step)]={"parent":before,"old_float_overdraw_nodes":prior,"old_exact_overdraw_nodes":exact_prior,"changes":changes,"removed_proposal_m3":removed,"old_min_h":float(oldh.min()),"new_min_h":float(hh.min()),"old_h609":float(oldh[609]),"new_h609":float(hh[609]),"global_residual_m3":residual,"local_residual_m":local,"out_m3":outflow,"identity":identity}
            np.savez_compressed(out/f"{step}.npz",H=H,q_old=q,q=qq,ff_old=orig[0],ff=ff,gross=gross,incoming=incoming,h_old=oldh,h=hh,scale=scale,tail=t,head=h,core=c,active=act,rain=rain)
        r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    r["gates"]={k:bool(v) for k,v in g.items()};d.write(out/"result.json",r);print("WORLD_E81RA_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit(main(pathlib.Path(sys.argv[1])))
