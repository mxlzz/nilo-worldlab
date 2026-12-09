"""P4R-A: finite isobaric enthalpy reservoir, two surfaces, no G integration."""
import copy,hashlib,json,math,pathlib,resource,sys,time,traceback
from p4_evap import esat,specific,CE,TR,CS,CW
from p3_water import req
A=4.;DT=.1;CPW=4180.;CPD=1005.;CPV=1850.;L=2.5e6;C0=CS*.48+CW*.16
DENS=1.2;WIND=2.;FILM=4e-5;VERSION="P4RA-v1"
MODES=("shared","separate","ce0")
def qsat(T):return float(specific(esat(T)))
def hv(T):return L+CPV*(T-TR)
def hsurf(m,T):return (C0+CPW*m)*(T-TR)
def hair(d,v,T):return (d*CPD+v*CPV)*(T-TR)+v*L
def digest(s):return hashlib.sha256(json.dumps(s,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def write(p,s):p.write_text(json.dumps(s,indent=2,sort_keys=True,allow_nan=False)+"\n")
def initial(mode):
    req(mode in MODES,"mode")
    d=[.6,.6] if mode=="separate" else [1.2]
    return {"mode":mode,"step":0,"liquid_kg":[160.,0.],"surface_enthalpy_J":[hsurf(160.,303.),hsurf(0.,285.)],"dry_air_kg":d,"vapor_kg":[0.]*len(d),"air_enthalpy_J":[hair(x,0.,300.) for x in d]}
def fields(s):
    m=s["liquid_kg"];E=s["surface_enthalpy_J"];d=s["dry_air_kg"];v=s["vapor_kg"];H=s["air_enthalpy_J"]
    T=[TR+x/(C0+CPW*y) for x,y in zip(E,m)];Ta=[TR+(x-y*L)/(z*CPD+y*CPV) for x,y,z in zip(H,v,d)]
    q=[y/(z+y) for y,z in zip(v,d)]
    return T,Ta,q
def total(s):
    return math.fsum(s["liquid_kg"]+s["vapor_kg"]),math.fsum(s["surface_enthalpy_J"]+s["air_enthalpy_J"])
def validate(s):
    req(set(s)==set(initial("shared")) and s["mode"] in MODES and type(s["step"]) is int and 0<=s["step"]<=600,"schema/clock")
    d=initial(s["mode"])["dry_air_kg"];n=len(d)
    req(s["dry_air_kg"]==d and len(s["liquid_kg"])==len(s["surface_enthalpy_J"])==2 and len(s["vapor_kg"])==len(s["air_enthalpy_J"])==n,"owner shape")
    req(all(math.isfinite(x) for k in ("liquid_kg","vapor_kg","surface_enthalpy_J","air_enthalpy_J") for x in s[k]),"nonfinite stock")
    req(all(x>=0 for x in s["liquid_kg"]+s["vapor_kg"]) and all(x>0 for x in s["surface_enthalpy_J"]+s["air_enthalpy_J"]),"stock bounds")
    T,Ta,q=fields(s)
    req(all(TR<x<373.15 for x in T+Ta),"temperature domain")
    req(all(x<=qsat(y)+1e-12 for x,y in zip(q,Ta)),"air supersaturation domain")
    return T,Ta,q
def limit(proposal,liquid,vapor,owners):
    accepted=[min(x,max(m-FILM,0.)) if x>=0 else x for x,m in zip(proposal,liquid)]
    for j,v in enumerate(vapor):
        ids=[i for i,a in enumerate(owners) if a==j and accepted[i]<0]
        demand=math.fsum(-accepted[i] for i in ids)
        if demand>v:
            factor=math.nextafter(v/demand,0.) if v>0 else 0.
            for i in ids:accepted[i]*=factor
        req(math.fsum(-accepted[i] for i in ids)<=v,"old vapor budget")
    req(all((x==0 or x*p>0) and abs(x)<=abs(p) for x,p in zip(accepted,proposal)),"flux sign/limit")
    return accepted
def advance(s,ce=None,hs=10.):
    T,Ta,q=validate(s);before=digest(s);oldmass,oldH=total(s)
    ce=(0. if s["mode"]=="ce0" else CE) if ce is None else ce
    req(math.isfinite(ce) and ce>=0 and math.isfinite(hs) and hs>=0,"coefficients")
    owners=[0,1] if s["mode"]=="separate" else [0,0]
    proposal=[DENS*ce*WIND*A*DT*(qsat(T[i])-q[j]) for i,j in enumerate(owners)]
    m=limit(proposal,s["liquid_kg"],s["vapor_kg"],owners)
    sensible=[hs*A*DT*(T[i]-Ta[j]) for i,j in enumerate(owners)]
    enthalpy=[m[i]*hv(T[i] if m[i]>=0 else Ta[j]) for i,j in enumerate(owners)]
    flow=[a+b for a,b in zip(sensible,enthalpy)]
    req(all(x*(T[i]-Ta[j])>=0 for i,(x,j) in enumerate(zip(sensible,owners))),"sensible sign")
    n=copy.deepcopy(s);n["step"]+=1
    n["liquid_kg"]=[x-y for x,y in zip(s["liquid_kg"],m)]
    n["surface_enthalpy_J"]=[x-y for x,y in zip(s["surface_enthalpy_J"],flow)]
    for j in range(len(q)):
        idx=[i for i,a in enumerate(owners) if a==j]
        consumed=math.fsum(-m[i] for i in idx if m[i]<0);added=math.fsum(m[i] for i in idx if m[i]>0)
        n["vapor_kg"][j]=s["vapor_kg"][j]-consumed+added
        n["air_enthalpy_J"][j]=s["air_enthalpy_J"][j]+math.fsum(flow[i] for i in idx)
    TT,AA,qq=validate(n);M,H=total(n)
    local=max([abs(n["surface_enthalpy_J"][i]-s["surface_enthalpy_J"][i]+flow[i]) for i in range(2)]+[abs(n["air_enthalpy_J"][j]-s["air_enthalpy_J"][j]-math.fsum(flow[i] for i,a in enumerate(owners) if a==j)) for j in range(len(q))])
    req(abs(M-oldmass)<=1e-10 and abs(H-oldH)<=.001 and local<=.001 and digest(s)==before,"operator conservation/immutability")
    row={"step":n["step"],"proposal_kg":proposal,"accepted_kg":m,"mass_enthalpy_J":enthalpy,"sensible_J":sensible,"surface_K":TT,"air_K":AA,"q":qq,"local_enthalpy_residual_J":local,"owner":digest(n)}
    return n,row
def fixtures():
    g={};s=initial("shared");before=digest(s);n,r=advance(s,ce=0.,hs=0.);g["zero_coefficients"]=all(n[k]==s[k] for k in s if k!="step") and digest(s)==before
    s=initial("shared");T=295.;q=qsat(T);v=1.2*q/(1-q);s["vapor_kg"]=[v];s["surface_enthalpy_J"]=[hsurf(m,T) for m in s["liquid_kg"]];s["air_enthalpy_J"]=[hair(1.2,v,T)]
    _,r=advance(s);g["saturated_equal_temperature"]=max(map(abs,r["accepted_kg"]))<=1e-15
    s=initial("shared");s["liquid_kg"][0]=FILM+1e-9;s["surface_enthalpy_J"][0]=hsurf(s["liquid_kg"][0],303.);_,r=advance(s)
    g["almost_dry"]=abs(r["accepted_kg"][0]-1e-9)<=1e-15 and r["proposal_kg"][0]>r["accepted_kg"][0]
    x=limit([-.8,-.7],[0.,0.],[1.],[0,0]);g["shared_vapor_limit"]=math.fsum(-z for z in x)<=1. and abs(x[0]+8/15)<=1e-12 and abs(x[1]+7/15)<=1e-12
    for kind in ("negative","nonfinite","supersaturated"):
        s=initial("shared")
        if kind=="negative":s["liquid_kg"][0]=-1.
        elif kind=="nonfinite":s["surface_enthalpy_J"][0]=float("nan")
        else:s["vapor_kg"]=[1.];s["air_enthalpy_J"]=[hair(1.2,1.,300.)]
        try:advance(s)
        except ValueError as e:g["reject_"+kind]=str(e)=={"negative":"stock bounds","nonfinite":"nonfinite stock","supersaturated":"air supersaturation domain"}[kind]
        else:g["reject_"+kind]=False
    return g
def observe(s):
    d=digest(s);r=copy.deepcopy(fields(s));req(digest(s)==d,"observation mutation");return r
def run(s,last,out,observed=False):
    out.mkdir();wall=time.monotonic();cpu=time.process_time();states=[copy.deepcopy(s)];rows=[];refM,refH=total(s);r={"status":"running"}
    try:
        validate(s)
        for step in range(s["step"]+1,last+1):
            if observed:observe(s)
            s,row=advance(s)
            if observed:observe(s)
            M,H=total(s);row.update(mass_residual_kg=abs(M-refM),enthalpy_residual_J=abs(H-refH));req(row["mass_residual_kg"]<=1e-10 and row["enthalpy_residual_J"]<=.001,"trajectory budget")
            states.append(s);rows.append(row)
        r["status"]="passed"
    except Exception as e:traceback.print_exc();r.update(status="guard_or_runtime_failure",error=repr(e))
    r.update(steps=len(rows),last_owner=digest(s),last_state=s,wall_s=time.monotonic()-wall,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    if rows:
        r.update(max_mass_residual_kg=max(x["mass_residual_kg"] for x in rows),max_enthalpy_residual_J=max(x["enthalpy_residual_J"] for x in rows),max_local_enthalpy_residual_J=max(x["local_enthalpy_residual_J"] for x in rows),first_cold_condensation=next((x["step"] for x in rows if x["accepted_kg"][1]<0),None),warm_evap_kg=math.fsum(max(x["accepted_kg"][0],0.) for x in rows),cold_condensed_kg=math.fsum(max(-x["accepted_kg"][1],0.) for x in rows))
    write(out/"trajectory.json",{"states":states,"rows":rows});write(out/"result.json",r);return r,states,rows
def checkpoint(path,s):
    path.mkdir();write(path/"checkpoint.json",{"version":VERSION,"epoch":300,"state":s,"digest":digest(s)})
def load(path):
    p=json.loads((path/"checkpoint.json").read_text());req(set(p)=={"version","epoch","state","digest"} and p["version"]==VERSION and p["epoch"]==300,"checkpoint version/epoch")
    s=p["state"];req(s["step"]==300 and s["mode"]=="shared" and p["digest"]==digest(s),"checkpoint state");validate(s);return s
def produce(out,cp):
    out.mkdir();t=time.monotonic();r={"experiment":"P4RA","gates":{},"cases":{}};g=r["gates"]
    try:
        fixture=fixtures();r["fixtures"]=fixture;g["fixtures"]=all(fixture.values())
        shared,states,rows=run(initial("shared"),600,out/"shared");r["cases"]["shared"]=shared
        separate,_,_=run(initial("separate"),600,out/"separate");r["cases"]["separate"]=separate
        ce0,_,_=run(initial("ce0"),600,out/"ce0");r["cases"]["ce0"]=ce0
        observed,st2,rows2=run(initial("shared"),600,out/"observed",True);r["cases"]["observed"]=observed
        g["complete"]=all(x["status"]=="passed" and x["steps"]==600 for x in r["cases"].values())
        g["initial_global_stocks"]=total(initial("shared"))==total(initial("separate"))==total(initial("ce0"))
        g["observation_exact"]=states==st2 and rows==rows2
        if g["complete"]:
            S=shared["last_state"];D=separate["last_state"];Z=ce0["last_state"]
            first_evap=next((x["step"] for x in rows if x["accepted_kg"][0]>0),None)
            g["endogenous_return"]=S["liquid_kg"][1]>1e-5 and 160.-S["liquid_kg"][0]>1e-5 and S["vapor_kg"][0]>0 and shared["first_cold_condensation"] is not None and first_evap is not None and shared["first_cold_condensation"]>first_evap
            g["separate_and_ce0_controls"]=D["liquid_kg"][1]==Z["liquid_kg"][1]==0. and Z["vapor_kg"]==[0.]
            checkpoint(cp,states[300])
        r["status"]="passed_limited" if len(g)==6 and all(g.values()) else "negative_or_inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_runtime_failure",error=repr(e))
    r["wall_s"]=time.monotonic()-t;r["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss;write(out/"result.json",r);print("WORLD_P4RA_PRODUCER "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
def consume(cp,out):
    out.mkdir();s=load(cp);checks=[]
    for kind in ("mass","epoch","version"):
        d=out/("bad-"+kind);d.mkdir();p=json.loads((cp/"checkpoint.json").read_text())
        if kind=="mass":p["state"]["vapor_kg"][0]+=.001
        elif kind=="epoch":p["epoch"]=299
        else:p["version"]="wrong"
        write(d/"checkpoint.json",p)
        try:load(d)
        except ValueError:checks.append(kind)
        else:raise ValueError("corruption accepted")
    write(out/"corruptions.json",checks);r,_,_=run(s,600,out/"suffix");return int(r["status"]!="passed")
def compare(prod,cons,out):
    a=json.loads((prod/"result.json").read_text());b=json.loads((cons/"suffix/result.json").read_text())
    x=json.loads((prod/"shared/trajectory.json").read_text());y=json.loads((cons/"suffix/trajectory.json").read_text())
    # Budget residuals use the local trajectory's initial baseline; compare all physical states and rows excluding those two descriptive fields.
    def physics(row):return {k:v for k,v in row.items() if k not in ("mass_residual_kg","enthalpy_residual_J")}
    exact=x["states"][300:]==y["states"] and [physics(z) for z in x["rows"][300:]]==[physics(z) for z in y["rows"]] and a["cases"]["shared"]["last_owner"]==b["last_owner"]
    checks=json.loads((cons/"corruptions.json").read_text())
    r={"producer":a,"consumer":b,"restart_exact":exact,"corruptions_rejected":checks,"status":"passed_limited" if a["status"]=="passed_limited" and b["status"]=="passed" and exact and checks==["mass","epoch","version"] else "negative_or_inconclusive"}
    write(out,r);print("WORLD_P4RA_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True);return int(r["status"]!="passed_limited")
if __name__=="__main__":raise SystemExit({"produce":produce,"consume":consume,"compare":compare}[sys.argv[1]](*[pathlib.Path(x) for x in sys.argv[2:]]))
