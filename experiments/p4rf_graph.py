"""P4RF: isolated graph mixing, dry-air parcel budget, no surface evolution."""
import hashlib,json,math,pathlib,resource,sys,time,traceback,zipfile,copy
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import laplacian
import p4ra_moisture as a
from p3_water import req
VERSION="P4RF-v1"
def write(p,r):a.write(p,r)
def read(p):return json.loads(p.read_text())
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def fields(D,v,U):
    req(len(D)>0 and D.shape==v.shape==U.shape and all(np.isfinite(x).all() for x in (D,v,U)),"shape/finite")
    req(np.all(D>0) and np.all(v>=0) and np.all(U>0),"stocks")
    T=a.TR+(U-v*a.L)/(D*a.CPD+v*a.CPV);q=v/(D+v)
    req(np.all((T>a.TR)&(T<373.15)),"temperature")
    req(all(float(x)<=a.qsat(float(t))+1e-12 for x,t in zip(q,T)),"supersaturation")
    return T,q
def mix(D,v,U,edges):
    D,v,U=map(lambda x:np.asarray(x,dtype=float),(D,v,U));fields(D,v,U);N=len(D)
    ee=[]
    for i,j,F in edges:
        req(type(i) is int and type(j) is int and 0<=i<N and 0<=j<N and i!=j and math.isfinite(F) and F>=0,"edge")
        ee.append((min(i,j),max(i,j),float(F)))
    ee.sort();req(len({(i,j) for i,j,_ in ee})==len(ee),"duplicate")
    budget=[[] for _ in D];dv=[[] for _ in D];du=[[] for _ in D];flux=[]
    for i,j,F in ee:
        budget[i].append(F);budget[j].append(F)
        w=F*(float(v[i]/D[i])-float(v[j]/D[j]));e=F*(float(U[i]/D[i])-float(U[j]/D[j]))
        dv[i].append(-w);dv[j].append(w);du[i].append(-e);du[j].append(e);flux.append([i,j,w,e])
    req(all(math.fsum(b)<=float(d) for b,d in zip(budget,D)),"gross donor budget")
    dv=np.array([math.fsum(x) for x in dv]);du=np.array([math.fsum(x) for x in du])
    vn=v+dv;Un=U+du;fields(D,vn,Un)
    req(abs(math.fsum(vn)-math.fsum(v))<=1e-10 and abs(math.fsum(Un)-math.fsum(U))<=.001,"global mix budget")
    req(np.max(np.abs(vn-v-dv))<=1e-12 and np.max(np.abs(Un-U-du))<=1e-8,"local incidence")
    # Independent sparse matrix application to intensive concentrations.
    I=[];J=[];F=[]
    for i,j,w in ee:I.extend([i,j]);J.extend([j,i]);F.extend([w,w])
    L=laplacian(coo_matrix((F,(I,J)),shape=(N,N)).tocsr())
    mv=float(np.max(np.abs(vn-(v-L@(v/D)))));me=float(np.max(np.abs(Un-(U-L@(U/D)))))
    req(mv<=1e-12 and me<=1e-8,"sparse reference")
    return vn,Un,flux,{"sparse_water_kg":mv,"sparse_enthalpy_J":me}
def archive():
    p=pathlib.Path("evidence/P4/P4RD");z=p/"p4rd-mixing.zip";m=read(p/"archive_manifest.json")
    sha=lambda b:hashlib.sha256(b).hexdigest()
    req(z.stat().st_size==810139==m["zip_bytes"] and sha(z.read_bytes())=="cc3d6b62e4b4b358ca554fda04144ed204b3117a1384dd944d7908022b29a93b"==m["zip_sha256"],"archive")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==21 and set(names)==set(m["members"]),"members")
        for n,x in m["members"].items():
            raw=f.read(n);req(len(raw)==x["bytes"] and sha(raw)==x["sha256"],"member")
        r=json.loads(f.read("p4rd-comparison.json"));req(r==read(p/"readback.json") and r["status"]=="passed_limited" and r["restart_exact"] and all(r["producer"]["gates"].values()) and read(p/"supplemental_audit.json")["status"]=="passed","parent report")
        t=json.loads(f.read("p4rd-producer/finite/trajectory.json"))
    mw=me=0.
    for s,n,row in zip(t["states"],t["states"][1:],t["rows"]):
        v=[x+y for x,y in zip(s["vapor_kg"],row["accepted_kg"])]
        U=[x+y+z for x,y,z in zip(s["air_enthalpy_J"],row["mass_enthalpy_J"],row["sensible_J"])]
        vn,Un,_,_=mix(s["dry_air_kg"],v,U,[(0,1,.006)])
        mw=max(mw,float(np.max(np.abs(vn-n["vapor_kg"]))));me=max(me,float(np.max(np.abs(Un-n["air_enthalpy_J"]))))
    return {"evaluations":len(t["rows"]),"max_water_kg":mw,"max_enthalpy_J":me,"passed":len(t["rows"])==600 and mw<=1e-12 and me<=1e-8}
def fixtures():
    D=[.6,.9];v=[.001,.003];U=[a.hair(d,m,T) for d,m,T in zip(D,v,[295.,300.])]
    x,y,fl,_=mix(D,v,U,[(0,1,.006)]);xx,yy,_,_=mix(D,v,U,[(1,0,.006)])
    w=.006*(v[0]/D[0]-v[1]/D[1]);h=.006*(U[0]/D[0]-U[1]/D[1])
    g={"analytic":bool(np.max(np.abs(x-[v[0]-w,v[1]+w]))<=1e-12 and np.max(np.abs(y-[U[0]-h,U[1]+h]))<=1e-8),"orientation":np.array_equal(x,xx) and np.array_equal(y,yy)}
    tests=[("gross", [.6,.9,.9],[.001,.003,.002],[(0,1,.4),(0,2,.4)],"gross donor budget"),("negative",D,v,[(0,1,-.1)],"edge"),("duplicate",D,v,[(0,1,.006),(1,0,.006)],"duplicate"),("loop",D,v,[(0,0,.006)],"edge"),("dry_mass",[0.,.9],v,[(0,1,.006)],"stocks"),("supersaturated",D,[.5,.003],[(0,1,.006)],"supersaturation")]
    for n,d,m,e,reason in tests:
        H=[a.hair(z,w,295.) for z,w in zip(d,m)]
        try:mix(d,m,H,e)
        except ValueError as ex:g["reject_"+n]=str(ex)==reason
        else:g["reject_"+n]=False
    return {k:bool(v) for k,v in g.items()}
def initial(case):
    D=[.6 if (i//15+i%15)%2==0 else .9 for i in range(225)];v=[0.]*225;T=[295.]*225
    if case=="uniform":v=[.001*d for d in D]
    else:v[7*15+3]=.003;T[7*15+3]=300.
    edges=[]
    for i in range(225):
        if i%15<14 and not(case=="cut" and i%15==6):edges.append([i,i+1,.006])
        if i//15<14:edges.append([i,i+15,.006])
    return {"version":VERSION,"epoch":0,"case":case,"D":D,"v":v,"U":[a.hair(d,m,t) for d,m,t in zip(D,v,T)],"edges":edges}
def validate(s):
    req(set(s)==set(initial("connected")) and s["version"]==VERSION and s["case"] in ("connected","cut","uniform") and type(s["epoch"]) is int and 0<=s["epoch"]<=60,"identity")
    ref=initial(s["case"]);req(s["D"]==ref["D"] and s["edges"]==ref["edges"],"geometry")
    fields(*[np.array(s[n]) for n in ("D","v","U")])
def observe(s):
    h=digest(s);fields(*[np.array(s[n]) for n in ("D","v","U")]);req(h==digest(s),"observe")
def run(s,out,last=60,observed=False):
    out.mkdir();t=time.monotonic();cpu=time.process_time();states=[copy.deepcopy(s)];rows=[];r={"status":"running","attempted_step":None};M=math.fsum(s["v"]);H=math.fsum(s["U"]);before=digest(s)
    try:
        validate(s)
        for step in range(s["epoch"]+1,last+1):
            r["attempted_step"]=step
            if observed:observe(s)
            v,U,flux,errs=mix(s["D"],s["v"],s["U"],s["edges"])
            v2,U2,f2,_=mix(s["D"],s["v"],s["U"],[(j,i,w) for i,j,w in reversed(s["edges"])])
            req(np.array_equal(v,v2) and np.array_equal(U,U2) and flux==f2,"order")
            n={**s,"epoch":step,"v":v.tolist(),"U":U.tolist()};validate(n)
            if observed:observe(n)
            mw=abs(math.fsum(v)-M);me=abs(math.fsum(U)-H);req(mw<=1e-10 and me<=.001,"trajectory budget")
            if n["case"]=="connected":req(all(x==0. for i,x in enumerate(v) if abs(i//15-7)+abs(i%15-3)>step),"local support")
            if n["case"]=="cut":req(all(x==0. for i,x in enumerate(v) if i%15>=7),"cut")
            row={"step":step,"owner":digest(n),"flux":flux,"water_residual_kg":mw,"enthalpy_residual_J":me,"right_vapor_kg":math.fsum(float(x) for i,x in enumerate(v) if i%15>=7),"peak_v_per_D":float(np.max(v/np.array(n["D"]))),**errs}
            states.append(n);rows.append(row);s=n
        r["status"]="passed"
    except ValueError as e:traceback.print_exc();r.update(status="guard_failure",error=str(e))
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    req(digest(states[0])==before,"source mutation")
    r.update(steps=len(rows),last_owner=digest(s),last_state=s,wall_s=time.monotonic()-t,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:r.update(last_right_kg=rows[-1]["right_vapor_kg"],last_peak=rows[-1]["peak_v_per_D"],max_water_residual_kg=max(x["water_residual_kg"] for x in rows),max_enthalpy_residual_J=max(x["enthalpy_residual_J"] for x in rows),max_sparse_water_kg=max(x["sparse_water_kg"] for x in rows),max_sparse_enthalpy_J=max(x["sparse_enthalpy_J"] for x in rows))
    write(out/"trajectory.json",{"states":states,"rows":rows});write(out/"result.json",r);return r,states,rows
def checkpoint(cp,s):
    cp.mkdir();write(cp/"checkpoint.json",{"version":VERSION,"epoch":30,"state":s,"digest":digest(s)})
def load(cp):
    m=read(cp/"checkpoint.json");req(set(m)=={"version","epoch","state","digest"} and m["version"]==VERSION and m["epoch"]==30,"checkpoint identity");s=m["state"]
    req(digest(s)==m["digest"] and s["epoch"]==30 and s["case"]=="connected","checkpoint state");validate(s);return s
def produce(out,cp):
    out.mkdir();t=time.monotonic();r={"experiment":"P4RF","gates":{},"cases":{}};g=r["gates"]
    try:
        r["reference"]=archive();g["reference"]=r["reference"]["passed"];r["fixtures"]=fixtures();g["fixtures"]=all(r["fixtures"].values());data={}
        for n,kind in (("connected","connected"),("cut","cut"),("uniform","uniform"),("observed","connected")):
            rr,st,rows=run(initial(kind),out/n,observed=n=="observed");r["cases"][n]=rr;data[n]=(st,rows)
        g["complete"]=all(x["steps"]==60 and x["status"]=="passed" for x in r["cases"].values())
        if g["complete"]:
            x=r["cases"]["connected"];z=r["cases"]["cut"];u0,u1=data["uniform"][0][0],data["uniform"][0][-1]
            g["locality"]=x["last_right_kg"]>1e-8 and z["last_right_kg"]==0 and .003/math.fsum(x["last_state"]["D"])<x["last_peak"]<.003/initial("connected")["D"][108]
            g["uniform"]=max(abs(a-b) for a,b in zip(u0["v"],u1["v"]))<=1e-12 and max(abs(a-b) for a,b in zip(u0["U"],u1["U"]))<=1e-8
            g["observed"]=data["connected"]==data["observed"]
            checkpoint(cp,data["connected"][0][30])
        r["status"]="passed_limited" if len(g)==6 and all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/"result.json",r);print("WORLD_P4RF_PRODUCER "+json.dumps({**r,"cases":{k:{n:v for n,v in x.items() if n!="last_state"} for k,x in r["cases"].items()}},sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir();s=load(cp);checks=[]
    for kind in ("stock","graph","epoch","version"):
        p=out/("bad-"+kind);p.mkdir();m=read(cp/"checkpoint.json")
        if kind=="stock":m["state"]["v"][0]+=.001
        elif kind=="graph":m["state"]["edges"][0][2]+=.001
        elif kind=="epoch":m["epoch"]=29
        else:m["version"]="wrong"
        write(p/"checkpoint.json",m)
        try:load(p)
        except ValueError:checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);r,_,_=run(s,out/"suffix");return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=read(prod/"result.json");b=read(cons/"suffix/result.json");x=read(prod/"connected/trajectory.json");y=read(cons/"suffix/trajectory.json")
    def phy(r):return {k:v for k,v in r.items() if k not in ("water_residual_kg","enthalpy_residual_J")}
    exact=x["states"][30:]==y["states"] and [phy(r) for r in x["rows"][30:]]==[phy(r) for r in y["rows"]] and a["cases"]["connected"]["last_owner"]==b["last_owner"]
    checks=read(cons/"corruptions.json");r={"producer":a,"consumer":b,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if a["status"]=="passed_limited" and b["status"]=="passed" and exact and checks==["stock","graph","epoch","version"] else "negative_or_inconclusive"}
    write(out,r)
    # Full report retained; compact log readback omits large arrays.
    compact=copy.deepcopy(r)
    for x in list(compact["producer"]["cases"].values())+[compact["consumer"]]:x.pop("last_state",None)
    print("WORLD_P4RF_JSON "+json.dumps(compact,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
