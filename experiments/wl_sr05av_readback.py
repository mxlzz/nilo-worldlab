"""SR05AV: audit retained data only; do not run solver or claim complete experiment."""
import hashlib,json,math,pathlib,sys,time,traceback,resource
import numpy as np
SRC=pathlib.Path(sys.argv[1]);P=SRC/"reference";O=pathlib.Path(sys.argv[2])
# Load exactly the original check_case and helpers, without its top-level complete-campaign driver.
original=pathlib.Path(sys.argv[3]);raw=original.read_bytes()
assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()=="663be56a7a56205a536a8823eba65352ff90a9f5"
pre=raw.decode().split("start=time.monotonic()\ntry:",1)[0]
ns={"__name__":"sr05av_readback"};saved=sys.argv[:];sys.argv=[saved[0],str(P),str(SRC/"consumer"),str(O)]
try:exec(compile(pre,str(original),"exec"),ns)
finally:sys.argv=saved
ck=ns["ck"];checks=ns["checks"];metrics=ns["metrics"];scientific=ns["scientific"];read=ns["read"];sha=ns["sha"];check_case=ns["check_case"];start=time.monotonic()
errors={}
try:
    manifest=SRC/"manifest.sha256";rows=manifest.read_text().splitlines();seen=set()
    for line in rows:
        digest,p=line.split("  ",1);n=p.removeprefix("evidence/P2/WL_SR_05AR/");ck("archive_"+n,n!=p and n not in seen and sha(SRC/n)==digest);seen.add(n)
    ck("manifest_exact_members",len(rows)==38 and seen=={str(p.relative_to(SRC)) for p in SRC.rglob("*") if p.is_file() and p!=manifest})
    pr=json.loads((P/"result.json").read_text());reg=json.loads((SRC/"regression.json").read_text())
    ck("retained_population",pr["solves"]==20 and pr["physical_advances"]==0 and pr["status"]=="instrument_or_runtime_failure" and len(list(P.glob("*.npz")))==19)
    ck("producer_owner_controls",len(pr["controls"])==3 and all(pr["controls"].values()))
    ck("regression",reg["status"]=="passed" and reg["solves"]==0 and len(reg["cases"])==3 and all(x["pass"] for x in reg["cases"].values()))
    ck("parents_declared",pr["archives"]=={"E83M1":{"sha256":"72bdd5e390f9026e95f613004c0f98052798faa053dd15cf1da1a8122d7362c1","members":11},"E83M2":{"sha256":"8e3c9d717c959bb9df02cdc05fd6a8caf9d233adbb405e7bf022aa2c6fe72d05","members":9}})
    for stage in ("P","R"):
        o=json.loads((P/(stage+"_owner.json")).read_text());mask=[int(y in (0,5) or x<2 or x>=14 or (stage=="P" and x in (7,8))) for y in range(6) for x in range(16)]
        ck(stage+"_owner",o["mask"]==mask and o["mass_kg"]==[625*i for i in mask] and sum(o["mass_kg"])+o["removed_kg"]==35000 and o["removed_kg"]==(0 if stage=="P" else 5000) and o["ids"]==list(range(96)))
        cases=pr["cases"][stage];ck(stage+"_population",set(cases)=={"U0","U1","U2","U3","U4","A1","A2","S1","S2"})
        metrics[stage]={}
        for k,m in cases.items():
            key=stage+"_"+k
            try:
                file=P/(key+".npz");ck(key+"_hash",sha(file)==m["file_sha"]);a=read(file);metrics[stage][k]=check_case(key,a,o,m)
                if k[0] in "AS":
                    parent=read(P/(stage+"_"+m["parent"]+".npz"));n=len(parent["eta"]);j=math.ceil(.2*n)
                    if k[0]=="A":expected=np.lexsort((np.arange(n),-parent["eta"]))[:j]
                    else:
                        c=parent["centroid"];order=np.lexsort((np.arange(n),c[0],c[1]));expected=order[np.floor((np.arange(j)+.5)*n/j).astype(int)]
                    ck(key+"_marks",np.array_equal(a["marks"],expected) and a["marks"].tolist()==m["marked"])
            except Exception as ex:errors[key]=repr(ex);ck(key+"_exception",False)
        if stage=="R":
            try:
                file=P/"zero.npz";ck("zero_hash",sha(file)==pr["zero"]["file_sha"]);metrics["zero"]=check_case("zero",read(file),o,pr["zero"])
            except Exception as ex:errors["zero"]=repr(ex);ck("zero_exception",False)
        if set(metrics[stage])!=set(cases):continue
        ref=metrics[stage]["U4"];names=("mid_m","compliance_J","rms_sigma_xx_Pa");positive=all(metrics[stage][k][n]>0 for k in cases for n in names)
        err={k:[abs(v[n]-ref[n])/abs(ref[n]) if ref[n]!=0 else 1e100 for n in names] for k,v in metrics[stage].items()}
        en={k:max(x/y for x,y in zip(v,(.02,.02,.05))) for k,v in err.items()};dof={k:v["dofs"] for k,v in metrics[stage].items()}
        scientific[stage]={"positive_metrics":positive,"reference_converged":all(x<=y for x,y in zip(err["U3"],(.01,.01,.02))),"accuracy":all(x<=y for x,y in zip(err["A2"],(.02,.02,.05))),"errors":err,"normalized_errors":en,"dof_ratio":dof["A2"]/dof["S2"],"trajectory_dof_ratio":sum(dof[k] for k in ("U1","A1","A2"))/sum(dof[k] for k in ("U1","S1","S2")),"fine_dof_ratio":dof["A2"]/dof["U4"],"improve_U1":en["U1"]>0 and en["A2"]<=.8*en["U1"],"improve_S2":en["S2"]>0 and en["A2"]<=.8*en["S2"]}
    if "P" in scientific and "R" in scientific:
        s=scientific["R"];scientific["causal_support"]=metrics["R"]["U4"]["mid_m"]>=2*metrics["P"]["U4"]["mid_m"];scientific["comparable"]=.8<=s["dof_ratio"]<=1.25 and .8<=s["trajectory_dof_ratio"]<=1.25
    status="retained_evidence_verified_only" if all(checks.values()) and not errors else "retained_evidence_review_required"
except Exception as e:
    traceback.print_exc();errors["driver"]=repr(e);ck("driver_exception",False);status="retained_evidence_review_required"
out={"status":status,"original_campaign":"inconclusive_and_instrument_failure","missing":{"patch":"aborted before archive","consumer":"not executed","replay":"not verified"},"checks":checks,"metrics":metrics,"scientific":scientific,"errors":errors,"physical_advances":0,"solves":0,"wall_s":time.monotonic()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
O.write_text(json.dumps(out,indent=2,sort_keys=True,allow_nan=False)+"\n");print(json.dumps({"status":status,"checks":len(checks),"failed":[k for k,v in checks.items() if not v],"errors":errors}));sys.exit(not all(checks.values()))
