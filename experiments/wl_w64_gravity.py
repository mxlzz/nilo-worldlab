"""W6.4 nominal dry granular relaxation. No solver, clock or independent material owner."""
import copy, math
import numpy as np
from wl_w2_layer import mix
from p4_energy import capacity,temp,transfer,CS,TR
from p3_exner import RHO_S,PHI,DX
A=DX*DX; C=(1-PHI)*A; TARGET=C*.2; CRIT=DX*math.tan(math.pi/6)
EPS=1e-6; RESERVE=1e-9; MAX_SWEEPS=128; RG=RHO_S*9.81
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def available_stock(V):
    return np.maximum(0.,V-TARGET-RESERVE)
def potential(mu,ms):
    z=(mu+ms).sum(axis=1)/C
    return .5*RG*C*z*z
def pairs(shape,core,tail,head):
    width=shape[1];groups=[[] for _ in range(4)]
    for t,h in zip(tail,head):
        t,h=int(t),int(h)
        if not (core[t] and core[h]):continue
        a,b=sorted((t,h))
        if b-a==1 and a//width==b//width:color=a%width%2
        elif b-a==width:color=2+a//width%2
        else:raise ValueError("noncardinal")
        groups[color].append((a,b))
    for group in groups:
        group.sort()
        nodes=[i for ab in group for i in ab]
        req(len(nodes)==len(set(nodes)),"color conflict")
    return groups
def eligible(mu,ms,U,S,H,groups):
    z=(mu+ms).sum(axis=1)/C
    dry=(U==0)&(S==0)&(H==0)
    available=available_stock((mu+ms).sum(axis=1))
    count=blocked=0
    for group in groups:
        for a,b in group:
            hi,lo=(a,b) if z[a]>z[b] else (b,a)
            if dry[a] and dry[b] and z[hi]-z[lo]>CRIT+EPS:
                if available[hi]>0:count+=1
                else:blocked+=1
    return count,blocked
def relax(state,core,groups,enabled=True,order=(0,1,2,3)):
    original=copy.deepcopy(state)
    mu,ms,U,S,H,E=(np.array(state[k],float) for k in ("Mu","Ms","U","S","H","E"))
    core=np.asarray(core,bool);n=len(core)
    req(all(x.shape==(n,) for x in (U,S,H,E)) and mu.shape==ms.shape==(n,2),"shape")
    req(all(np.all(x>=0) and np.isfinite(x).all() for x in (mu,ms,U,S,H,E)),"stock")
    req(np.all(np.abs(mu.sum(axis=1)[core]-TARGET)<=1e-12) and np.all(ms.sum(axis=1)[core]>0),"layers")
    req(all(core[a] and core[b] for group in groups for a,b in group),"halo")
    req(all(len({i for ab in group for i in ab})==2*len(group) for group in groups),"color conflict")
    req(sorted(order)==[0,1,2,3],"order")
    p0=math.fsum(potential(mu,ms));e0=math.fsum(E);class0=(mu+ms).sum(axis=0)
    before=eligible(mu,ms,U,S,H,groups);trace=[];sweeps=0
    if enabled:
        while eligible(mu,ms,U,S,H,groups)[0] and sweeps<MAX_SWEEPS:
            sweeps+=1
            for color in order:
                z=(mu+ms).sum(axis=1)/C;dry=(U==0)&(S==0)&(H==0)
                V=(mu+ms).sum(axis=1);T=temp(E,capacity(V,U+S,H),core)
                for a,b in groups[color]:
                    hi,lo=(a,b) if z[a]>z[b] else (b,a)
                    gap=z[hi]-z[lo]
                    if not (dry[hi] and dry[lo] and gap>CRIT+EPS):continue
                    v=min(C*(gap-CRIT)/2,.5*TARGET,float(available_stock(V[hi])))
                    if v<=0:continue
                    ids=np.array([hi,lo]);old_mu=mu[ids].copy();old_ms=ms[ids].copy()
                    old_E=E[ids].copy();d=old_mu[0]*(v/old_mu[0].sum())
                    oldP=math.fsum(potential(old_mu,old_ms))
                    mu[hi]-=d;mu[lo]+=d
                    vol=float(d.sum())
                    # Existing sensible advection is used on the isolated pair.
                    delta,_,ex,out,_,_=transfer(V[ids],T[ids],np.array([vol]),np.array([0]),np.array([1]),np.ones(2,bool),np.ones(1,bool),CS)
                    req(ex==out==0,"energy boundary")
                    heat=RG*vol*(gap-vol/C)
                    req(heat>=0 and math.isfinite(heat),"potential sign")
                    E[ids]+=delta;E[lo]+=heat
                    m,l,u,s,h,_=mix(mu[ids],ms[ids],U[ids],S[ids],H[ids],np.ones(2,bool),PHI,A)
                    req(np.all(u==0) and np.all(s==0) and np.all(h==0),"dry mix")
                    mu[ids]=m;ms[ids]=l
                    dp=oldP-math.fsum(potential(m,l))
                    req(abs(dp-heat)<=max(1e-6,1e-10*abs(oldP)),"potential oracle")
                    req(abs(math.fsum(E[ids])-math.fsum(old_E)-heat)<=.001,"pair energy")
                    trace.append({"sweep":sweeps,"color":color,"hi":int(hi),"lo":int(lo),"classes":d.tolist(),"volume":vol,"T_hi":float(T[hi]),"enthalpy":float(delta[1]),"heat":heat,"gap":float(gap),"potential_drop":dp})
    after=eligible(mu,ms,U,S,H,groups)
    req(not enabled or after[0]==0,f"gravity sweep budget: sweeps={sweeps}, accessible={after[0]}, blocked={after[1]}")
    heat=math.fsum(x["heat"] for x in trace);p1=math.fsum(potential(mu,ms))
    req(abs(p0-p1-heat)<=.001 and abs(math.fsum(E)-e0-heat)<=.001,"gravity global energy")
    req(np.max(np.abs((mu+ms).sum(axis=0)-class0))<=1e-9,"gravity classes")
    result=copy.deepcopy(state)
    if trace:
        result.update(Mu=mu.tolist(),Ms=ms.tolist(),E=E.tolist())
        result["ledger"]["gravity_heat_J"]+=heat
    req(state==original,"input mutation")
    return result,{"before":list(before),"after":list(after),"sweeps":sweeps,"transfers":trace,"volume":math.fsum(x["volume"] for x in trace),"heat":heat,"P_before":p0,"P_after":p1}
