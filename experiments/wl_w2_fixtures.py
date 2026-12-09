import json,sys,pathlib
import numpy as np
from wl_w2_layer import mix
C=np.array([True,True,True,False])
M=np.array([[.15,.15],[.4,.2],[.36,.12],[0.,0.]])
L=np.array([[.2,.8],[.8,.2],[.2,.8],[0.,0.]])
U=np.array([.1,.2,.16,0.]);S=np.array([.5,.5,.5,0.]);H=np.array([.1,.1,.1,0.])
old=[x.copy() for x in (M,L,U,S,H)]
m,l,u,s,h,x=mix(M,L,U,S,H,C,.4,4.)
def req(b): 
    if not b:raise ValueError("fixture")
req(np.allclose(m.sum(axis=1)[C],.48,rtol=0,atol=1e-12) and np.allclose(m[0],M[0]+L[0]*.18,rtol=0,atol=1e-12) and np.allclose(m[1],M[1]*(.48/.6),rtol=0,atol=1e-12))
req(np.array_equal(m[2],M[2]) and np.array_equal(l[2],L[2]) and np.allclose(u+s+h,U+S+H,rtol=0,atol=1e-12))
req(all(np.array_equal(a,b) for a,b in zip(old,(M,L,U,S,H))))
try:
    L[0]=[.01,.01];mix(M,L,U,S,H,C,.4,4.)
except ValueError as e:req(str(e)=="lower exhaustion")
else:raise ValueError("exhaustion not rejected")
pathlib.Path(sys.argv[1]).write_text(json.dumps({"status":"passed","exposure":True,"burial":True,"zero_halo":True,"nonmutation":True,"exhaustion_rejected":True})+"\n")
