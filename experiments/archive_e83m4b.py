import hashlib,json,pathlib,zipfile
p=pathlib.Path("evidence/E8/E83M4B");z=p/"e83m4b-network.zip"
sha=lambda b:hashlib.sha256(b).hexdigest()
expected="6421da580778adc4282ae0890433127d844ba8d38b100ed90970b0b9d277d7ba"
assert z.stat().st_size==1320306 and sha(z.read_bytes())==expected
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names=[i.filename for i in f.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==57 and all(not pathlib.PurePosixPath(n).is_absolute() and ".." not in pathlib.PurePosixPath(n).parts for n in names)
    members={n:{"sha256":sha(f.read(n)),"bytes":len(f.read(n))} for n in names}
    r=json.loads(f.read("e83m4b-comparison.json"));a=json.loads(f.read("e83m4b-producer/result.json"));b=json.loads(f.read("e83m4b-consumer/result.json"))
    assert r==json.loads((p/"readback.json").read_text()) and r["producer"]==a and r["consumer"]==b
    assert r["status"]==a["status"]=="passed_limited" and b["status"]=="passed"
    assert sum(len(c["gates"]) for c in a["cases"].values())==33 and all(all(c["gates"].values()) for c in a["cases"].values())
    assert a["cases"]["weak_high"]["first_break_step"]==941 and a["cases"]["weak_high"]["final_components"]==[[1],[2,3,4]]
    assert all(a["cases"][n]["first_break_step"] is None for n in ("weak_low","strong_high"))
    assert f.read("e83m4b-env/head.txt").decode().strip()=="907249e2f1bce39d684e57ce765c2e0e299915d3"
    assert f.read("e83m4b-env/ucx.txt").decode().strip()=="UCX_TLS=self,sm,tcp"
    for i in ("500","1100"):
        n=f"step{i}.restart"
        assert sha(f.read("e83m4b-input/"+n))==a["checkpoints"][i]==b["cases"][i]["digest"]
        assert f.read("e83m4b-input/"+n)==f.read("e83m4b-producer/weak_high/"+n)
        assert r["restart"][i]["all_arrays_exact"] and r["restart"][i]["passed"] and b["cases"][i]["corruption_rejected"]
manifest={"run_id":46637187828,"job_id":142606665713,"artifact_id":15482655658,"zip_sha256":expected,"zip_bytes":z.stat().st_size,"members":members,"reports_equal":True,"restart_exact":True,"scope":"M4b nominal cohesive chain gravitational detachment, no stock transfer or contact","job_log_sha256":sha((p/"job-142606665713.log").read_bytes())}
(p/"archive_manifest.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
print("VERIFIED",len(members),"members; M4b detachment")
