"""Two mixed porous layers; conservative internal interface."""
import numpy as np
def req(b,msg):
    if not bool(b):raise ValueError(msg)
def lower(M,C,phi,A):
    B=np.where(C,M.sum(axis=1)/((1-phi)*A),1.)
    cap=np.where(C,phi*A*B,0.);cap=np.where(cap/(phi*A)>B,np.nextafter(cap,0.),cap)
    return B,cap
def mix(Mu,Ms,U,S,H,C,phi,A):
    target=(1-phi)*A*.2
    req(all(np.isfinite(x).all() and np.all(x>=0) for x in (Mu,Ms,U,S,H)),"mix input")
    vu=Mu.sum(axis=1);vs=Ms.sum(axis=1);delta=target-vu
    req(np.all(vu[C]>0) and np.all(vs[C]>0),"layer exhaustion")
    x=np.where(C&(np.abs(delta)>1e-14),delta,0.)
    req(np.all(x[C]<vs[C]),"lower exhaustion")
    up=np.divide(np.maximum(x,0.),vs,out=np.zeros_like(vs),where=C)
    down=np.divide(np.maximum(-x,0.),vu,out=np.zeros_like(vu),where=C)
    moved=Ms*up[:,None]-Mu*down[:,None];water=S*up-U*down
    mu=Mu+moved;ms=Ms-moved;u=U+water;s=S-water
    B,SC=lower(ms,C,phi,A);UC=phi/(1-phi)*mu.sum(axis=1)
    ru=np.maximum(u-UC,0.);rs=np.maximum(s-SC,0.)
    req(np.max(ru+rs)<=1e-12,"non-roundoff mix overflow")
    u=np.minimum(u,UC);s=np.minimum(s,SC);h=H+ru+rs
    req(all(np.all(a>=0) for a in (mu,ms,u,s,h)) and np.all(ms.sum(axis=1)[C]>0),"mix domain")
    req(np.max(np.abs(mu+ms-Mu-Ms))<=1e-12 and np.max(np.abs(u+s+h-U-S-H))<=1e-12 and np.max(np.abs(mu.sum(axis=1)[C]-target))<=1e-12,"mix balance")
    return mu,ms,u,s,h,{"solid_signed":moved.tolist(),"water_signed":water.tolist(),"roundoff_upper":ru.tolist(),"roundoff_lower":rs.tolist(),"Mu_before":Mu.tolist(),"Ms_before":Ms.tolist(),"U_before":U.tolist(),"S_before":S.tolist(),"H_before":H.tolist(),"Mu_after":mu.tolist(),"Ms_after":ms.tolist(),"U_after":u.tolist(),"S_after":s.tolist(),"H_after":h.tolist(),"lower_b":B.tolist(),"lower_cap":SC.tolist()}
