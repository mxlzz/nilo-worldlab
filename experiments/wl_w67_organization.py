"""W6.7: retrospective material organization, no new physics."""
import gzip,hashlib,json,math,pathlib,sys,time,traceback,zipfile
import wl_w61_screen as tr
import wl_w51_temporal as old
ROOT=pathlib.Path(__file__).resolve().parents[1]
D=ROOT/"evidence/W6/W6_4S"
req,read,sha,digest=old.req,old.read,old.sha,old.digest
save=tr.save
PINS={"live-210":"c732941e4841467801761c2e4bcb2cd71e0d65b6","live-tail":"52b1f90ffd7745290e3789b8429e7c9385015850","fixed-210":"6bb12b882c001d1dc85ef6e36fdbfd81725b5580","fixed-tail":"af25c5dd87917886c6748db579251e357719e135"}
LAW_FILES={"model_sha256":"experiments/wl_w64s_native.py","protocol_sha256":"research/P2/WL_W6_4S_PROTOCOLO.md","adapter_sha256":"experiments/wl_w64s_cli.py","gravity_sha256":"experiments/wl_w64_gravity.py","parent_cli_sha256":"experiments/wl_w12_cli.py","source_sha256":"experiments/wl_w64r_native.py","transform_sha256":"research/P2/WL_W6_4S_SOURCE_TRANSFORMS.json","flow_sha256":"experiments/p6_horizon_r.py","limiter_sha256":"experiments/p6_limiter.py"}
def run(out):
    t=time.monotonic();res={"status":"inconclusive","physical_advances":0,"cases":{}}
    try:
        save(out/"fixtures.json",tr.fixtures())
        req(tr.blob(D/"manifest.sha256")=="bd5e08334adf47be90bfbea1c6c7cd3be493426e","manifest pin")
        man=old.manifest(ROOT,D);refs={};cps={};inputs={}
        def checked(p):
            v=old.checked(ROOT,p,man)
            inputs[str(p.relative_to(ROOT))]=man[str(p.relative_to(ROOT))]
            return v
        def cp_read(p,ref):
            checked(p);return old.envelope(ROOT,p,man,ref)
        for arm in ("live","fixed"):
            folder=D/(arm+"-init")
            ref=checked(folder/"reference.json");cp=cp_read(folder/"checkpoint.json",ref)
            req(ref["owner"]==digest(ref["state"]) and ref["params_sha256"]==digest(ref["params"]) and cp["state"]==ref["state"] and cp["epoch"]==0,"initial identity")
            req(ref["params"]["gravity"]["enabled"]==(arm=="live"),"operator flag")
            req(all(cp["law"][k]==sha(ROOT/f) for k,f in LAW_FILES.items()),"law sources")
            req(cp["law"]["seed"]==2606120922 and len(ref["params"]["core"])==225,"profile")
            refs[arm]=ref;cps[arm]=cp
        l,f=refs["live"],refs["fixed"]
        req(l["state"]==f["state"] and {**l["params"],"gravity":{**l["params"]["gravity"],"enabled":False}}==f["params"],"paired initial")
        req({**cps["live"]["law"],"params_sha256":cps["fixed"]["law"]["params_sha256"]}==cps["fixed"]["law"],"paired law")
        totals=[0,0,0];first={}
        for arm in ("live","fixed"):
            ref=refs[arm];cp=cps[arm];p=ref["params"];top=tr.topology(p);tracker=tr.Tracker(top[1]);window=tr.Window(181)
            prev=cp["state"];initial=tr.frame(prev,p,top,tracker);n=0;vol=0.;heat=0.;vol_after1=0.;births=[]
            with gzip.open(out/(arm+".jsonl.gz"),"wt",encoding="utf8",compresslevel=3) as fo:
                def write(frame):fo.write(json.dumps(frame,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
                write(initial)
                for phase in ("210","tail"):
                    label=arm+"-"+phase;folder=D/label
                    req(cp_read(folder/"parent.json",ref)==cp,"phase parent")
                    idxp=folder/"row-index.json";req(tr.blob(idxp)==PINS[label],"index pin")
                    idx=checked(idxp)
                    req(set(idx)=={z.name for z in folder.glob("rows-*.zip")},"zip population")
                    for name,v in sorted(idx.items()):
                        zp=folder/name;checked(zp)
                        req(man[str(zp.relative_to(ROOT))]==v["sha256"] and zp.stat().st_size==v["bytes"],"zip index")
                        totals[1]+=1;totals[2]+=v["bytes"]
                        with zipfile.ZipFile(zp) as z:
                            req(len(z.namelist())==len(v["members"]) and set(z.namelist())==set(v["members"]),"members")
                            for member,h in sorted(v["members"].items()):
                                raw=z.read(member);req(hashlib.sha256(raw).hexdigest()==h,"member digest")
                                row=json.loads(raw);s=row["state"];k=prev["epoch"]+1
                                req(member==f"row{k:04d}.json" and row["step"]==s["epoch"]==k and row["before"]==digest(prev) and row["owner"]==digest(s),"row chain")
                                q=row["metrics"];rain=(720 if 61<=k<=120 else 540 if 181<=k<=240 else 0)/3.6e6*.1*900
                                req(abs(q["rain_m3"]-rain)<=1e-12 and abs(s["ledger"]["rain"]-prev["ledger"]["rain"]-rain)<=1e-10,"rain forcing")
                                outflow=q["out_m3"];req(math.isfinite(outflow) and outflow>=0 and abs(s["ledger"]["out"]-prev["ledger"]["out"]-outflow)<=1e-10,"out ledger")
                                g=row["gravity"];gv,gh=g["volume"],g["heat"];req(math.isfinite(gv) and math.isfinite(gh) and gv>=0 and gh>=0,"gravity finite")
                                if arm=="fixed":req(gv==gh==0 and row["native_state"]==s,"gravity disabled")
                                if k==1:first[arm]=row["native_owner"];req(first[arm]==digest(row["native_state"]),"native identity")
                                vol+=gv;heat+=gh
                                if k>1:vol_after1+=gv
                                frame=tr.frame(s,p,top,tracker);frame.update(owner=row["owner"],out=outflow,rain_m3=rain,gravity_m3=gv)
                                births.extend({"epoch":k,"id":c["id"]} for c in frame["components"] if c["strict_birth"])
                                write(frame);window.add(frame,outflow);prev=s;n+=1;totals[0]+=1
                    cp=cp_read(folder/"checkpoint.json",ref);req(cp["state"]==prev and cp["law"]==cps[arm]["law"],"phase final")
                req(n==240 and prev["epoch"]==240,"complete trajectory")
            wr=window.report();req(window.count==60,"window frames")
            res["cases"][arm]={"rows":n,"initial_capacity":initial["capacity"],"final_capacity":frame["capacity"],"strict_births":tracker.births,"birth_events":births,"events":tracker.events,"window":wr,"gravity_volume_m3":vol,"gravity_after_first_m3":vol_after1,"gravity_heat_J":heat}
            save(out/"partial.json",res)
        req(first["live"]==first["fixed"],"first native paired")
        req(totals==[480,22,60609291],"population")
        a=res["cases"]["live"]["window"]["qualifying"];b=res["cases"]["fixed"]["window"]["qualifying"]
        res.update(status="differential_screen_positive" if a and not b else "both_positive" if a and b else "fixed_only" if b else "neither",rows=totals[0],zip_count=totals[1],zip_bytes=totals[2],first_native_equal=True,window_type="rain_181_240",live_qualifying=len(a),fixed_qualifying=len(b))
    except Exception as e:
        res["error"]=str(e);(out/"error.log").write_text(traceback.format_exc())
    res["wall_s"]=time.monotonic()-t
    if "inputs" in locals():save(out/"inputs.json",inputs)
    save(out/"result.json",res)
    req(res["status"]!="inconclusive","inconclusive")
if __name__=="__main__":run(pathlib.Path(sys.argv[1]).resolve())
