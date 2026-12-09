"""CF02C intervention fixture from immutable CP720. No dynamics/solver calls."""
import copy,hashlib,json,math,pathlib,sys
import numpy as np
import wl_cf02b_stratified as m
import wl_cf02_geometry as geo
from wl_cf02b_row_audit import row_checker
from wl_cf02_archive import save
ROOT=pathlib.Path("evidence/P2/WL_CF_02B")
PARENT=ROOT/"live-run/retained/live/checkpoint720.json"
GEOMETRY=ROOT/"audit/geometry.json"
REF=ROOT/"live-run/retained/preflight.json"
OWNER="bc212ee28f02810cd6407ad969276674043e1666996f446ff9089b006fda99c4"
V=np.array([.08074530576943341,.03925469423056659])
DONORS={"opening":25,"sham":59}
DEST=42
def req(v,msg):
    if not bool(v):raise ValueError(msg)
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def query(st,P):
    z=m.z(np.asarray(st["Mu"]),np.asarray(st["Ms"]))
    o={"shape":P["shape"],"dx_m":P["dx_m"],"z":z.tolist(),"H_m3":st["H"],"status":np.where(m.C,0,4).tolist()}
    o["status"][8]=1;h=m.digest(st);x=geo.geom.query(o);g=geo.check(o,x)
    req(m.digest(st)==h,"owner mutation")
    return {"input":o,"geometry":g,"owner":h,"query":x}
def construct(st,label):
    x=copy.deepcopy(st)
    if label=="reference":return x,{"label":label,"parent_owner":m.digest(st),"owner":m.digest(x),"moved_m3":0.}
    i=DONORS[label];j=DEST;M,L,U,S,H,E,q,hl=m.stock(st)
    req(m.C[i] and m.C[j] and abs(i-j)==17 and np.all(M[i]>=V),"transfer topology/stock")
    T=m.temp(E,m.capacity((M+L).sum(axis=1),U+S,H),m.C)
    Q=float(m.CS*V.sum()*(T[i]-m.TR))
    M[i]-=V;M[j]+=V;E[i]-=Q;E[j]+=Q
    req(np.all(M[i]>=0) and M[i].sum()>0 and U[i]<=m.uc(M)[i],"donor capacity")
    x["Mu"]=M.tolist();x["E"]=E.tolist();m.validate(x,720)
    ev={"label":label,"parent_owner":m.digest(st),"owner":m.digest(x),"donor":i,"receiver":j,"class_m3":V.tolist(),"moved_m3":float(V.sum()),"sensible_J":Q,"clock_increment":0}
    return x,ev
def verify(st,x,ev,P):
    req(ev["parent_owner"]==m.digest(st) and ev["owner"]==m.digest(x),"event identity")
    if ev["label"]=="reference":req(x==st and ev["moved_m3"]==0,"reference");return
    i=DONORS[ev["label"]];j=DEST
    req(ev["donor"]==i and ev["receiver"]==j and ev["class_m3"]==V.tolist() and ev["clock_increment"]==0,"event contract")
    req(all(x[k]==st[k] for k in st if k not in ("Mu","E")),"unchanged stocks/cache/ledger")
    old=np.array(st["Mu"]);new=np.array(x["Mu"]);d=new-old;expected=np.zeros_like(old);expected[i]=-V;expected[j]=V
    req(np.max(np.abs(d-expected))<=1e-14 and np.max(np.abs(d.sum(axis=0)))<=1e-9,"solid delta")
    req(np.array_equal(new[np.arange(len(old))!=i][np.arange(len(old)-1)!=j-(j>i)],old[np.arange(len(old))!=i][np.arange(len(old)-1)!=j-(j>i)]),"other solids")
    T=P["TR"]+st["E"][i]/(P["CS"]*(sum(st["Mu"][i])+sum(st["Ms"][i]))+P["CW"]*(st["U"][i]+st["S"][i]+st["H"][i]))
    Q=P["CS"]*math.fsum(V)*(T-P["TR"])
    de=np.asarray(x["E"])-np.asarray(st["E"]);ee=np.zeros_like(de);ee[i]=-Q;ee[j]=Q
    req(abs(ev["sensible_J"]-Q)<=.001 and np.max(np.abs(de-ee))<=.001 and abs(math.fsum(de))<=.01,"energy delta")
    req(all(x["E"][k]==st["E"][k] for k in range(len(de)) if k not in (i,j)),"other energy")
def main(out):
    out.mkdir(parents=True,exist_ok=False)
    req(blob(PARENT)=="da108dd019df8086c04f94768c29efbbf5c6669e" and blob(GEOMETRY)=="c34ff7bee6cbd021f54abf788073db4dc823f747","parent blobs")
    cp=m.read(PARENT);st=cp["state"];req(cp["owner"]==m.digest(st)==OWNER and cp["epoch"]==720 and cp["law_sha256"]==m.digest(cp["law"]),"parent envelope")
    m.configure_s(26061208);ref=m.read(REF);P=ref["params"];req(m.PARAMS==P and m.digest(P)==ref["params_sha256"] and m.initial()==ref["state"],"parent params")
    m.validate(st,720);check,_=row_checker(ref);check(st,720,"active");geo.verify_source()
    old=m.read(GEOMETRY)["live"]["720"];mask=old["geometry"]["mask"];req(old["owner"]==OWNER and len(mask)==36 and len(old["geometry"]["groups"])==1 and old["geometry"]["groups"][0]["sill"]==25 and DEST in mask and 59 not in mask,"selection")
    report={"physical_advances":0,"parent_owner":OWNER,"mask":mask,"cases":{}}
    for label in ("reference","opening","sham"):
        x,e=construct(st,label);verify(st,x,e,P);check(x,720,"active")
        g=query(x,P);save(out/(label+".json"),{"state":x,"event":e,"geometry":g})
        report["cases"][label]={"event":e,"capacity_m3":g["geometry"]["capacity_m3"],"escape":{str(i):g["input"]["z"][i]+g["geometry"]["depth"][i] for i in (24,26)},"mask_count":len(g["geometry"]["mask"])}
    a,b,c=(report["cases"][n] for n in ("reference","opening","sham"))
    req(abs(a["capacity_m3"]-old["geometry"]["capacity_m3"])<=1e-12,"original geometry")
    req(b["capacity_m3"]<=.75*a["capacity_m3"] and all(a["escape"][n]-b["escape"][n]>=.04 for n in a["escape"]),"opening manipulation")
    req(abs(c["capacity_m3"]-a["capacity_m3"])<=.05*a["capacity_m3"] and all(abs(c["escape"][n]-a["escape"][n])<=1e-12 for n in a["escape"]),"sham manipulation")
    bad,e=construct(st,"opening");bad["Mu"][25][0]+=.001
    try:verify(st,bad,e,P)
    except ValueError:report["corruption_rejected"]=True
    else:raise ValueError("corruption accepted")
    req(m.digest(st)==OWNER,"parent mutation");report["status"]="passed";save(out/"result.json",report)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
