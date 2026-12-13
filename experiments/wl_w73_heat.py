"""W7.3 exclusive layer energy; transient mass mirrors only for incidence checks."""
import numpy as np
import math
from p4_energy import CS,CW,TR
F=np.array([1,1,2,4,8,16,32,64,72],float)/200
WEIGHTS={"Mu":np.r_[F,0.],"U":np.r_[F,0.],"Ms":np.r_[np.zeros(9),1.],"S":np.r_[np.zeros(9),1.],"H":np.r_[1.,np.zeros(9)]}
CP={"Mu":CS,"Ms":CS,"U":CW,"S":CW,"H":CW}
def req(ok,msg):
    if not bool(ok):raise ValueError(msg)
def aggregate(Mu,Ms,U,S,H):
    return dict(Mu=Mu.sum(axis=1),Ms=Ms.sum(axis=1),U=U.copy(),S=S.copy(),H=H.copy())
def capacity(m):
    return sum(m[k][:,None]*CP[k]*WEIGHTS[k][None,:] for k in WEIGHTS)
def temperature(E,m,core):
    c=capacity(m);req(np.all(c[core]>0) and np.all(E[core]>0) and np.all(E[~core]==0) and np.isfinite(E).all(),"thermal capacity")
    t=np.divide(E,c,out=np.zeros_like(E),where=c>0)+TR
    req(np.all((t[core]>=290.-1e-10)&(t[core]<=310.+1e-10)),"layer T bounds")
    return t
def initialize(Mu,Ms,U,S,H,T):
    return capacity(aggregate(Mu,Ms,U,S,H))*(T[:,None]-TR)
class Heat:
    def __init__(self,E,Mu,Ms,U,S,H,core):
        self.E=E.copy();self.m=aggregate(Mu,Ms,U,S,H);self.core=core
        self.ids=np.flatnonzero(core);self.records={};self.local=0.
        temperature(self.E,self.m,core)
    def T(self):return temperature(self.E,self.m,self.core)
    def packet(self,label,source,target,src,dst,vol):
        return label,source,target,np.asarray(src,int),np.asarray(dst,int),np.asarray(vol,float)
    def lateral(self,label,pool,f,t,h):
        mag=np.abs(f);return self.packet(label,pool,pool,np.where(f>=0,t,h),np.where(f>=0,h,t),mag)
    def localpacket(self,label,source,target,vol):
        return self.packet(label,source,target,self.ids,self.ids,vol[self.ids])
    def batch(self,stage,packets):
        # All donors see the same pre-stage state; no re-donation of incoming packets.
        t=self.T();m=self.m;E=self.E;de=np.zeros_like(E)
        dm={k:np.zeros_like(v) for k,v in m.items()};gross={k:np.zeros_like(v) for k,v in m.items()};out=0.
        rec={}
        for label,source,target,src,dst,vol in packets:
            req(label not in rec and CP[source]==CP[target] and src.shape==dst.shape==vol.shape and np.isfinite(vol).all() and np.all(vol>=0),"packet shape/phase")
            req(np.all(vol[~self.core[src]]==0),"undeclared inflow")
            np.add.at(gross[source],src,vol);np.add.at(dm[source],src,-vol);np.add.at(dm[target],dst,vol)
            ent=vol[:,None]*CP[source]*WEIGHTS[source]*(t[src]-TR)
            total=ent.sum(axis=1);np.add.at(de,src,-ent)
            np.add.at(de,dst,total[:,None]*WEIGHTS[target]);out+=math.fsum(total[~self.core[dst]])
            rec[label]={"volume_m3":math.fsum(vol),"energy_J":math.fsum(total),"by_donor_layer_J":ent.sum(axis=0).tolist(),"export_J":math.fsum(total[~self.core[dst]])}
        req(all(np.all(gross[k]<=m[k]+1e-12) for k in m),"thermal donor overdraw")
        de[~self.core]=0.
        for k in m:
            dm[k][~self.core]=0.;m[k]=m[k]+dm[k];req(np.all(m[k]>=-1e-12),"negative phase")
        self.E=E+de
        err=max(float(np.max(np.abs(self.E-E-de))),abs(math.fsum(de.ravel())+out))
        req(err<=.001,"packet incidence");self.local=max(self.local,err);self.records[stage]=rec
        return out
    def check(self,Mu,Ms,U,S,H):
        expected=aggregate(Mu,Ms,U,S,H)
        req(all(np.max(np.abs(expected[k]-self.m[k]))<=1e-10 for k in expected),"native phase incidence")
        # Native stocks are authoritative. No correction of energy.
        self.m=expected;self.T()
    def rain(self,rain):
        self.m["H"]+=rain;self.E[:,0]+=rain*CW*(300-TR)
    def conduct(self,A,phi,dt,k=2.):
        t=self.T();c=capacity(self.m);vu=self.m["Mu"];vs=self.m["Ms"]
        dz=np.column_stack((vu[:,None]*F/((1-phi)*A),vs/((1-phi)*A)))
        G=np.divide(dt*k*A,(dz[:,:-1]+dz[:,1:])/2,out=np.zeros((len(vu),9)),where=self.core[:,None])
        rate=np.zeros_like(c);rate[:,:-1]+=G;rate[:,1:]+=G
        stab=float(np.max(rate[self.core]/c[self.core]));req(stab<=1.,"thermal stability")
        J=G*(t[:,:-1]-t[:,1:]);d=np.zeros_like(c);d[:,:-1]-=J;d[:,1:]+=J
        e=self.E+d;err=max(float(np.max(np.abs(e-self.E-d))),float(np.max(np.abs(d.sum(axis=1)))))
        req(err<=1e-6 and np.all(J*(t[:,:-1]-t[:,1:])>=0),"thermal conduction incidence")
        self.E=e;self.T();return J,stab,err
