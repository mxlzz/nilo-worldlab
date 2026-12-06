"""Recompute P3RN scalar contract without importing either solver."""
import json,math,pathlib,sys
p=pathlib.Path(sys.argv[1]);d=json.loads((p/"result.json").read_text());c=d["cases"]
A=4.;W=2.;S=.1;P=5/3;C=math.sqrt(S)/.03
def all_rows():
    for name,case in c.items():
        for mode in ("default","tight"):
            yield name,mode,case[mode]
checks={};details={}
try:
    checks["sources"]=d["versions"]=={"landlab":"2.11.0","scipy":"1.18.1"} and d["blobs"]=={"landlab":"e81230cd19e800aac8e3983c711343c37d673859","scipy":"e05c6cd033fda83db120f5db1bbc24c777f3949f"}
    checks["eight_calls"]=set(c)=={"sub","micro","dry","closed"} and all("error" not in v for _,_,v in all_rows())
    for name,mode,r in all_rows():
        h=r["h0"];x=r["native_h"];q=r["q_out"];opened=r["opened"]
        alpha=W*C/A if opened else 0.
        continuity=abs(A*x-(A*h-q));root=abs(A*(x-h+alpha*x**P))
        law=W*C*x**P if opened else 0.
        routing=([(i,v) for i,v in zip(r["receiver"],r["proportion"]) if v!=0]==[(1,1.)] and abs(r["grad_width_sum"]-W*math.sqrt(S))<=1e-12 and abs(r["alpha"]-alpha)<=1e-12) if opened else r["grad_width_sum"]==r["alpha"]==q==0.
        calls=r["calls"]
        scope=(not calls) if mode=="default" else len(calls)==1 and calls[0]["x0"]==h and calls[0]["args"]==r["root_args"] and calls[0]["root"]==x and calls[0]["tol"]==1e-14
        details[name+"_"+mode]={"continuity":continuity,"root":root,"constitutive":abs(q-law),"reference_depth_error":abs(x-c[name]["reference"]["h"])}
        checks[name+"_"+mode+"_contract"]=all(math.isfinite(v) and v>=0 for v in (h,x,q,r["H_after"])) and q<=A*h and abs(q-law)<=max(1e-18,1e-10*q) and abs(continuity-r["continuity_residual"])<=1e-18 and abs(root-r["root_residual"])<=1e-18 and abs(continuity-root)<=1e-18 and r["core"]==[4] and r["area"]==[A] and r["depth"][4]==x and all(v==0 for i,v in enumerate(r["depth"]) if i!=4) and r["inflow"][1]==q and all(v==0 for i,v in enumerate(r["inflow"]) if i!=1) and routing and r["symbol_before"] and r["symbol_restored"] and scope
    a=c["sub"]["default"];b=c["micro"]["default"]
    checks["sub_control"]=a["continuity_residual"]<=1e-12 and abs(a["native_h"]-4.998341018782053e-7)<=1e-18 and abs(a["q_out"]-6.636695307538421e-10)<=1e-20
    checks["micro_reproduces"]=b["continuity_residual"]>1e-12 and abs(b["continuity_residual"]-3.190405107365718e-11)<=1e-14 and abs(b["native_h"]-c["micro"]["reference"]["direct_default"])<=1e-18
    checks["reference"]=all(v["reference"]["residual"]<=1e-12 for v in c.values())
    checks["tight_recovery"]=all(c[k]["tight"]["continuity_residual"]<=1e-12 and abs(c[k]["tight"]["native_h"]-c[k]["reference"]["h"])<=1e-14 for k in ("sub","micro"))
    checks["dry_closed"]=all(r["native_h"]==r["h0"] and r["q_out"]==r["continuity_residual"]==0. for k,m,r in all_rows() if k in ("dry","closed"))
except Exception as e:checks["audit_exception"]=False;details["error"]=repr(e)
status="confirmed_limited" if all(checks.values()) else "negative_or_instrument_failure"
r={"status":status,"checks":checks,"details":details}
(p/"audit.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print(json.dumps(r));sys.exit(status!="confirmed_limited")
