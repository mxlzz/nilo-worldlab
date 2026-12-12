"""W6.4 G0 fixtures. No territorial advances."""
import copy,json,math,pathlib,sys
import numpy as np
import wl_w64_gravity as g
from p4_energy import capacity,TR,CS
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def fixture(z,core=None,wet=None):
    n=len(z);core=np.ones(n,bool) if core is None else np.array(core,bool)
    V=np.where(core,np.array(z)*g.C,0.)
    U=np.zeros(n);S=np.zeros(n);H=np.zeros(n)
    mu=np.where(core[:,None],np.array([.18,.30]),0.)
    ms=(V-mu.sum(axis=1))[:,None]*np.array([.6,.4])
    if wet:
        k,i=wet;{"U":U,"S":S,"H":H}[k][i]=.01
    T=np.where(core,300.-5.*(np.arange(n)%2),TR)
    E=capacity(V,U+S,H)*(T-TR)
    return {"Mu":mu.tolist(),"Ms":ms.tolist(),"U":U.tolist(),"S":S.tolist(),"H":H.tolist(),"E":E.tolist(),"ledger":{"gravity_heat_J":0.}},core
def run():
    checks={};groups=[[(0,1)],[],[],[]]
    s,c=fixture([3.,1.7]);original=copy.deepcopy(s);f,r=g.relax(s,c,groups)
    v=g.C*(1.3-g.CRIT)/2;heat=g.RG*v*(1.3-v/g.C)
    z=(np.array(f["Mu"])+np.array(f["Ms"])).sum(axis=1)/g.C
    req(s==original and abs(r["volume"]-v)<=1e-12 and abs(z[0]-z[1]-g.CRIT)<=1e-6 and abs(r["heat"]-heat)<=1e-6,"two-cell oracle")
    req(abs(r["transfers"][0]["enthalpy"]-CS*v*(300-TR))<=.001,"enthalpy oracle")
    checks["two_cell"]={"expected_v":v,"expected_heat":heat,"result":r,"z":z.tolist()}
    s2,c2=fixture([3.,2.]);f2,r2=g.relax(s2,c2,groups)
    req(f2==s2 and r2["volume"]==0,"subcritical")
    ff,rr=g.relax(s,c,groups,False);req(ff==s and rr["volume"]==0 and rr["before"][0]==1,"ablation")
    checks["subcritical_ablation"]=True
    for k,i in (("U",0),("H",1),("S",0),("S",1)):
        w,cc=fixture([3.,1.7],wet=(k,i));wf,wr=g.relax(w,cc,groups)
        req(wf==w and wr["volume"]==0,"wet "+k+str(i))
    checks["wet"]=True
    halo,cc=fixture([3.,1.7],[True,False]);gg=g.pairs((1,2),cc,[0],[1]);hf,hr=g.relax(halo,cc,gg)
    req(hf==halo and hr["volume"]==0,"halo")
    checks["halo"]=True
    # Reserve limit is a local algebraic guard; valid equal-area columns cannot
    # be both supercritical and exhaust the lower stock through this projection.
    req(float(g.available_stock(g.TARGET))==0. and float(g.available_stock(g.TARGET+g.RESERVE))<=1e-15 and abs(float(g.available_stock(g.TARGET+g.RESERVE+.01))-.01)<=1e-15,"reserve oracle")
    s3,c3=fixture([1.7,5.,1.7]);gg=g.pairs((1,3),c3,[0,1],[1,2]);f3,r3=g.relax(s3,c3,gg)
    req(r3["volume"]>0 and r3["after"][0]==0 and min(map(sum,f3["Ms"]))>0,"competition")
    checks["competition"]={"volume":r3["volume"],"sweeps":r3["sweeps"],"reserve_oracle":True}
    ss,cc=fixture([3.,1.7,3.,1.7,4.,2.,4.,2.,3.])
    t=[];h=[]
    for i in range(9):
        if i%3<2:t.append(i);h.append(i+1)
        if i//3<2:t.append(i);h.append(i+3)
    gg=g.pairs((3,3),cc,t,h);inv=g.pairs((3,3),cc,list(reversed(h)),list(reversed(t)))
    req(gg==inv,"orientation")
    a,ra=g.relax(ss,cc,gg);b,rb=g.relax(ss,cc,[list(reversed(q)) for q in gg])
    req(all(np.max(np.abs(np.array(a[k])-np.array(b[k])))<=1e-12 for k in ("Mu","Ms")) and np.max(np.abs(np.array(a["E"])-np.array(b["E"])))<=.001,"within color order")
    d,rd=g.relax(ss,cc,gg,order=(3,2,1,0))
    checks["order"]={"within_color_pass":True,"normal_volume":ra["volume"],"reversed_volume":rd["volume"],"max_height_difference":float(np.max(np.abs((np.array(a["Mu"])+np.array(a["Ms"])-np.array(d["Mu"])-np.array(d["Ms"])).sum(axis=1)/g.C)))}
    return checks
if __name__=="__main__":
    out=pathlib.Path(sys.argv[1]);out.write_text(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False)+"\n")
