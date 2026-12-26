"""W11.2 nominal texture-derived conductivity, with no material owner."""
import numpy as np
K0=.001
def req(x,msg):
    if not bool(x):raise ValueError(msg)
def nodes(Ms,core):
    Ms=np.asarray(Ms,float);core=np.asarray(core,bool)
    req(Ms.shape==(len(core),2) and np.isfinite(Ms).all() and np.all(Ms>=0),"grain stock")
    v=Ms.sum(axis=1);req(np.all(v[core]>0) and np.all(v[~core]==0),"grain core/halo")
    f=np.divide(Ms[:,1],v,out=np.full(len(v),.5),where=core)
    k=K0*(1.5/(1.+f))**2
    req(np.all(k>=.0005625-1e-15) and np.all(k<=.00225+1e-15),"conductivity range")
    return k
def links(k,tail,head,active):
    k=np.asarray(k,float);tail=np.asarray(tail,int);head=np.asarray(head,int);active=np.asarray(active,bool)
    req(tail.shape==head.shape==active.shape and np.all(k>0) and np.isfinite(k).all(),"face inputs")
    a,b=k[tail],k[head]
    out=np.full(len(tail),K0);out[active]=2*a[active]*b[active]/(a[active]+b[active])
    return out
def conductivity(Ms,core,tail,head,active):
    return links(nodes(Ms,core),tail,head,active)
