"""SR09A-P: 2 legacy advances only; zero candidate advances."""
import copy,hashlib,json,math,pathlib,subprocess,sys,time,traceback,resource
import numpy as np
import wl_sr09a_stratified as s
BASE="118d15669bc16f66bb3d22ea582103843c5a6b5e"
REF=pathlib.Path("evidence/P3/P3RF/producer/active/rows-001.json")
PROTOCOL=pathlib.Path("research/P2/WL_SR_09A_PROTOCOLO.md")
def req(x,m):
    if not bool(x):raise ValueError(m)
def blob(p):return subprocess.check_output(["git","hash-object",str(p)],text=True).strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n")
def chk(p,h):req(blob(p)==h,"blob "+str(p))
def static_ref(seed):
    n=17;state=seed
    for _ in range(3):state=(1664525*state+1013904223)&0xffffffff
    a=2*math.pi*state/2**32;state=(1664525*state+1013904223)&0xffffffff;b=2*math.pi*state/2**32
    z=[];B=[];upper=[];T=[];V=[];U=[];S=[]
    for j in range(1,16):
        for i in range(1,16):
            x,y=i*2,j*2
            zz=1+.025*y+.003*x+.04*math.cos(2*math.pi*x/32+a)*math.cos(2*math.pi*y/32+b)
            bb=.48+.18*math.cos(2*math.pi*x/16+a)*math.cos(2*math.pi*y/16+b)
            z.append(zz);B.append(bb);upper.append(zz-bb);T.append(295+5*math.cos(2*math.pi*x/32+b)*math.cos(2*math.pi*y/32+a));V.append(2.4*zz);U.append(1.6*(zz-bb));S.append(.999*1.6*bb)
    return {"phases":[a,b],"z":[min(z),max(z)],"B":[min(B),max(B)],"upper":[min(upper),max(upper)],"T":[min(T),max(T)],"V":math.fsum(V),"U":math.fsum(U),"S":math.fsum(S),"H":36.}
def envelope(st):
    return {"state":st,"owner":s.digest(st),"params":copy.deepcopy(s.PARAMS),"params_sha256":s.digest(s.PARAMS),"epoch":st["epoch"]}
def validate_envelope(o):
    req(set(o)=={"state","owner","params","params_sha256","epoch"},"envelope fields")
    req(o["params"]==s.PARAMS and o["params_sha256"]==s.digest(s.PARAMS),"params identity")
    req(o["owner"]==s.digest(o["state"]) and o["epoch"]==0,"owner/epoch")
    s.validate(o["state"],0)
def main(mode,out):
    out.mkdir(parents=True,exist_ok=True);start=time.monotonic();r={"mode":mode,"attempts":0,"candidate_advances":0,"checks":{},"status":"failed"};checks=r["checks"]
    try:
        chk("experiments/p3rf_live_stratified.py","f4f05599c8d04ea94bfc6f65201a141111640ca0")
        chk(REF,"70b87abbeeed1cacb48599347e9776ecc5d1b508")
        chk(PROTOCOL,"bab43637be7ab367fbebc423799850c06de241f1")
        refsha=sha(REF);r["reference_sha256"]=refsha
        RBD=s.load_provider(out);checks["source"]=True
        if mode=="F":
            archived=json.loads(REF.read_text());st=s.initial();req(s.digest(st)==archived[0]["before"],"legacy initial")
            for k in (1,2):
                r["attempts"]+=1;write(out/"attempts.json",{"attempts":r["attempts"],"candidate_advances":0})
                st,row=s.advance(st,RBD)
                write(out/f"row{k}.json",row)
                req(row==archived[k-1],"legacy exact row "+str(k));checks[f"legacy_row{k}"]=True
        else:
            seed=int(mode);s.configure_s(seed)
            st=s.initial();st2=s.initial();req(st==st2 and s.digest(st)==s.digest(st2),"initial reproducibility")
            Mu,Ms,U,S,H,E,q,hl,T,bal=s.validate(st,0);c=s.C
            checks["initial"]=True;req(s.N==289 and c.sum()==225 and s.GA.sum()==420 and s.ACT.sum()==421,"topology");checks["topology"]=True
            rg=lambda v:[float(v[c].min()),float(v[c].max())]
            actual={"phases":s.PARAMS["phases"],"z":rg(s.Z0),"B":rg(s.B),"upper":rg(Mu.sum(axis=1)/2.4),"T":rg(T),"V":float((Mu+Ms).sum()),"U":float(U.sum()),"S":float(S.sum()),"H":float(H.sum())}
            ref=static_ref(seed);r["actual"]=actual;r["reference"]=ref
            for name,v in ref.items():
                req(np.max(np.abs(np.asarray(actual[name])-v))<=(1e-14 if name=="phases" else 1e-12 if isinstance(v,list) else 1e-9),"static "+name)
            checks["static_reference"]=True
            js=[x for x in json.loads((out.parent/"js-screen.json").read_text()) if not x["old"] and x["seed"]==seed]
            req(len(js)==1,"JS reference identity")
            for name,v in actual.items():
                jname="solid" if name=="V" else name
                req(np.max(np.abs(np.asarray(v)-js[0][jname]))<=(1e-14 if name=="phases" else 1e-12 if isinstance(v,list) else 1e-9),"JS comparison "+name)
            checks["js_reference"]=True
            v=s.projection(st);req(np.array_equal(v["V_class"].values,Mu+Ms) and np.array_equal(v["W"].values,U+S),"projection")
            req(np.max(np.abs(s.old.zphys(v)-s.z(Mu,Ms)))<=1e-12,"projection geometry")
            s.observe(st);checks["projection"]=True
            m=s.old.Model(v,RBD)
            req(m.of._theta==.8 and np.array_equal(m.q,q) and np.array_equal(m.of._h_links,hl),"hydraulic initial")
            req(np.array_equal(m.h,np.where(c,H/s.A,s.FILM)),"surface initial")
            req(np.array_equal(m.t,s.TAIL) and np.array_equal(m.hd,s.HEAD),"surface topology")
            # Compare actual constructor state without calling flow.
            req(m.of._alpha==.7 and np.all(np.asarray(m.of._mannings_n)==.03) and m.of._h_init==s.FILM,"native configuration")
            req(np.max(np.abs(m.g.at_node["topographic__elevation"]-s.z(Mu,Ms)))<=1e-12,"initial geometry")
            r["native_parameters"]={"theta":float(m.of._theta),"alpha":float(m.of._alpha),"mannings_n":np.asarray(m.of._mannings_n).tolist(),"h_init":float(m.of._h_init)}
            checks["constructor"]=True
            req(s.rain_total("active",30)==s.rain_total("active",60) and abs(s.rain_total("active",60)-.054)<=1e-12 and s.rain_total("no_rain",60)==0,"forcing")
            checks["forcing"]=True
            o=envelope(st);validate_envelope(o);rejected=[]
            for kind in ("hash","epoch","schema","seed","duplicate","stock"):
                bad=copy.deepcopy(o)
                if kind=="hash":bad["owner"]="0"*64
                elif kind=="epoch":bad["state"]["epoch"]=1
                elif kind=="schema":bad["state"]["schema"]="wrong"
                elif kind=="seed":bad["params"]["seed"]=0;bad["params_sha256"]=s.digest(bad["params"])
                elif kind=="duplicate":bad["state"]["W"]=bad["state"]["U"]
                else:bad["state"]["S"][int(np.flatnonzero(c)[0])]=-1.
                if kind!="hash":bad["owner"]=s.digest(bad["state"])
                try:validate_envelope(bad)
                except ValueError:rejected.append(kind)
                else:raise ValueError("accepted "+kind)
            checks["corruptions"]=len(rejected)==6;r["rejected"]=rejected;write(out/"initial.json",o)
        req(sha(REF)==refsha,"reference changed");checks["reference_rehash"]=True
        r["status"]="passed"
    except Exception as e:r["error"]=repr(e);(out/"error.log").write_text(traceback.format_exc())
    r.update(wall_s=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss);write(out/"result.json",r);print(json.dumps(r,indent=2),flush=True)
    return int(r["status"]!="passed")
if __name__=="__main__":
    req(sys.argv[1] in ("26061203","26061204"),"static recovery only; legacy advances prohibited")
    raise SystemExit(main(sys.argv[1],pathlib.Path(sys.argv[2])))
