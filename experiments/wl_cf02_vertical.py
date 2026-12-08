"""Conservative bounded receiver increment. No physical provider."""
from fractions import Fraction
import math
import numpy as np

def transfer_vertical(receiver,donor,limit,capacity):
    x,d,l,c=map(np.asarray,(receiver,donor,limit,capacity))
    if not (x.shape==d.shape==l.shape==c.shape and all(a.dtype==np.float64 and np.isfinite(a).all() and np.all(a>=0) for a in (x,d,l,c)) and np.all(x<=c)):
        raise ValueError("vertical inputs")
    bound=np.minimum(d,l);p=np.minimum(c,x+bound)
    if not np.isfinite(p).all():raise ValueError("vertical proposal")
    y=p.copy();delta=y-x;corrected=np.zeros(x.shape,dtype=np.int64)
    # Fast safe test: for y<=2*x the subtraction is exact (Sterbenz, including gradual underflow).
    # Otherwise use exact rational operands. Never round up an accepted receiver beyond either bound.
    for i in np.ndindex(x.shape):
        xx,bb=float(x[i]),float(bound[i]);yy=float(y[i])
        def excess(z):
            if z<=2*xx:return z-xx>bb
            return Fraction(z)-Fraction(xx)>Fraction(bb)
        if excess(yy):
            z=math.nextafter(yy,xx)
            if excess(z) or z<xx or yy-z>1e-12:raise ValueError("vertical representability domain")
            y[i]=z;corrected[i]=1
    delta=y-x;remaining=d-delta
    if not (np.all(y>=x) and np.all(y<=c) and np.all(delta>=0) and np.all(delta<=bound) and np.all(remaining>=0) and np.all(p-y<=1e-12)):
        raise ValueError("vertical acceptance")
    if np.max(np.abs((y-x)+(remaining-d)))>1e-10:raise ValueError("vertical local balance")
    return y,delta,remaining,corrected
