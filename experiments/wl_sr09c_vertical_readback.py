"""Retrospective SR09C seed05: audit archived valid prefix and diagnose vertical guard. No solvers."""
import io,json,pathlib,sys,traceback
from fractions import Fraction
import numpy as np
import wl_sr09c_archive as arc
from wl_sr09c_audit import row_checker,digest,req

def main(src,dest):
    data=arc.verify(src)
    ref=arc.read(src/"preflight.json");P=ref["params"];check,rowcheck=row_checker(ref)
    def row(label,k):return json.loads(data[f"{label}/row{k:03d}.json"])
    def cap(label,k,kind="capture"):return np.load(io.BytesIO(data[f"{label}/{kind}{k:03d}.npz"]),allow_pickle=False)
    counts=arc.read(src/"attempts.json")
    req(counts=={"attempts":281,"by_case":{"live":139,"no_sediment":141,"observed":1}},"original count")
    result={"physical_advances":0,"original_attempts":counts,"members":len(data),"prefix":{},"failures":{}}
    for label,end,mode in (("live",138,"active"),("no_sediment",140,"no_sediment"),("observed",121,"active")):
        prev=arc.read(src/label/"initial.json");start=prev["epoch"];check(prev,start,mode)
        maxes={};errors=[];audited=0
        for k in range(start+1,end+1):
            r=row(label,k)
            try:
                with cap(label,k) as x:rowcheck(prev,r,x,False,mode,maxes)
                audited+=1
            except Exception as e:errors.append({"step":k,"error":repr(e)})
            prev=r["state"]
        req(prev==arc.read(src/label/"last_valid.json"),"last valid")
        result["prefix"][label]={"rows":end-start,"audited":audited,"errors":errors,"maxima":maxes}
        if label=="observed":continue
        k=end+1
        error=data[f"{label}/error{k:03d}.log"].decode()
        req("vertical bounds" in error,"unexpected error")
        with cap(label,k,"failure") as x:
            vals={n:x["advance_"+n] for n in ("I","Hi","D","Ur","Hp","Urem","Ui","Ucap","S","Sr","prop")}
            SC=np.asarray(P["lower_capacity_representable_m3"])
            req(np.array_equal(vals["S"],np.asarray(prev["S"])),"failure parent S")
            req(np.array_equal(vals["I"],vals["Ui"]-vals["Urem"]) and np.array_equal(vals["Hi"],vals["Hp"]-vals["I"]) and np.array_equal(vals["D"],vals["Sr"]-vals["S"]) and np.array_equal(vals["Ur"],vals["Ui"]-vals["D"]),"guard arithmetic")
            req(np.array_equal(vals["Sr"],np.minimum(SC,vals["S"]+np.minimum(vals["Ui"],vals["prop"]))),"recharge reconstruction")
            req(np.array_equal(vals["Ui"],np.minimum(vals["Ucap"],vals["Urem"]+np.minimum(vals["Hp"],np.where(np.isin(np.arange(len(SC)),P["core"]),P["Ki"]*P["A_m2"]*P["dt_s"],0.)))),"infiltration reconstruction")
            neg={n:np.flatnonzero(vals[n]<0).tolist() for n in ("I","Hi","D","Ur")}
            req(any(neg.values()),"negative guard not reproduced")
            nodes=sorted(set(i for v in neg.values() for i in v))
            details=[]
            with cap(label,end) as last:
                for i in nodes:
                    v={n:float(a[i]) for n,a in vals.items()}
                    v["SC"]=float(SC[i]);v["S_minus_SC"]=v["S"]-v["SC"]
                    # Exact difference of retained float operands, not a new physical calculation.
                    v["I_minus_Hp_exact"]=str(Fraction(v["Ui"])-Fraction(v["Urem"])-Fraction(v["Hp"]))
                    v["Sr_minus_S_exact"]=str(Fraction(v["Sr"])-Fraction(v["S"]))
                    v["prior_hn"]=float(last["advance_hn"][i])
                    v["prior_hn_times_phi_A"]=float(P["phi"]*P["A_m2"]*v["prior_hn"])
                    v["prior_Sn_exact"]=v["prior_hn_times_phi_A"]==v["S"]
                    details.append({"node":i,"values":v,"hex":{n:a.hex() for n,a in v.items() if type(a) is float}})
            result["failures"][label]={"step":k,"negative_nodes":neg,"minima":{n:float(vals[n].min()) for n in neg},"details":details,"traceback":error}
    a,b=row("live",1),row("no_sediment",1)
    result["first_control_exact"]=all(a["state"][key]==b["state"][key] for key in ("q","hl")) and all(a[key]==b[key] for key in ("raw_fs_m3","raw_p","factor"))
    with cap("live",121) as a,cap("observed",121) as b:
        result["observed_exact"]=row("live",121)==row("observed",121) and set(a.files)==set(b.files) and all(np.array_equal(a[k],b[k]) for k in a.files)
    result["status"]="diagnostic_complete";arc.save(dest,result)
    print(json.dumps({k:v for k,v in result.items() if k!="prefix"}),flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
