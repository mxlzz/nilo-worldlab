"""M3: isolated finite-volume vertical conduction and conservative interval adaptation."""
import json,hashlib,pathlib,sys,time,traceback,resource
import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve
TR=273.15;RHO=2500.;CP=800.;K=2.;W=10.;DT=100.;N=64;STEPS=40
def req(ok,msg):
    if not ok:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n")
def cell(a,b,T,material="solid"):
    v=(b-a)/N;m=RHO*v
    return dict(lo=a,hi=b,material=material,m=m,w=W*v,U=m*CP*(T-TR))
def T(c):return TR+c["U"]/(c["m"]*CP)
def stocks(s):return np.array([sum((c["hi"]-c["lo"])/N for c in s["cells"]),sum(c["m"] for c in s["cells"]),sum(c["w"] for c in s["cells"]),sum(c["U"] for c in s["cells"])])
def validate(s):
    req(set(s)=={"step","cells"} and type(s["step"]) is int and 0<=s["step"]<=STEPS and bool(s["cells"]),"schema")
    end=0
    for c in s["cells"]:
        a,b=c["lo"],c["hi"];d=b-a
        req(set(c)=={"lo","hi","material","m","w","U"} and type(a) is type(b) is int and 0<=a<b<=N and a>=end and d in (1,2,4,8,16,32,64) and a%d==0,"interval overlap/alignment")
        req(c["material"]=="solid" and all(np.isfinite(c[n]) for n in ("m","w","U")) and c["m"]==RHO*d/N and c["w"]==W*d/N and 290-1e-10<=T(c)<=310+1e-10,"stock bounds");end=b
    return s
def initial(n,uniform=False):
    return validate({"step":0,"cells":[cell(i,i+N//n,300. if uniform else (310. if i<32 else 290.)) for i in range(0,N,N//n)]})
def split(c):
    a,b=c["lo"],c["hi"];req(b-a>1,"minimum cell")
    mid=(a+b)//2
    return [dict(c,lo=l,hi=r,m=c["m"]/2,w=c["w"]/2,U=c["U"]/2) for l,r in ((a,mid),(mid,b))]
def merge(a,b):
    d=a["hi"]-a["lo"]
    req(a["hi"]==b["lo"] and b["hi"]-b["lo"]==d and a["lo"]%(2*d)==0 and a["material"]==b["material"],"not siblings")
    req(all(a[k]==b[k] for k in ("m","w","U")),"loss of subcell state")
    return dict(a,hi=b["hi"],m=a["m"]+b["m"],w=a["w"]+b["w"],U=a["U"]+b["U"])
def adapt(s):
    c=s["cells"];mark=set()
    for i,(a,b) in enumerate(zip(c,c[1:])):
        if a["hi"]==b["lo"] and abs(T(a)-T(b))>1:
            mark.update((i,i+1))
    out=[];count=0
    for i,a in enumerate(c):
        if i in mark and a["hi"]-a["lo"]>1:out.extend(split(a));count+=1
        else:out.append(dict(a))
    z=validate(dict(s,cells=out));req(np.allclose(stocks(s),stocks(z),rtol=1e-12,atol=0),"split balance")
    return z,count
def coarsen(s):
    c=s["cells"];out=[];i=0;count=0
    while i<len(c):
        if i+1<len(c):
            try:
                a=merge(c[i],c[i+1])
                neighbors=[]
                if i>0 and c[i-1]["hi"]==a["lo"]:neighbors.append(c[i-1])
                if i+2<len(c) and a["hi"]==c[i+2]["lo"]:neighbors.append(c[i+2])
                req(all(abs(T(x)-T(a))<=.25 for x in neighbors),"external gradient")
            except ValueError:pass
            else:out.append(a);i+=2;count+=1;continue
        out.append(dict(c[i]));i+=1
    z=validate(dict(s,cells=out));req(np.allclose(stocks(s),stocks(z),rtol=1e-12,atol=0),"merge balance")
    return z,count
def projection(s):
    v=np.full(N,np.nan)
    for c in s["cells"]:v[c["lo"]:c["hi"]]=T(c)
    return v
def observe(s):
    d=digest(s);a=projection(s);a[:]=0.;req(digest(s)==d,"observer mutation")
def advance(s,adaptive,obs=False):
    validate(s);orig=stocks(s)
    if obs:observe(s)
    z,ns=adapt(s) if adaptive else (s,0);c=z["cells"]
    C=np.array([a["m"]*CP for a in c]);theta=np.array([a["U"]/(a["m"]*CP) for a in c]);cent=np.array([(a["lo"]+a["hi"])/(2*N) for a in c])
    G=np.array([K/(cent[i+1]-cent[i]) if a["hi"]==b["lo"] else 0. for i,(a,b) in enumerate(zip(c,c[1:]))])
    diag=C.copy()
    if len(G):diag[:-1]+=DT*G;diag[1:]+=DT*G
    mat=diags([-DT*G,diag,-DT*G],[-1,0,1],format="csc") if len(c)>1 else diags(diag,0,format="csc")
    u=spsolve(mat,C*theta);flux=DT*G*(u[:-1]-u[1:]);d=np.zeros(len(c));d[:-1]-=flux;d[1:]+=flux
    U=C*u;res=float(np.max(np.abs(U-C*theta-d)))
    req(res<=1e-6,"local energy")
    z=validate({"step":s["step"]+1,"cells":[dict(a,U=float(v)) for a,v in zip(c,U)]})
    z,nm=coarsen(z) if adaptive else (z,0)
    err=np.abs(stocks(z)-orig)/orig
    req(np.all(err[:3]<=1e-12) and err[3]<=1e-10,"global conservation")
    if obs:observe(z)
    return z,{"step":z["step"],"split":ns,"merge":nm,"cells":len(z["cells"]),"local_J":res,"stock_relative":err.tolist(),"digest":digest(z),"T":projection(z).tolist()}
def trajectory(s,adaptive,obs=False):
    rows=[];states=[s]
    while s["step"]<STEPS:
        s,r=advance(s,adaptive,obs);rows.append(r);states.append(s)
    return rows,states
def reject(fn):
    try:fn()
    except ValueError:return True
    return False
def small_controls():
    u=initial(8,True);a=u["cells"][0];x,y=split(a)
    roundtrip=merge(x,y)==a
    v,sp=adapt(u);w,mg=coarsen(v);zz,row=advance(u,True)
    # Two distinct subcell temperature distributions, same parent inventory, distinct future.
    base=initial(8,True);i=3
    hot,cold=cell(24,28,310.),cell(28,32,290.)
    cold2,hot2=cell(24,28,290.),cell(28,32,310.)
    a={"step":0,"cells":base["cells"][:i]+[hot,cold]+base["cells"][i+1:]}
    b={"step":0,"cells":base["cells"][:i]+[cold2,hot2]+base["cells"][i+1:]}
    aa,ar=advance(a,False);bb,br=advance(b,False)
    hist=float(np.max(np.abs(projection(aa)-projection(bb))))
    gap={"step":0,"cells":[cell(0,8,310.),cell(16,24,290.)]}
    gn,gr=advance(gap,False)
    gdelta=max(abs(T(c)-T(d)) for c,d in zip(gap["cells"],gn["cells"]))
    gates={"uniform_roundtrip":roundtrip,"uniform_no_activation":sp==0,"uniform_coarsening":mg>0 and len(w["cells"])<8,"uniform_solution":max(abs(T(c)-300.) for c in zz["cells"])<=1e-10,
    "history_same_stocks":bool(np.array_equal(stocks(a),stocks(b))),"history_merge_rejected":reject(lambda:merge(hot,cold)) and reject(lambda:merge(cold2,hot2)),"history_future_distinct":hist>1.,
    "gap_no_flux":gdelta<=1e-10,"gap_merge_rejected":reject(lambda:merge(*gap["cells"])),"duplicate_rejected":reject(lambda:validate(dict(u,cells=[u["cells"][0]]+u["cells"]))),"invalid_stock_rejected":reject(lambda:validate(dict(u,cells=[dict(u["cells"][0],m=-1.)]+u["cells"][1:])))}
    return {"gates":gates,"uniform_cells_before":8,"uniform_cells_after_exact_merge":len(w["cells"]),"uniform_after_step":len(zz["cells"]),"history_future_max_K":hist,"gap_max_change_K":gdelta,"history_states":[a,b,aa,bb],"gap_states":[gap,gn]}
def produce(out):
    out.mkdir();start=time.perf_counter();r={"experiment":"E8.3-M3","cases":{},"gates":{}}
    try:
        cases={}
        for name,n,ad,ob in (("fine",64,False,False),("coarse",8,False,False),("adaptive",8,True,False),("observed",8,True,True)):
            t=time.perf_counter();rows,states=trajectory(initial(n),ad,ob);cases[name]=(rows,states)
            write(out/(name+".json"),{"rows":rows,"states":states})
            st=np.array([stocks(s) for s in states]);drift=np.max(np.abs(st-st[0])/st[0],axis=0)
            r["cases"][name]={"wall_s":time.perf_counter()-t,"final_cells":len(states[-1]["cells"]),"max_cells":max(x["cells"] for x in rows),"mean_cells":float(np.mean([x["cells"] for x in rows])),"splits":sum(x["split"] for x in rows),"merges":sum(x["merge"] for x in rows),"max_local_J":max(x["local_J"] for x in rows),"cumulative_stock_relative":drift.tolist()}
            r["gates"][name+"_cumulative_balance"]=bool(np.all(drift[:3]<=1e-12) and drift[3]<=1e-10)
        fine=np.array([x["T"] for x in cases["fine"][0]])
        for name in ("coarse","adaptive"):
            e=np.mean(np.abs(np.array([x["T"] for x in cases[name][0]])-fine),axis=1)
            r["cases"][name].update(max_MAE_K=float(e.max()),final_MAE_K=float(e[-1]))
        a=r["cases"]["adaptive"];r["gates"].update(activation=a["max_cells"]>8,localized=a["mean_cells"]<64,accuracy=a["max_MAE_K"]<=2 and a["final_MAE_K"]<=.5,observation_exact=cases["adaptive"]==cases["observed"])
        ctl=small_controls();write(out/"controls.json",ctl);r["controls"]={k:v for k,v in ctl.items() if not k.endswith("states")};r["gates"].update(ctl["gates"])
        ck=cases["adaptive"][1][20];write(out/"checkpoint.json",{"state":ck,"digest":digest(ck)})
        r["checkpoint_digest"]=digest(ck);r["status"]="passed_limited" if all(r["gates"].values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-start;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_E83M3_PRODUCER "+canon(r),flush=True);return int(r["status"]!="passed_limited")
def load(p):
    z=json.loads(p.read_text());req(z["digest"]==digest(z["state"]) and z["state"]["step"]==20,"checkpoint hash/epoch");return validate(z["state"])
def consume(inp,out):
    out.mkdir();s=load(inp);bad=json.loads(inp.read_text());bad["state"]["cells"][0]["U"]+=1.;write(out/"corrupt.json",bad)
    req(reject(lambda:load(out/"corrupt.json")),"corruption accepted")
    rows,states=trajectory(s,True);write(out/"suffix.json",{"rows":rows,"states":states});r={"status":"passed","corruption_rejected":True,"checkpoint_digest":digest(s),"steps":len(rows)};write(out/"result.json",r);print("WORLD_E83M3_CONSUMER "+canon(r),flush=True);return 0
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text());x=json.loads((prod/"adaptive.json").read_text());y=json.loads((cons/"suffix.json").read_text())
    exact=x["rows"][20:]==y["rows"] and x["states"][20:]==y["states"]
    req(a["status"]=="passed_limited" and b["status"]=="passed" and a["checkpoint_digest"]==b["checkpoint_digest"] and exact,"restart mismatch")
    r={"status":"passed_limited","restart_exact":exact,"producer":a,"consumer":b};write(out,r);print("WORLD_E83M3_JSON "+canon(r),flush=True);return 0
if __name__=="__main__":
    mode=sys.argv[1];paths=[pathlib.Path(x) for x in sys.argv[2:]]
    raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[mode](*paths))
