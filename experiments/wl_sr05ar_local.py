"""SR05AD-R validated arithmetic, extracted from blob514eadcab15b0be0c3bd43fa526919bf934a7a11."""
import numpy as np
E=1e11;NU=.25;MU=E/(2*(1+NU));LAM=E*NU/(1-NU**2)
def req(v,m):
    if not bool(v):raise ValueError(m)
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
        mask=np.isin(ed,indices);req(np.all(mask.sum(axis=0)==6),"P2 component population")
        j0=np.argmax(mask,axis=0);ref=u[ed[j0,np.arange(ed.shape[1])]].astype(dtype)
        for j in range(ed.shape[0]):
            loc=basis.doflocs[:,ed[j]].astype(dtype)
            at=bary(loc[:,:,None])[:,:,0]
            # dyadic geometry, barycentric nodes exactly (or within roundoff)
            at2=np.rint(2*at).astype(int)
            req(np.max(np.abs(2*at-at2))<=1e-12 and np.all(at2.sum(axis=0)==2) and np.all(at2>=0),"P2 node classification")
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
