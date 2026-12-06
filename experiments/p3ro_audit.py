"""P3RO solver-independent audit; M gates unchanged and isolation checked."""
import pathlib,json,math,hashlib,sys
root=pathlib.Path(sys.argv[1]);prod=root/"producer";cons=root/"consumer";A=4.;W=2.;S=.1;NU=1e-6
def read(p):return json.loads(p.read_text())
def rows(p):
    for f in sorted(p.glob("rows-*.jsonl")):
        for line in f.read_text().splitlines():yield json.loads(line)
def sha(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(x,m):
    if not x:raise ValueError(m)
def ref(h,p,C,t,opened):
    if not opened or h==0.:return A*h,0.
    z=-math.log1p((p-1)*W*C*h**(p-1)*t/A)/(p-1)
    return A*h*math.exp(z),-A*h*math.expm1(z)
modes={}
for law,p,C in (("m",5/3,math.sqrt(S)/.03),("l",3.,9.81*S/(3*NU))):
    for name,h in (("sub",.5e-6),("micro",28.5e-6),("high",100e-6)):
        for dtname,dt in (("1",1.),("01",.1)):modes[f"{law}_{name}_{dtname}"]=(p,C,h,dt,True)
modes["dry"]=(3.,9.81*S/(3*NU),0.,1.,True);modes["closed"]=(3.,9.81*S/(3*NU),28.5e-6,1.,False)
def audit(mode):
    p,C,h,dt,opened=modes[mode];H0=A*h;old={"schema":"P3RO-v1","mode":mode,"step":0,"H":H0,"out":0.}
    eH=eO=local=glob=0.;count=0;lastq=0.;sample=[]
    Href,Oref=ref(h,p,C,120,opened)
    for k,r in enumerate(rows(prod/mode),1):
        n=r["state"];req(n["mode"]==mode and n["schema"]=="P3RO-v1" and n["step"]==r["step"]==k and r["before"]==sha(old) and r["owner"]==sha(n),"chain")
        q=r["q_out_m3_s"];f=r["flux_m3"];hn=r["native_h"]
        req(all(math.isfinite(x) and x>=0 for x in (q,f,hn,n["H"],n["out"])),"bounds")
        req(f==q*dt and f<=old["H"] and q==r["halo_inflow"][1] and all(x==0 for j,x in enumerate(r["halo_inflow"]) if j!=1),"ledger flux")
        req(n["H"]==old["H"]-f and n["out"]==old["out"]+f,"owner")
        loc=abs(A*hn-n["H"]);gg=abs(n["H"]+n["out"]-H0);local=max(local,loc);glob=max(glob,gg)
        req(loc<=1e-12 and gg<=1e-10 and abs(loc-r["native_residual_m3"])<=1e-18,"residual")
        req(r["isolation"] is True and r["native_depth"][4]==hn and all(x==0 for j,x in enumerate(r["native_depth"]) if j!=4),"isolation/halo")
        roots=r["root"];req(len(roots)==1,"root count");rt=roots[0];aa,w,cc,pp,ee=rt["args"]
        rootres=abs(A*(hn-cc+aa*hn**pp-ee))
        req(rt["tol"]==1e-14 and rt["root"]==hn and rt["x0"]==cc==old["H"]/A and aa==r["alpha"] and w==1. and pp==p and ee==0. and rt["residual_m3"]<=1e-12 and rootres<=1e-12 and abs(rootres-rt["residual_m3"])<=1e-18,"root residual")
        law=W*C*hn**p if opened else 0.
        req(abs(q-law)<=max(1e-18,1e-10*q),"constitutive")
        if opened:
            pairs=[(i,x) for i,x in zip(r["receiver"],r["proportion"]) if x!=0]
            req(pairs==[(1,1.)] and abs(r["grad_width_sum"]-W*math.sqrt(S))<=1e-12 and abs(r["alpha"]-dt*W*C/A)<=1e-10*max(1.,abs(r["alpha"])),"routing")
        else:req(r["alpha"]==r["grad_width_sum"]==q==0.,"closed")
        if k%round(1/dt)==0:
            t=k//round(1/dt);rh,ro=ref(h,p,C,t,opened)
            eH=max(eH,abs(n["H"]-rh));eO=max(eO,abs(n["out"]-ro))
            if t in (1,10,60,120):sample.append({"t_s":t,"H":n["H"],"O":n["out"],"H_ref":rh,"O_ref":ro})
        count+=1;lastq=q;old=n
    rr=read(prod/mode/"result.json");req(count==round(120/dt) and rr["state"]==old and rr["owner"]==sha(old),"length/final")
    ga=(eH<=.02*H0 and eO<=.02*Oref+1e-16 and old["out"]>0.) if h and opened else old["H"]==H0 and old["out"]==0. and lastq==0.
    return {"steps":count,"H":old["H"],"O":old["out"],"H_ref":Href,"O_ref":Oref,"max_H_error_m3":eH,"max_O_error_m3":eO,"O_relative_max":eO/Oref if Oref else None,"max_native_residual_m3":local,"max_global_m3":glob,"analytic_gate":ga,"samples":sample}
r={"status":"instrument_or_audit_failure","cases":{}}
try:
    for mode in modes:r["cases"][mode]=audit(mode)
    c=r["cases"];fine=list(rows(prod/"l_micro_01"));obs=list(rows(prod/"observed"));suf=list(rows(cons/"suffix"));cp=read(prod/"checkpoint.json");ps=read(prod/"summary.json");cs=read(cons/"summary.json")
    r["integrity"]={"producer":ps["status"]=="producer_complete","budget":sum(x["steps"] for x in c.values())+len(obs)+len(suf)==8770,"checkpoint":cp["state"]==fine[599]["state"] and cp["sha256"]==fine[599]["owner"],"observation":len(obs)==10 and obs==fine[600:610],"restart":len(suf)==600 and suf==fine[600:] and read(cons/"suffix/result.json")["owner"]==fine[-1]["owner"],"corruption":cs["rejected"]==["hash","epoch","schema","stock"],"dry_closed":c["dry"]["analytic_gate"] and c["closed"]["analytic_gate"]}
    pf=read(prod/"preflight.json");a,b,z=pf["calls"]
    def iso(x):
        return x["private_distinct"] and x["canonical_intact"] and x["scipy_intact"] and x["private_tolerance"]==1e-14 and x["source_blob"]=="e81230cd19e800aac8e3983c711343c37d673859" and x["scipy_blob"]=="e05c6cd033fda83db120f5db1bbc24c777f3949f" and x["private_class"]!=x["canonical_class"]
    def pre_res(x):
        v=x["snapshot"];return abs(A*v["native_h"]-(v["state_before"]["H"]-v["q_out_m3_s"]))
    r["integrity"]["isolation"]=all(iso(x) for x in (pf["isolation"],ps["isolation"],ps["isolation_final"],cs["isolation"],cs["isolation_final"]))
    r["integrity"]["preflight"]=a==z and a["error"]=="ValueError('native continuity/constitutive')" and b["error"] is None and pre_res(a)>1e-12 and pre_res(b)<=1e-12 and abs(b["snapshot"]["native_h"]-2.8360988406988383e-5)<=1e-14 and all(x["owner_unchanged"] for x in (a,b,z)) and all(abs(pre_res(x)-x["snapshot"]["native_residual_m3"])<=1e-18 for x in (a,b,z))
    r["integrity"]["no_rejections"]=not any(root.rglob("rejected.json"))
    r["accuracy"]={k:v["analytic_gate"] for k,v in c.items()}
    r["discrimination"]={"reference_ratio":c["m_micro_1"]["O_ref"]>10*c["l_micro_1"]["O_ref"],"observed_ratio_dt1":c["m_micro_1"]["O"]>10*c["l_micro_1"]["O"],"observed_ratio_dt01":c["m_micro_01"]["O"]>10*c["l_micro_01"]["O"],"subcutoff":all(c[k]["O"]>0 and c[k]["analytic_gate"] for k in ("l_sub_1","l_sub_01"))}
    ok=all(r["integrity"].values());good=all(r["accuracy"].values()) and all(r["discrimination"].values())
    r["status"]="passed_limited" if ok and good else "negative_accuracy" if ok else "integrity_failure"
except Exception as e:r["error"]=repr(e)
(root/"audit.json").write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
print(json.dumps(r));sys.exit(r["status"] not in ("passed_limited","negative_accuracy"))
