"""W7.1: explicit vertical sensible energy and original P4RB boundary."""
import copy,hashlib,json,math,pathlib,sys,time,traceback,subprocess,tempfile,gzip
import numpy as np
import p4rb_interface as rb
import p4ra_moisture as ra
from p4_energy import CS,CW,TR,SIGMA
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROTO=ROOT/"research/P2/WL_W7_0_SELECCION_Y_W7_1_PROTOCOLO.md"
A=4.;DT=.1;K=2.;PHI=.4
PROFILES={"bulk":[200],"graded":[1,1,2,4,8,16,32,64,72],"fine":[1]*200}
def req(ok,msg):
    if not ok:raise ValueError(msg)
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n")
def read(p):return json.loads(p.read_text())
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def params(arm):
    return {"schema":"W71-"+arm,"dz_mm":PROFILES[arm],"area_m2":A,"dt_s":DT,"phi":PHI,"k_W_mK":K,"CS":CS,"CW":CW,"TR":TR,"sigma":SIGMA,"SW":"480 W/m2 steps1..120; else0","LW":"emissivity .95, sky285K","initial_H_m3":[.004,0.],"air_dry_kg":1.2}
def law(arm):
    return {"params":params(arm),"protocol_sha256":sha(PROTO),"model_sha256":sha(pathlib.Path(__file__)),"boundary_sha256":sha(ROOT/"experiments/p4rb_interface.py"),"moist_sha256":sha(ROOT/"experiments/p4ra_moisture.py"),"energy_sha256":sha(ROOT/"experiments/p4_energy.py")}
def geom(arm):
    dz=np.array(PROFILES[arm],dtype=float)/1000.;req(np.all(dz>0) and sum(PROFILES[arm])==200,"geometry")
    V=(1-PHI)*A*dz;G=DT*K*A/((dz[1:]+dz[:-1])/2)
    return V,G
def capacity(arm,H):
    V,_=geom(arm);C=np.tile(CS*V,(2,1));C[:,0]+=CW*np.array(H);return C
def initial(arm):
    H=[.004,0.];return {"schema":params(arm)["schema"],"epoch":0,"E":(capacity(arm,H)*(300-TR)).tolist(),"H":H,"air":rb.air(1.2,0.,300.),"ledger":{"sw":0.,"lw_in":0.,"lw_out":0.}}
def energy(s):return math.fsum([*sum(s["E"],[]),s["air"]["enthalpy_J"]])
def water(s):return math.fsum([1000*x for x in s["H"]]+[s["air"]["vapor_kg"]])
def validate(s,arm):
    req(set(s)=={"schema","epoch","E","H","air","ledger"} and s["schema"]==params(arm)["schema"] and type(s["epoch"]) is int and 0<=s["epoch"]<=240,"exclusive schema/epoch")
    E=np.array(s["E"]);H=np.array(s["H"]);C=capacity(arm,H);V,G=geom(arm)
    req(E.shape==C.shape and H.shape==(2,) and np.isfinite(E).all() and np.isfinite(H).all() and np.all(H>=0) and np.all(E>0),"stock")
    T=TR+E/C
    req(np.all(T>=290.) and np.all(T<=310.) and s["air"]["dry_kg"]==1.2,"thermal bounds")
    rb.fields(np.full(2,V[0]),np.zeros(2),H,E[:,0],s["air"])
    req(set(s["ledger"])=={"sw","lw_in","lw_out"} and all(math.isfinite(v) and v>=0 for v in s["ledger"].values()),"ledger")
    v0=initial(arm);L=s["ledger"];w=abs(water(s)-water(v0));e=abs(math.fsum([energy(s),L["lw_out"],-L["sw"],-L["lw_in"],-energy(v0)]))
    req(w<=1e-10 and e<=.001,"global budget")
    return T,w,e
def cp(arm,s):return {"law":law(arm),"state":s,"owner":digest(s)}
def load(p,arm):
    v=read(p);req(set(v)=={"law","state","owner"} and v["law"]==law(arm),"checkpoint law")
    req(v["owner"]==digest(v["state"]),"checkpoint integrity");validate(v["state"],arm);return v["state"]
def observe(s,arm):
    h=digest(s);T,w,e=validate(s,arm);o={"owner":h,"epoch":s["epoch"],"surface_K":T[:,0].tolist(),"deep_K":T[:,-1].tolist(),"mean_energy_weighted_K":(TR+np.sum(np.array(s["E"]),axis=1)/np.sum(capacity(arm,s["H"]),axis=1)).tolist(),"water_kg":water(s),"energy_J":energy(s),"water_residual_kg":w,"energy_residual_J":e};req(digest(s)==h,"observation mutation");return o
def conduct(E,C,G):
    T=TR+E/C;rate=np.zeros(len(C[0]));rate[:-1]+=G;rate[1:]+=G
    f=float(np.max(rate/C));req(f<=1.,"explicit stability")
    J=G*(T[:,:-1]-T[:,1:]);delta=np.zeros_like(E);delta[:,:-1]-=J;delta[:,1:]+=J
    en=E+delta;res=float(np.max(np.abs(en-E-delta)));req(res<=1e-6 and np.max(np.abs(delta.sum(axis=1)))<=1e-6 and np.all(J*(T[:,:-1]-T[:,1:])>=0),"conduction incidence")
    return en,J,f,res
def fixtures():
    E=np.array([[100.,100.],[100.,200.]]);C=np.full((2,2),100.);G=np.array([10.])
    en,j,f,r=conduct(E,C,G);rev,jr,_,_=conduct(E[:,::-1],C[:,::-1],G)
    req(j.tolist()==[[0.],[-10.]] and en.tolist()==[[100.,100.],[110.,190.]] and np.array_equal(rev[:,::-1],en) and np.array_equal(jr,-j),"analytic/reversed fixtures")
    for arm in PROFILES:
        s=initial(arm);validate(s,arm);req(s==initial(arm),"repeated init")
        bad=copy.deepcopy(s);bad["aggregate_E"]=energy(s)
        try:validate(bad,arm)
        except ValueError:pass
        else:raise ValueError("duplicate stock accepted")
    req(max(abs(energy(initial(a))-energy(initial("bulk"))) for a in PROFILES)<=.001,"equal initial energy")
    return {"uniform_analytic_reverse":True,"initial_equal":True,"duplicate_rejected":True}
def advance(s,arm,observed=False):
    T,_,_=validate(s,arm);old=digest(s);k=s["epoch"]+1;V,G=geom(arm);E=np.array(s["E"]);H=np.array(s["H"])
    sw=np.full(2,480*A*DT if k<=120 else 0.);li=np.full(2,.95*SIGMA*285.**4*A*DT);lo=.95*SIGMA*T[:,0]**4*A*DT
    E[:,0]+=sw+li-lo
    tr,rep=rb.exchange(np.full(2,V[0]),np.zeros(2),H,E[:,0],s["air"])
    E[:,0]=tr["E_new"];Hn=tr["H_new"];C=capacity(arm,Hn)
    En,J,f,res=conduct(E,C,G)
    L={key:s["ledger"][key]+math.fsum(v.tolist()) for key,v in (("sw",sw),("lw_in",li),("lw_out",lo))}
    n={"schema":s["schema"],"epoch":k,"E":En.tolist(),"H":Hn.tolist(),"air":rep["air_final"],"ledger":L}
    _,w,e=validate(n,arm)
    if observed:observe(n,arm)
    req(digest(s)==old,"input mutation")
    return n,{"epoch":k,"before":old,"owner":digest(n),"state":n,"sw":sw.tolist(),"lw_in":li.tolist(),"lw_out":lo.tolist(),"proposal":tr["proposal"].tolist(),"mass":tr["mass"].tolist(),"mass_enthalpy":tr["mass_enthalpy"].tolist(),"sensible":tr["sensible"].tolist(),"surface_exchange_K":tr["surface_T"].tolist(),"vertical_J":J.tolist(),"stability":f,"local_J":res,"water_residual_kg":w,"energy_residual_J":e}
def worker(arm,inp,out,steps,observed):
    s=load(inp,arm);req(0<steps<=240-s["epoch"],"horizon");out.mkdir();save(out/"parent.json",cp(arm,s));save(out/"checkpoint.json",cp(arm,s))
    with (out/"rows.jsonl").open("w") as f:
        for _ in range(steps):
            save(out/"attempts.json",{"attempts":_+1});s,r=advance(s,arm,observed);f.write(json.dumps(r,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n");f.flush();save(out/"checkpoint.json",cp(arm,s))
    save(out/"result.json",observe(s,arm))
def audit(arm,folders):
    # Scalar independent reconstruction of radiation, signed air exchange and FV incidence.
    old=initial(arm);V,G=geom(arm);dz=PROFILES[arm];temps=[];vert=[0.,0.];evap=sen=0.;maxima={"water":0.,"energy":0.,"local_J":0.,"stability":0.}
    def near(a,b,tol,msg):req(abs(a-b)<=tol,msg)
    def qsat(T):
        d=T-273.15;e=.6108*math.exp(17.27*d/(d+237.3));return .622*e/(101.325-.378*e)
    for folder in folders:
        with (folder/"rows.jsonl").open() as f:
            for line in f:
                r=json.loads(line);s=r["state"];k=old["epoch"]+1
                req(r["epoch"]==s["epoch"]==k and r["before"]==digest(old) and r["owner"]==digest(s),"audit chain")
                Ta=TR+(old["air"]["enthalpy_J"]-old["air"]["vapor_kg"]*2.5e6)/(1.2*1005+old["air"]["vapor_kg"]*1850);q=old["air"]["vapor_kg"]/(1.2+old["air"]["vapor_kg"])
                radiated=[];prop=[];tt=[]
                for i in range(2):
                    c=CS*(1-PHI)*A*dz[0]/1000+CW*old["H"][i];T=TR+old["E"][i][0]/c
                    sw=480*A*DT if k<=120 else 0.;li=.95*SIGMA*285.**4*A*DT;lo=.95*SIGMA*T**4*A*DT
                    for val,key in ((sw,"sw"),(li,"lw_in"),(lo,"lw_out")):near(r[key][i],val,1e-9,"radiation")
                    e=old["E"][i][0]+sw+li-lo;radiated.append(e);t=TR+e/c;tt.append(t);near(t,r["surface_exchange_K"][i],1e-10,"exchange T")
                    prop.append(1.2*.0013*2*A*DT*(qsat(t)-q));near(prop[-1],r["proposal"][i],1e-12,"proposal")
                m=[min(p,max(1000*h-4e-5,0.)) if p>=0 else p for p,h in zip(prop,old["H"])]
                demand=math.fsum(-x for x in m if x<0);v=old["air"]["vapor_kg"]
                if demand>v:m=[x*(math.nextafter(v/demand,0.) if v>0 else 0.) if x<0 else x for x in m]
                flows=[]
                for i in range(2):
                    near(m[i],r["mass"][i],1e-12,"mass");h=old["H"][i]-m[i]/1000;near(h,s["H"][i],1e-14,"H incidence")
                    latent=m[i]*(2.5e6+1850*((tt[i] if m[i]>=0 else Ta)-TR));sensible=10*A*DT*(tt[i]-Ta)
                    near(latent,r["mass_enthalpy"][i],1e-8,"latent");near(sensible,r["sensible"][i],1e-8,"sensible");flows.append(latent+sensible)
                    b=old["E"][i].copy();b[0]=radiated[i]-flows[-1];c=[CS*(1-PHI)*A*d/1000 for d in dz];c[0]+=CW*h
                    t=[TR+e/c0 for e,c0 in zip(b,c)];dE=[0.]*len(dz)
                    for j in range(len(dz)-1):
                        flux=DT*K*A*(t[j]-t[j+1])/((dz[j]+dz[j+1])/2000)
                        near(flux,r["vertical_J"][i][j],1e-7,"vertical flux");dE[j]-=flux;dE[j+1]+=flux;vert[i]+=abs(r["vertical_J"][i][j])
                    for x,y,z in zip(b,dE,s["E"][i]):near(x+y,z,1e-6,"vertical incidence")
                    rates=[0.]*len(dz)
                    for j in range(len(dz)-1):
                        g=DT*K*A/((dz[j]+dz[j+1])/2000);rates[j]+=g;rates[j+1]+=g
                    req(max(g/c0 for g,c0 in zip(rates,c))<=1.,"independent stability")
                req(0<=r["local_J"]<=1e-6 and 0<=r["stability"]<=1.,"recorded local/stability")
                near(s["air"]["vapor_kg"],v+math.fsum(m),1e-10,"air water");near(s["air"]["enthalpy_J"],old["air"]["enthalpy_J"]+math.fsum(flows),.001,"air energy")
                for key in ("sw","lw_in","lw_out"):near(s["ledger"][key],old["ledger"][key]+math.fsum(r[key]),1e-8,"ledger incidence")
                T,w,e=validate(s,arm);maxima={key:max(maxima[key],val) for key,val in (("water",w),("energy",e),("local_J",r["local_J"]),("stability",r["stability"]))}
                evap+=math.fsum(max(x,0.) for x in r["mass"]);sen+=math.fsum(abs(x) for x in r["sensible"]);temps.append(T[:,0].tolist());old=s
    req(old["epoch"]==240 and len(temps)==240,"audit population")
    return {"rows":240,"temps":temps,"vertical_abs_J":vert,"evap_kg":evap,"sensible_abs_J":sen,"maxima":maxima,"final":observe(old,arm),"state":old}
def main(out):
    t=time.monotonic();result={"status":"inconclusive","arms":{}}
    try:
        save(out/"fixtures.json",fixtures())
        refs={}
        for arm in PROFILES:
            p=out/(arm+"-init.json");save(p,cp(arm,initial(arm)));refs[arm]=p;req(load(p,arm)==initial(arm),"init checkpoint")
        for arm,other in (("bulk","graded"),("graded","fine"),("fine","bulk")):
            try:load(refs[arm],other)
            except ValueError as e:req(str(e)=="checkpoint law","cross-law reason")
            else:raise ValueError("cross-law accepted")
        bad=read(refs["graded"]);bad["state"]["H"][0]+=.001;save(out/"corrupt.json",bad)
        try:load(out/"corrupt.json","graded")
        except ValueError as e:req(str(e)=="checkpoint integrity","corrupt reason")
        else:raise ValueError("corrupt accepted")
        result["G0"]=True
        def call(arm,label,inp,steps,observed=False):
            with tempfile.TemporaryDirectory() as d:
                p=pathlib.Path(d)/"input.json";p.write_bytes(inp.read_bytes());h=sha(p)
                with (out/(label+".log")).open("w") as log:
                    ret=subprocess.run([sys.executable,str(pathlib.Path(__file__).resolve()),"worker",arm,str(p),str(out/label),str(steps),str(int(observed))],cwd=d,stdout=log,stderr=subprocess.STDOUT)
                req(sha(p)==h,"input mutation");req(ret.returncode==0,label+" failed")
        for arm in PROFILES:
            a=out/(arm+"-210");b=out/(arm+"-tail")
            call(arm,a.name,refs[arm],210);call(arm,b.name,a/"checkpoint.json",30)
            if arm=="graded":
                rp=out/"graded-replay";call(arm,rp.name,a/"checkpoint.json",30,True)
                req(sha(b/"rows.jsonl")==sha(rp/"rows.jsonl") and sha(b/"checkpoint.json")==sha(rp/"checkpoint.json"),"replay exact")
                result["replay_exact"]=True
            result["arms"][arm]=audit(arm,(a,b));save(out/"partial.json",result)
        b,g,f=[result["arms"][a] for a in PROFILES]
        delta=np.max(np.abs(np.array(g["temps"])-np.array(b["temps"])),axis=0).tolist();err=np.max(np.abs(np.array(g["temps"])-np.array(f["temps"])),axis=0).tolist()
        def relative(a,b,floor,tol):return abs(a-b)<=tol*b if b>floor else abs(a-b)<=floor
        diff=any(b[key]>floor and abs(g[key]-b[key])/b[key]>=.01 for key,floor in (("evap_kg",1e-8),("sensible_abs_J",1.)))
        gates={"surface_diff":max(delta)>=.1,"exchange_diff":diff,"vertical":min(g["vertical_abs_J"])>=100.,"fine_surface":max(err)<=.1,"fine_evap":relative(g["evap_kg"],f["evap_kg"],1e-8,.05),"fine_sensible":relative(g["sensible_abs_J"],f["sensible_abs_J"],1.,.05)}
        # FINE has 1mm cells; integrate over each graded interval for the final energy comparison.
        proj=[]
        for i in range(2):
            start=0;es=[]
            for n in PROFILES["graded"]:
                es.append(math.fsum(f["state"]["E"][i][start:start+n]));start+=n
            proj.append(max(abs(x-y) for x,y in zip(es,g["state"]["E"][i])))
        result.update(G1=True,G2=gates,delta_surface_K=delta,fine_surface_error_K=err,final_layer_energy_max_error_J=proj,status="supported_limited" if all(gates.values()) else "not_supported")
    except Exception as e:
        result["error"]=str(e);(out/"error.log").write_text(traceback.format_exc())
    counts={p.parent.name:read(p)["attempts"] for p in out.glob("*/attempts.json")};result.update(attempts=counts,total_attempts=sum(counts.values()),wall_s=time.monotonic()-t);save(out/"result.json",result)
    req(sum(counts.values())<=750,"attempt budget");req(result["status"]!="inconclusive" and sum(counts.values())==750,"inconclusive")
def pack(out):
    for p in out.glob("*/rows.jsonl"):
        target=p.with_suffix(".jsonl.gz");req(not target.exists(),"archive exists")
        raw=p.read_bytes()
        with gzip.open(target,"wb",compresslevel=3) as g:g.write(raw)
        with gzip.open(target,"rb") as g:req(g.read()==raw,"archive bytes")
        save(p.parent/"row-index.json",{"raw_sha256":hashlib.sha256(raw).hexdigest(),"gzip_sha256":sha(target),"rows":len(raw.splitlines()),"bytes":target.stat().st_size})
        p.unlink()
if __name__=="__main__":
    cmd=sys.argv[1]
    if cmd=="worker":worker(sys.argv[2],pathlib.Path(sys.argv[3]),pathlib.Path(sys.argv[4]),int(sys.argv[5]),bool(int(sys.argv[6])))
    elif cmd=="run":main(pathlib.Path(sys.argv[2]).resolve())
    elif cmd=="pack":pack(pathlib.Path(sys.argv[2]).resolve())
    else:raise ValueError("command")
