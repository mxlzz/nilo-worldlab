"""Experimental read-only view of one confirmed W5.3 physical checkpoint."""
import argparse,hashlib,json,math,pathlib
def req(ok,msg):
    if not ok:raise ValueError(msg)
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def cell(p,s,i):
    ny,nx=p["shape"];dx=p["dx_m"];A=p["A_m2"];phi=p["phi"]
    mu,ms=s["Mu"][i],s["Ms"][i];u,v,h=(s[k][i] for k in ("U","S","H"));e=s["E"][i]
    a,b=math.fsum(mu),math.fsum(ms);cap=p["CS"]*(a+b)+p["CW"]*(u+v+h)
    req(all(math.isfinite(x) and x>=0 for x in [*mu,*ms,u,v,h,e]) and cap>0 and a>0 and b>0,"cell stock")
    return {"node":i,"x_m":i%nx*dx,"y_m":i//nx*dx,"elevation_m":(a+b)/((1-phi)*A),"upper_solid_class_m3":mu,"lower_solid_class_m3":ms,"upper_water_m3":u,"lower_water_m3":v,"surface_water_m3":h,"surface_depth_m":h/A,"lower_thickness_m":b/((1-phi)*A),"groundwater_head_m":v/(phi*A),"temperature_bulk_K":p["TR"]+e/cap}
def query(ref,cp,law_sha,nodes,xy,selectors=None):
    req(set(ref)=={"owner","params","params_sha256","state"} and ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference integrity")
    req(set(cp)=={"state","owner","epoch","law","law_sha256"} and cp["law_sha256"]==digest(cp["law"])==law_sha,"checkpoint law")
    p=ref["params"];s=cp["state"];law=cp["law"];k=cp["epoch"]
    req(law["params_sha256"]==ref["params_sha256"] and law["parent_owner"]==ref["owner"] and law["seed"]==p["seed"] and law["dt_s"]==p["dt_s"] and law["mode"]==s["mode"],"reference law")
    req(cp["owner"]==digest(s) and type(k) is int and k==s["epoch"] and 0<=k<=p["steps"] and s["schema"]==p["schema"] and set(s)==set(ref["state"]),"checkpoint integrity")
    ny,nx=p["shape"];n=ny*nx;dx=p["dx_m"];core=set(p["core"])
    req(all(len(s[key])==n for key in ("Mu","Ms","U","S","H","E")) and all(len(x)==2 for key in ("Mu","Ms") for x in s[key]),"checkpoint shape")
    ids=[]
    for selector in ([*nodes,*xy] if selectors is None else selectors):
        if type(selector) is int:
            ids.append(selector)
            continue
        x,y=selector
        req(math.isfinite(x) and math.isfinite(y),"coordinate")
        j,i=round(x/dx),round(y/dx)
        req(0<=i<ny and 0<=j<nx and x==j*dx and y==i*dx,"coordinate not exact cell center")
        ids.append(i*nx+j)
    req(1<=len(ids)<=64 and len(set(ids))==len(ids) and all(type(i) is int and i in core for i in ids),"query core/duplicate/count")
    return {"schema":"WorldLab-physical-view-v1-experimental","epoch":k,"owner":cp["owner"],"law_sha256":law_sha,"nominal_time_s":k*p["dt_s"],"grid":{"shape":p["shape"],"dx_m":dx,"core_cells":len(core),"coordinate_system":"local nominal node centers; no interpolation"},"cells":[cell(p,s,i) for i in ids],"air_global":s["air"],"scope":"read-only confirmed snapshot; bulk temperature and derived nominal geometry, no pressure or intervention"}
def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument("reference",type=pathlib.Path);a.add_argument("checkpoint",type=pathlib.Path);a.add_argument("--law-sha256",required=True);a.add_argument("--node",type=int,action="append",dest="selectors",default=[]);a.add_argument("--xy",type=float,nargs=2,action="append",dest="selectors");x=a.parse_args()
    print(json.dumps(query(read(x.reference),read(x.checkpoint),x.law_sha256,[],[],selectors=x.selectors),sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
