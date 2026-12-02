"""M8B: exclusive thermal authority transfer; nominal lateral FV, no G/BPM."""
import copy,hashlib,json,pathlib,sys,time,resource,traceback,zipfile
import numpy as np
from scipy.sparse import coo_matrix,diags
from scipy.sparse.linalg import spsolve
import e83_m3_adapt as m
P=pathlib.Path("evidence/E8")
req=m.req
def sha(b):return hashlib.sha256(b).hexdigest()
def archive(folder,name,expected,n,report):
    p=P/folder;z=p/name;manifest=json.loads((p/"archive_manifest.json").read_text())
    req(z.stat().st_size==manifest["zip_bytes"] and sha(z.read_bytes())==manifest["zip_sha256"]==expected,"archive SHA")
    with zipfile.ZipFile(z) as f:
        names=[i.filename for i in f.infolist() if not i.is_dir()]
        req(f.testzip() is None and len(names)==len(set(names))==n and set(names)==set(manifest["members"]),"members")
        for k,v in manifest["members"].items():
            b=f.read(k);req(len(b)==v["bytes"] and sha(b)==v["sha256"],"member "+k)
        r=json.loads(f.read(report));req(r==json.loads((p/"readback.json").read_text()),"report")
    return z,r
def columns(s):
    return {**s["coarse"],**s["local"]}
def validate(s):
    req(set(s)=={"step","coarse","local","events"} and type(s["step"]) is int,"schema")
    req(not(set(s["coarse"])&set(s["local"])) and set(columns(s))=={"A","B"},"exclusive owner")
    for k,c in columns(s).items():
        m.validate({"step":s["step"],"cells":c})
        req(c[0]["lo"]==0 and c[-1]["hi"]==m.N and all(a["hi"]==b["lo"] for a,b in zip(c,c[1:])),"coverage")
        req(k not in s["coarse"] or len(c)==1,"coarse scope")
    req(isinstance(s["events"],list) and len(s["events"])<=1,"event list")
    for e in s["events"]:
        req(e["column"]=="B" and e["step"]<=s["step"] and "B" in s["local"] and e["jump_K"]>1,"event")
    return s
def stocks(s):
    return sum((m.stocks({"cells":v}) for v in columns(s).values()),np.zeros(4))
def project(s):
    c=columns(s);return np.array([m.projection({"cells":c[k]}) for k in ("A","B")])
def graph(s,lateral):
    c=columns(s);cells=c["A"]+c["B"];n=len(c["A"]);pairs=[]
    for offset,k in ((0,"A"),(n,"B")):
        for i,(a,b) in enumerate(zip(c[k],c[k][1:])):
            dist=(b["lo"]+b["hi"]-a["lo"]-a["hi"])/(2*m.N)
            if a["hi"]==b["lo"]:pairs.append((offset+i,offset+i+1,m.K/dist,False))
    if lateral:
        for i,a in enumerate(c["A"]):
            for j,b in enumerate(c["B"]):
                overlap=min(a["hi"],b["hi"])-max(a["lo"],b["lo"])
                if overlap>0:pairs.append((i,n+j,m.K*overlap/m.N,True))
    return cells,n,pairs
def refine(s):
    z=copy.deepcopy(s);cells,n,pairs=graph(s,True);mark=set();jump=0.
    for i,j,G,lat in pairs:
        d=abs(m.T(cells[i])-m.T(cells[j]))
        if d>1:
            mark.update((i,j))
            if lat:jump=max(jump,d)
    moved=False;err=0.;pe=0.
    if "B" in z["coarse"] and jump>1:
        orig=z["coarse"].pop("B")
        new=m.split(orig[0]);z["local"]["B"]=new
        err=float(np.max(np.abs(m.stocks({"cells":orig})-m.stocks({"cells":new}))/m.stocks({"cells":orig})))
        pe=float(np.max(np.abs(m.projection({"cells":orig})-m.projection({"cells":new}))))
        z["events"].append({"column":"B","step":s["step"],"jump_K":jump,"stock_relative":err,"projection_error_K":pe});moved=True
    for offset,k in ((0,"A"),(n,"B")):
        if k not in z["local"] or (k=="B" and moved):continue
        out=[]
        for i,a in enumerate(z["local"][k]):
            if offset+i in mark and a["hi"]-a["lo"]>1:out.extend(m.split(a))
            else:out.append(a)
        z["local"][k]=out
    return validate(z)
def demote(s,k):
    z=copy.deepcopy(s);c=z["local"][k]
    req(all(m.T(a)==m.T(c[0]) for a in c),"nonuniform causal state")
    total=m.stocks({"cells":c});a=dict(c[0],lo=0,hi=m.N,m=float(total[1]),w=float(total[2]),U=float(total[3]))
    req(np.array_equal(m.projection({"cells":c}),m.projection({"cells":[a]})),"nonexact projection")
    z["coarse"][k]=[a];del z["local"][k];return validate(z)
def reject(fn):
    try:fn()
    except ValueError:return True
    return False
def advance(s,adaptive,lateral,observe=False):
    validate(s);before=m.digest(s);orig=stocks(s)
    if observe:
        view=project(s);view[:]=0.;req(m.digest(s)==before,"observation mutation")
    z=refine(s) if adaptive else copy.deepcopy(s)
    cells,n,pairs=graph(z,lateral);count=len(cells)
    C=np.array([a["m"]*m.CP for a in cells]);U=np.array([a["U"] for a in cells])
    rows=[];cols=[];data=[]
    for i,j,G,_ in pairs:
        rows.extend((i,j,i,j));cols.extend((i,j,j,i));data.extend((G,G,-G,-G))
    L=coo_matrix((data,(rows,cols)),shape=(count,count)).tocsc()
    theta=spsolve(diags(C,format="csc")+m.DT*L,U);Un=C*theta
    d=np.zeros(count);cross=0.;crossabs=0.
    for i,j,G,lat in pairs:
        q=float(m.DT*G*(theta[i]-theta[j]));d[i]-=q;d[j]+=q
        if lat:cross+=q;crossabs+=abs(q)
    local=float(np.max(np.abs(Un-U-d)))
    column=float(max(abs(float((Un[:n]-U[:n]).sum())+cross),abs(float((Un[n:]-U[n:]).sum())-cross)))
    c=columns(z)
    for k,vals in (("A",Un[:n]),("B",Un[n:])):
        for a,u in zip(c[k],vals):a["U"]=float(u)
    z["step"]+=1;validate(z);req(m.digest(s)==before,"input mutation")
    drift=np.abs(stocks(z)-orig)/orig
    if observe:
        h=m.digest(z);view=project(z);view[:]=0.;req(m.digest(z)==h,"post observation")
    return z,{"step":z["step"],"local_J":local,"column_J":column,"lateral_J":cross,"lateral_abs_J":crossabs,"stock_relative":drift.tolist(),"cells":[len(c["A"]),len(c["B"])],"digest":m.digest(z),"T":project(z).tolist()}
def run(s,adaptive,lateral,observe=False,end=40):
    states=[s];rows=[]
    while s["step"]<end:
        s,r=advance(s,adaptive,lateral,observe);states.append(s);rows.append(r)
    return {"states":states,"rows":rows}
def full(c):
    out=[]
    for a in c:
        todo=[copy.deepcopy(a)]
        while todo:
            x=todo.pop(0)
            if x["hi"]-x["lo"]==1:out.append(x)
            else:todo=m.split(x)+todo
    return out
def start(A,B):
    return validate({"step":20,"local":{"A":copy.deepcopy(A)},"coarse":{"B":copy.deepcopy(B)},"events":[]})
def measure(run):
    ss=run["states"];rows=run["rows"];st=np.array([stocks(s) for s in ss]);drift=np.max(np.abs(st-st[0])/st[0],axis=0)
    T=np.array([r["T"] for r in rows])
    return {"cumulative_stock_relative":drift.tolist(),"max_local_J":max(r["local_J"] for r in rows),"max_column_J":max(r["column_J"] for r in rows),"lateral_abs_J":sum(r["lateral_abs_J"] for r in rows),"lateral_net_J":sum(r["lateral_J"] for r in rows),"min_K":float(T.min()),"max_K":float(T.max()),"mean_cells":np.mean([r["cells"] for r in rows],axis=0).tolist()}
def produce(out):
    out.mkdir();t=time.perf_counter();r={"experiment":"E8.3-M8B","gates":{},"cases":{}};g=r["gates"]
    try:
        z,old=archive("E83M3","e83m3-adapt.zip","103622cf658c267c0593fc95778d296698cf71a928d4f283b08e4649794661fe",16,"e83m3-comparison.json")
        za,prev=archive("E83M8A","e83m8a-sufficiency.zip","b244da32470e8ca18e2b8ffa87189975705f4929b343e0c73374f6e12dda6673",6,"e83m8a/result.json")
        g["parents"]=old["status"]=="passed_limited" and old["restart_exact"] and prev["status"]=="passed_limited" and len(prev["gates"])==15 and all(prev["gates"].values())
        with zipfile.ZipFile(z) as f:
            ck=json.loads(f.read("e83m3-producer/checkpoint.json"))
        A=m.validate(ck["state"]);g["source_exact"]=A["step"]==20 and ck["digest"]==m.digest(A)==old["producer"]["checkpoint_digest"]=="978ab71ed7cff25c0bfefd21ed1323c42f3fd91459771b8a1984666ac395694f"
        s=start(A["cells"],[m.cell(0,m.N,300.)]);g["source_exact"]=g["source_exact"] and s["local"]["A"]==A["cells"]
        fine=validate({"step":20,"local":{k:full(c) for k,c in columns(s).items()},"coarse":{},"events":[]})
        req(np.array_equal(project(s),project(fine)),"fine initial projection")
        cases={}
        for name,initial,ad,lat,ob in (("mixed",s,True,True,False),("observed",s,True,True,True),("sham",s,False,False,False),("fine",fine,False,True,False)):
            tt=time.perf_counter();rr=run(initial,ad,lat,ob);cases[name]=rr;m.write(out/(name+".json"),rr);r["cases"][name]=dict(measure(rr),wall_s=time.perf_counter()-tt)
        mix=cases["mixed"];sham=cases["sham"];final=mix["states"][-1];events=final["events"];r["events"]=events
        g["exclusive"]=all(validate(v) is v for x in cases.values() for v in x["states"])
        g["transfer"]=len(events)==1 and events[0]["stock_relative"]<=1e-12 and events[0]["projection_error_K"]==0
        g["physical_activation"]=len(events)==1 and events[0]["jump_K"]>1 and "B" in final["local"] and "B" not in final["coarse"] and not sham["states"][-1]["events"]
        dup=copy.deepcopy(final);dup["coarse"]["B"]=[m.cell(0,m.N,300.)];bad=copy.deepcopy(s);bad["coarse"]["B"][0]["m"]=-1.
        g["rejections"]=reject(lambda:demote(final,"B")) and reject(lambda:validate(dup)) and reject(lambda:validate(bad))
        g["global_balance"]=all(max(q["cumulative_stock_relative"][:3])<=1e-12 and q["cumulative_stock_relative"][3]<=1e-10 for q in r["cases"].values())
        g["local_balance"]=all(q["max_local_J"]<=1e-6 and q["max_column_J"]<=1e-5 for q in r["cases"].values())
        g["bounds"]=all(q["min_K"]>=290-1e-10 and q["max_K"]<=310+1e-10 for q in r["cases"].values())
        g["cross_flux"]=r["cases"]["mixed"]["lateral_abs_J"]>1 and r["cases"]["sham"]["lateral_abs_J"]==0
        mt=np.array([v["T"] for v in mix["rows"]]);st=np.array([v["T"] for v in sham["rows"]]);ft=np.array([v["T"] for v in cases["fine"]["rows"]])
        reaction=np.max(np.abs(mt-st),axis=(0,2));r["reaction_K"]=reaction.tolist();g["reciprocal_response"]=bool(np.all(reaction>1e-4))
        ref=copy.deepcopy(A);diff=[]
        for row in sham["rows"]:
            ref,_=m.advance(ref,False);diff.append(float(np.max(np.abs(m.projection(ref)-np.array(row["T"][0])))))
        r["sham_M3_max_K"]=max(diff);g["sham"]=max(diff)<=1e-10 and float(np.max(np.abs(st[:,1]-300.)))<=1e-10
        u=start([m.cell(0,m.N,300.)],[m.cell(0,m.N,300.)]);u2,ur=advance(u,True,True)
        g["uniform"]=not u2["events"] and ur["lateral_abs_J"]<=1e-6 and float(np.max(np.abs(project(u2)-300.)))<=1e-10
        mae=np.mean(np.abs(mt-ft),axis=2);r["reference_MAE_K"]={"max":mae.max(axis=0).tolist(),"final":mae[-1].tolist()};g["reference_accuracy"]=bool(mae.max()<=2 and mae[-1].max()<=1)
        g["observation_exact"]=mix==cases["observed"]
        cp=mix["states"][10];req(cp["step"]==30,"checkpoint")
        m.write(out/"checkpoint.json",{"state":cp,"digest":m.digest(cp)});r["checkpoint_digest"]=m.digest(cp)
        r["gates"]={k:bool(v) for k,v in g.items()};r["status"]="passed_limited" if all(g.values()) else "negative_or_inconclusive"
    except Exception as e:
        traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.perf_counter()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    m.write(out/"result.json",r);print("WORLD_E83M8B_PRODUCER "+m.canon(r),flush=True);return int(r["status"]!="passed_limited")
def load(p):
    q=json.loads(p.read_text());req(q["digest"]==m.digest(q["state"]) and q["state"]["step"]==30,"checkpoint integrity");return validate(q["state"])
def consume(inp,out):
    out.mkdir();s=load(inp);bad=json.loads(inp.read_text());bad["state"]["local"]["A"][0]["U"]+=1.;m.write(out/"corrupt.json",bad)
    req(reject(lambda:load(out/"corrupt.json")),"corrupt accepted")
    result=run(s,True,True);m.write(out/"suffix.json",result)
    m.write(out/"result.json",{"status":"passed","corruption_rejected":True,"checkpoint_digest":m.digest(s),"steps":len(result["rows"])});return 0
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"result.json").read_text());x=json.loads((prod/"mixed.json").read_text());y=json.loads((cons/"suffix.json").read_text())
    exact=x["rows"][10:]==y["rows"] and x["states"][10:]==y["states"];r={"producer":a,"consumer":b,"restart_exact":exact}
    r["status"]="passed_limited" if a["status"]=="passed_limited" and b["status"]=="passed" and b["corruption_rejected"] and a["checkpoint_digest"]==b["checkpoint_digest"] and exact else "negative_or_inconclusive"
    m.write(out,r);print("WORLD_E83M8B_JSON "+m.canon(r),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
