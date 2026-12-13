"""W8.1: grouped fresh operational trajectory, archived receipt regression, physical view."""
import traceback
from wl_w53_smoke import *
import wl_w81_view as view
LAW="de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c"
HIST={
"evidence/W4/W4_3/candidate/row-index.json":"a4e67421f9280312bcb47d928835819c4074872a",
"evidence/W4/W4_3/candidate-tail/row-index.json":"1ebba4b07aa89c3fb31de9a6d5aa268e25db825a",
"evidence/W5/W5_3/science/row-index.json":"71ab02fa08be2879dd61897d1993fce436d8d967"}
CP={0:("evidence/W5/W5_3/fresh-science/checkpoint.json","1351c57572425ad0a227b1bd3edaec9ed7baa153"),240:("evidence/W4/W4_3/candidate-tail/checkpoint.json","a960d4eb7f107ef91773e4d7bfb2f705e0eedfce"),270:("evidence/W5/W5_3/normal/checkpoint.json","a81202d676167c8e28d54929d71519f03f5519bc")}
REFPATH="evidence/W4/W4_3/candidate-init/reference.json"
def inventory(w):return {str(p.relative_to(w)):sha(p) for p in w.rglob("*") if p.is_file()}
def manifests():
    allrows={}
    for base,pin in (("evidence/W4/W4_3","3e2cd0ce7493d3a406ea3ce68c63f8e8275b3570"),("evidence/W5/W5_3","2536aefaae296a76a47620e252a28a291886e523")):
        man=ROOT/base/"manifest.sha256";req(blob(man)==pin,"manifest pin")
        m=dict((l[66:],l[:64]) for l in man.read_text().splitlines())
        for path,expected in HIST.items():
            if not path.startswith(base+"/"):continue
            f=ROOT/path;req(blob(f)==expected and m[path]==sha(f),"index pin/manifest")
            for name,v in read(f).items():
                req(m[str(pathlib.Path(path).parent/name)]==v["sha256"],"archive index manifest")
                for row,h in v["members"].items():
                    req(row not in allrows,"duplicate historic row");allrows[row]=h
        for epoch,(path,pin) in CP.items():
            if path.startswith(base+"/"):req(blob(ROOT/path)==pin and m[path]==sha(ROOT/path),"historical CP pin")
    req(set(allrows)=={f"row{k:04d}.json" for k in range(1,271)},"historical population")
    req(blob(ROOT/REFPATH)=="76294424ba0ba470f5f22fc8a073e329785c8c70","historic reference pin")
    return allrows
def fixture():
    p={"shape":[3,3],"dx_m":2.,"A_m2":4.,"phi":.4,"CS":2120000.,"CW":4180000.,"TR":273.15}
    s={"Mu":[[.12,.36]]*9,"Ms":[[.6,.6]]*9,"U":[.16]*9,"S":[.4]*9,"H":[.04]*9,"E":[(2120000*1.68+4180000*.6)*(300-273.15)]*9}
    c=view.cell(p,s,4)
    req(c["x_m"]==c["y_m"]==2. and abs(c["elevation_m"]-.7)<1e-12 and abs(c["lower_thickness_m"]-.5)<1e-12 and abs(c["groundwater_head_m"]-.25)<1e-12 and c["surface_depth_m"]==.01 and abs(c["temperature_bulk_K"]-300)<1e-12,"analytic view")
def test_query(w,refpath,k,negative=False):
    before=inventory(w);ref=read(refpath);p=ref["params"];cp=read(w/"checkpoint.json");s=cp["state"]
    req(cp["epoch"]==k,"query epoch")
    first,mid,last=p["core"][0],p["core"][len(p["core"])//2],p["core"][-1];nx=p["shape"][1];dx=p["dx_m"]
    args=[sys.executable,str(ROOT/"experiments/wl_w81_view.py"),str(refpath),str(w/"checkpoint.json"),"--law-sha256",LAW]
    def invoke(a,ok=True):
        r=subprocess.run(a,capture_output=True,text=True);req((r.returncode==0)==ok,"view exit")
        return json.loads(r.stdout) if ok else r.stderr
    v=invoke(args+["--node",str(first),"--xy",str(mid%nx*dx),str(mid//nx*dx),"--node",str(last)])
    req(v==invoke(args+["--node",str(first),"--node",str(mid),"--node",str(last)]),"query repeated/coordinate identity")
    req(v["owner"]==cp["owner"] and v["law_sha256"]==LAW and v["epoch"]==k and v["nominal_time_s"]==k*p["dt_s"] and v["air_global"]==s["air"],"query provenance")
    for i,c in zip((first,mid,last),v["cells"]):
        solid=sum(s["Mu"][i]+s["Ms"][i]);water=s["U"][i]+s["S"][i]+s["H"][i];a=p["A_m2"];phi=p["phi"]
        req(c["node"]==i and c["x_m"]==i%nx*dx and c["y_m"]==i//nx*dx and c["upper_solid_class_m3"]==s["Mu"][i] and c["lower_solid_class_m3"]==s["Ms"][i],"view identity")
        for actual,expected in ((c["elevation_m"],solid/((1-phi)*a)),(c["surface_depth_m"],s["H"][i]/a),(c["lower_thickness_m"],sum(s["Ms"][i])/((1-phi)*a)),(c["groundwater_head_m"],s["S"][i]/(phi*a)),(c["temperature_bulk_K"],p["TR"]+s["E"][i]/(p["CS"]*solid+p["CW"]*water)),(c["upper_water_m3"],s["U"][i]),(c["lower_water_m3"],s["S"][i]),(c["surface_water_m3"],s["H"][i])):
            req(abs(actual-expected)<=1e-10,"scalar query oracle")
    if negative:
        err={"halo":invoke(args+["--node","0"],False),"off_center":invoke(args+["--xy","2.5","2"],False)}
        bad=OUT/"bad-query-checkpoint.json";cp["state"]["H"][first]+=.001;save(bad,cp)
        other=args.copy();other[3]=str(bad);err["corrupt"]=invoke(other+["--node",str(first)],False)
        other=args.copy();other[5]="0"*64;err["law"]=invoke(other+["--node",str(first)],False)
        req("query core" in err["halo"] and "coordinate not exact" in err["off_center"] and "checkpoint integrity" in err["corrupt"] and "checkpoint law" in err["law"],"negative reason")
        save(OUT/"query-rejections.json",err)
    req(inventory(w)==before,"query workspace mutation")
    save(OUT/f"query-{k}.json",v);return v
def check_receipts(w,expected,k,initial):
    a=receipt(w/"anchor.json");req(a=={"epoch":0,"owner":initial["owner"],"law_sha256":LAW},"anchor")
    req(set(p.name for p in (w/"receipts").iterdir())=={f"{j:04d}.json" for j in range(1,k+1)} and not (w/"checkpoint.json.tmp").exists(),"receipt population")
    prev=initial["owner"];mismatches=[]
    for j in range(1,k+1):
        v=receipt(w/"receipts"/f"{j:04d}.json")
        req(v["epoch"]==j and v["before"]==prev and len(v["owner"])==64 and v["row_bytes"]>0 and v["checkpoint_bytes"]>0,"receipt chain");prev=v["owner"]
        if v["row_sha256"]!=expected[f"row{j:04d}.json"]:mismatches.append(j)
    cp=read(w/"checkpoint.json");req(cp["owner"]==prev==digest(cp["state"]) and cp["epoch"]==cp["state"]["epoch"]==k and cp["law_sha256"]==digest(cp["law"])==LAW,"terminal envelope")
    req(v["checkpoint_bytes"]==(w/"checkpoint.json").stat().st_size,"terminal size")
    return {"epoch":k,"rows_equal":k-len(mismatches),"mismatches":mismatches,"owner":prev,"checkpoint_sha256":sha(w/"checkpoint.json")}
def main():
    t=time.monotonic();result={"status":"inconclusive","checkpoints":{},"physical_law_changed":False}
    try:
        expected=manifests();fixture()
        fresh=OUT/"fresh";call("fresh-init",["init",str(fresh)],original=True)
        initial=read(fresh/"checkpoint.json");req(blob(fresh/"checkpoint.json")==CP[0][1] and initial["law_sha256"]==LAW and read(fresh/"reference.json")==read(ROOT/REFPATH),"fresh CP0/reference")
        w=OUT/"world";call("world-init",["init","input.json",str(w)],fresh/"checkpoint.json",op=True)
        req(sha(w/"checkpoint.json")==sha(fresh/"checkpoint.json"),"world init")
        test_query(w,fresh/"reference.json",0,True);result["G0"]=True
        for k in (120,240,270):
            args=["run",str(w),str(OUT/f"attempts-{k}.json"),"--target",str(k)]
            if k==270:args+=["--observe"]
            call("run-"+str(k),args,op=True)
            shutil.copy2(w/"checkpoint.json",OUT/f"CP{k}.json")
            v=check_receipts(w,expected,k,initial)
            if k in CP:v["historical_cp_equal"]=blob(w/"checkpoint.json")==CP[k][1]
            result["checkpoints"][str(k)]=v;save(OUT/"partial.json",result)
            req(not v["mismatches"] and v.get("historical_cp_equal",True),"historical trajectory mismatch")
            test_query(w,fresh/"reference.json",k)
        result.update(G1=True,G2=True,status="passed_limited")
    except Exception as e:
        result["error"]=str(e);(OUT/"error.log").write_text(traceback.format_exc())
    counts={p.stem:read(p)["attempts"] for p in OUT.glob("attempts-*.json")};result.update(attempts=counts,total_attempts=sum(counts.values()),wall_s=time.monotonic()-t)
    save(OUT/"result.json",result);req(sum(counts.values())<=270,"attempt budget");req(result["status"]=="passed_limited" and sum(counts.values())==270,"reference incomplete")
if __name__=="__main__":main()
