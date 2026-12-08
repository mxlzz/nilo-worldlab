"""CF02 zero-solve vertical regression over retained SR09C operands and boundary cases."""
import io,json,math,pathlib,sys
import numpy as np
import wl_sr09c_archive as arc
from wl_cf02_vertical import transfer_vertical
from wl_cf02_audit import reference_vertical,req
from p4_evap import fixtures

def check(x,d,l,c):
    inputs=tuple(np.asarray(v,dtype=float) for v in (x,d,l,c))
    before=[a.tobytes() for a in inputs]
    a=transfer_vertical(*inputs);b=reference_vertical(*inputs)
    req(all(np.array_equal(v,w) for v,w in zip(a,b)),"independent vertical oracle")
    req(before==[v.tobytes() for v in inputs],"mutation")
    return int(a[3].sum()),float(np.max(np.abs((a[0]-inputs[0])+(a[2]-inputs[1]))))
def main(parent,out):
    out.mkdir();data=arc.verify(parent)
    p=arc.read(parent/"preflight.json")["params"];c=np.zeros(len(p["z0"]),bool);c[p["core"]]=True
    limit=np.where(c,p["Ki"]*p["A_m2"]*p["dt_s"],0.)
    sc=np.asarray(p["lower_capacity_representable_m3"])
    report={"physical_advances":0,"members":len(data),"prefix_rows":0,"failures":{},"corrections":0,"max_balance_m3":0.}
    for label,end in (("live",138),("no_sediment",140),("observed",121)):
        start=121 if label=="observed" else 1
        for k in range(start,end+1):
            with np.load(io.BytesIO(data[f"{label}/capture{k:03d}.npz"]),allow_pickle=False) as a:
                for names,cap,lim in ((("Urem","Hp"),a["advance_Ucap"],limit),(("S","Ui"),sc,a["advance_prop"])):
                    corr,res=check(*(a["advance_"+key] for key in names),lim,cap)
                    report["corrections"]+=corr;report["max_balance_m3"]=max(report["max_balance_m3"],res)
                report["prefix_rows"]+=1
        if label!="observed":
            with np.load(io.BytesIO(data[f"{label}/failure{end+1:03d}.npz"]),allow_pickle=False) as a:
                corr,res=check(a["advance_Urem"],a["advance_Hp"],limit,a["advance_Ucap"])
                req(corr>0,"known failure not corrected")
                report["failures"][label]={"step":end+1,"corrections":corr,"balance_m3":res}
    req(report["prefix_rows"]==279 and len(data)==841,"parent population")
    tiny=np.nextafter(0.,1.)
    cases={"zero":(0.,0.,0.,1.),"subnormal":(tiny,tiny,tiny,3*tiny),"dry":(.2,0.,.01,.3),"almost_full":(np.nextafter(.3,0.),.1,.1,.3),"tiny_donor":(.2,1e-20,.01,.3),"capacity":(.25,.2,.2,.3),"rate":(.25,.2,.01,.5)}
    report["fixtures"]={name:check(*([v] for v in case)) for name,case in cases.items()}
    for case in ((.31,.1,.1,.3),(-1.,1.,1.,1.),(0.,float("nan"),1.,1.)):
        try:transfer_vertical(*(np.array([v]) for v in case))
        except ValueError:pass
        else:raise ValueError("bad input accepted")
    report["invalid_rejected"]=3;report["evap"]=fixtures(out);report["status"]="passed"
    arc.save(out/"result.json",report);print(json.dumps(report))
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
