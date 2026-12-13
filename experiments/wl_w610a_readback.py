"""Read-only W6.10A: preserve original gate truth, expose terminal metrics."""
import hashlib,json,pathlib,sys,tempfile,zipfile,math,time,traceback
ROOT=pathlib.Path(__file__).resolve().parents[1]
SRC=ROOT/"evidence/W6/W6_10"
OUT=pathlib.Path(sys.argv[2]).resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):
    b=p.read_bytes();return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n")
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def req(ok,msg):
    if not ok:raise ValueError(msg)
def run():
    t=time.monotonic();result={"status":"inconclusive","physical_advances":0,"arms":{}}
    try:
        p=ROOT/"experiments/wl_w610_audit.py"
        req(blob(p)=="2e79eefc2ebf084911239235fb4f9462c7cdc621","audit pin")
        req(blob(SRC/"manifest.sha256")=="983c81f5f507b5f4d02d100a68c8d930ef459305","manifest pin")
        man=dict((line[66:],line[:64]) for line in (SRC/"manifest.sha256").read_text().splitlines())
        seen={}
        def check(p):
            k=str(p.relative_to(ROOT));v=sha(p);req(man[k]==v,"manifest "+k);seen[k]=v
        def cpcheck(p,ref):
            check(p);v=read(p)
            req(v["epoch"]==v["state"]["epoch"] and v["owner"]==digest(v["state"]) and v["law_sha256"]==digest(v["law"]) and v["law"]["params_sha256"]==ref["params_sha256"] and v["law"]["parent_owner"]==ref["owner"],"cp integrity")
            return v
        source=p.read_text();changes=[]
        for label in ("activity","finite feedback","layer activity"):
            lines=[x for x in source.splitlines() if x.startswith("    req(") and x.endswith(',"'+label+'")')]
            req(len(lines)==1,"terminal expression")
            before=lines[0];expr=before[len("    req("):-len(',"'+label+'")')]
            after='    terminal_gates['+repr(label)+']=bool('+expr+')'
            if label=="activity":
                after='    terminal_gates={}\n'+after
            changes.append([before,after]);source=source.replace(before,after)
        before='    return {"steps":step,"cycles":cy,'
        after='    return {"terminal_gates":terminal_gates,"steps":step,"cycles":cy,'
        req(source.count(before)==1,"return");source=source.replace(before,after);changes.append([before,after])
        save(OUT/"instrumentation.json",changes)
        ns={"__name__":"w610a_instrumented","__file__":str(p)}
        exec(compile(source,str(p),"exec"),ns)
        refs={};starts={};ends={};hashes={};counts=[0,0,0]
        with tempfile.TemporaryDirectory() as d:
            w=pathlib.Path(d)
            for arm in ("live","fixed"):
                rp=SRC/(arm+"-init")/"reference.json";check(rp);ref=read(rp);refs[arm]=ref
                req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]),"reference integrity")
                cp=cpcheck(SRC/(arm+"-init")/"checkpoint.json",ref);req(cp["state"]==ref["state"] and cp["epoch"]==0,"init")
                starts[arm]=cp
                labels=[arm+"-210",arm+"-tail"]+(["live-replay"] if arm=="live" else [])
                for label in labels:
                    folder=SRC/label;dest=w/label;dest.mkdir()
                    parent=cpcheck(folder/"parent.json",ref);req(parent==(ends["live-210"] if label=="live-replay" else cp),"parent")
                    prior=parent["state"];idxp=folder/"row-index.json";check(idxp);idx=read(idxp);hs={}
                    req(set(idx)=={z.name for z in folder.glob("rows-*.zip")},"zip inventory")
                    for name,v in sorted(idx.items()):
                        z=folder/name;check(z);req(sha(z)==v["sha256"] and z.stat().st_size==v["bytes"],"zip index")
                        counts[1]+=1;counts[2]+=v["bytes"]
                        with zipfile.ZipFile(z) as f:
                            req(len(f.namelist())==len(v["members"]) and set(f.namelist())==set(v["members"]),"zip members")
                            for member,h in sorted(v["members"].items()):
                                raw=f.read(member);req(hashlib.sha256(raw).hexdigest()==h,"member SHA")
                                row=json.loads(raw);s=row["state"];k=prior["epoch"]+1
                                req(member==f"row{k:04d}.json" and row["step"]==s["epoch"]==k and row["before"]==digest(prior) and row["owner"]==digest(s),"chain")
                                (dest/member).write_bytes(raw);prior=s;hs[member]=h;counts[0]+=1
                    final=cpcheck(folder/"checkpoint.json",ref);req(final["state"]==prior and final["law"]==parent["law"],"final CP")
                    ends[label]=final;hashes[label]=hs;cp=final
            req(counts==[510,24,41778690],"population")
            req(hashes["live-tail"]==hashes["live-replay"] and ends["live-tail"]==ends["live-replay"],"replay")
            l,f=refs["live"],refs["fixed"]
            req({**f["state"],"schema":l["state"]["schema"]}==l["state"] and {**f["params"],"schema":l["params"]["schema"]}==l["params"],"paired")
            for arm in ("live","fixed"):
                ref=refs[arm];p=ref["params"];D={i for i in p["core"] if ref["state"]["H"][i]==ref["state"]["U"][i]==ref["state"]["S"][i]==0.}
                req(len(D)==120,"dry mask")
                links=[k for k,(i,j,a) in enumerate(zip(p["tail"],p["head"],p["active_surface"])) if a and i in D and j in D]
                pp=SRC/(arm+"-propagation.json");check(pp);old=read(pp);frames=[];windows=[[],[]]
                for folder in (w/(arm+"-210"),w/(arm+"-tail")):
                    for file in sorted(folder.glob("row*.json")):
                        row=read(file);s=row["state"];k=s["epoch"];v=math.fsum(x for i in links for x in row["accepted_class_m3"][i]);water={key:math.fsum(s[key][i] for i in D) for key in ("U","S","H")}
                        frame={"epoch":k,"water_D_m3":sum(water.values()),"by_reserve":water,"surface_wet_D":sum(s["H"][i]/p["A_m2"]>p["film_m"] for i in D),"solid_D_gross_m3":v,"export_m3":s["ledger"]["out"],"air_vapor_kg":s["air"]["vapor_kg"],"owner":row["owner"]}
                        frames.append(frame)
                        if 61<=k<=120:windows[0].append(v)
                        if 181<=k<=240:windows[1].append(v)
                req(frames==old and len(frames)==240,"propagation readback")
                prop={"final":frames[-1],"windows_gross_m3":[math.fsum(v) for v in windows],"dry_links":len(links)}
                try:
                    audit=ns["audit"](ref,(w/(arm+"-210"),w/(arm+"-tail")),control=arm=="fixed",end=240)
                    c=audit["cycles"][0];audit["activity_components"]={"steps":audit["steps"]==240,"solid":c["solid"]==0. if arm=="fixed" else c["solid"]>1e-9,"gw":c["gw"]>1e-8,"evap":c["evap"]>1e-5,"sw":abs(c["sw"]-5184000)<=1e-6}
                    result["arms"][arm]={"per_row_pass":True,"audit":audit,"propagation":prop}
                except Exception as exc:
                    result["arms"][arm]={"per_row_pass":False,"error":str(exc),"propagation":prop};(OUT/(arm+"-error.log")).write_text(traceback.format_exc())
                save(OUT/"partial.json",result)
            a,b=ends["live-tail"]["state"],ends["fixed-tail"]["state"];dz=max(abs(sum(a["Mu"][i]+a["Ms"][i])-sum(b["Mu"][i]+b["Ms"][i]))/2.4 for i in D)
            pr=result["arms"]["live"]["propagation"];result.update(status="retrospective_complete" if all(v["per_row_pass"] for v in result["arms"].values()) else "retrospective_row_failure",rows=counts[0],zip_count=counts[1],zip_bytes=counts[2],replay_exact=True,max_dz_D_m=dz,G2_descriptive={"water":pr["final"]["water_D_m3"]>=.01,"window1":pr["windows_gross_m3"][0]>=1e-4,"window2":pr["windows_gross_m3"][1]>=1e-4,"relief":dz>=.001})
        req(all(sha(ROOT/k)==v for k,v in seen.items()),"source unchanged")
        save(OUT/"inputs.json",seen)
    except Exception as exc:
        result["error"]=str(exc);(OUT/"error.log").write_text(traceback.format_exc())
    result["wall_s"]=time.monotonic()-t
    save(OUT/"result.json",result)
    req(result["status"]=="retrospective_complete" and "error" not in result,"retrospective incomplete")
if __name__=="__main__":run()
