"""SR09C P0 retention fixture and publication inventory; zero physical advances."""
import io,json,pathlib,re,sys,tempfile,zipfile
import numpy as np
import wl_sr09c_archive as arc

PATTERN=re.compile(r"(row|capture|scalars|failure|error)(\d{3})\.(json|npz|log)")
LABELS=("live","no_sediment","observed","replay")
def req(ok,msg):
    if not ok:raise ValueError(msg)
def inventory(out):
    """Fail closed if indexed bytes and durable spool differ. List unindexed chunks."""
    out=pathlib.Path(out);expected={}
    for label in LABELS:
        folder=out/label
        if folder.is_dir():
            for p in sorted(folder.iterdir()):
                if p.is_file() and PATTERN.fullmatch(p.name):
                    expected[str(p.relative_to(out))]=p.read_bytes()
    actual=arc.verify(out)
    req(actual==expected,"spool/index byte or population mismatch")
    idx=arc.index(out);packed=out/"packed"
    indexed=set(idx["chunks"])
    orphans=sorted(p.name for p in packed.iterdir() if p.is_file() and p.name not in indexed|{"index.json"}) if packed.exists() else []
    return {"members":len(actual),"chunks":sorted(indexed),"orphans":orphans,
            "member_sha256":{k:arc.sha(v) for k,v in sorted(actual.items())}}
def rejects(fn,label):
    try:fn()
    except (ValueError,OSError,EOFError,zipfile.BadZipFile):return label
    raise AssertionError("unexpected acceptance: "+label)
def add(out,k):
    folder=out/"live";folder.mkdir(exist_ok=True)
    arc.save(folder/f"row{k:03d}.json",{"step":k,"synthetic":True})
    b=io.BytesIO();np.savez_compressed(b,fixed=np.arange(8,dtype=np.float64),varying=np.array([k],dtype=np.int64))
    arc.atomic(folder/f"capture{k:03d}.npz",b.getvalue())
    arc.save(folder/f"scalars{k:03d}.json",{"synthetic":float(k)})
def interrupt(out,phase):
    try:arc.pack_pending(out,"live",phase)
    except RuntimeError as e:req(str(e)=="fixture interrupted "+phase.replace("_"," "),"unexpected interruption")
    else:raise AssertionError("interruption absent")
def main(report):
    checks=[]
    with tempfile.TemporaryDirectory(prefix="sr09c-p0-") as d:
        root=pathlib.Path(d);out=root/"spool";out.mkdir()
        for k in range(1,11):add(out,k)
        arc.pack_pending(out,"live")
        prefix=arc.verify(out);idx0=arc.index(out)
        req(len(prefix)==30 and len(idx0["chunks"])==1,"initial prefix")
        checks.append("prefix_exact")
        add(out,11);interrupt(out,"before_index")
        req(arc.index(out)==idx0 and arc.verify(out)==prefix,"prefix altered before index")
        checks.append(rejects(lambda:inventory(out),"unindexed_spool_rejected"))
        orphan_before=sorted(p.name for p in (out/"packed").iterdir() if p.name not in set(idx0["chunks"])|{"index.json"})
        req(bool(orphan_before),"missing orphan diagnostic")
        arc.pack_pending(out,"live")
        a=inventory(out);req(a["members"]==33 and all(arc.verify(out)[k]==v for k,v in prefix.items()),"recover before index")
        checks.append("recover_before_index")
        add(out,12);interrupt(out,"after_index")
        b=inventory(out);req(b["members"]==36 and all(arc.verify(out)[k]==v for k,v in prefix.items()),"recover after index")
        after=arc.index(out);arc.pack_pending(out,"live");req(arc.index(out)==after,"non-idempotent recovery")
        checks.append("recover_after_index")
        # Force codec exception to exercise standard ZIP fallback without altering production codec.
        add(out,13);old=arc.encode
        def fail(*a,**k):raise ValueError("fixture forced codec failure")
        try:
            arc.encode=fail;arc.pack_pending(out,"live")
        finally:arc.encode=old
        req(any(r["codec"]=="zip" and "fixture forced codec failure" in r["fallback"] for r in arc.index(out)["chunks"].values()),"fallback absent")
        expected=arc.verify(out);req(len(expected)==39,"fallback population")
        checks.append("zip_fallback_exact")
        dest=root/"restored";req(arc.restore(out,dest)==39 and all((dest/k).read_bytes()==v for k,v in expected.items()),"restore exact")
        checks.append("restore_exact")
        idx=out/"packed/index.json";saved=idx.read_bytes();idx.unlink()
        checks.append(rejects(lambda:inventory(out),"missing_index_rejected"));arc.atomic(idx,saved)
        name=next(iter(arc.index(out)["chunks"]));p=out/"packed"/name;raw=p.read_bytes()
        p.unlink();checks.append(rejects(lambda:inventory(out),"missing_chunk_rejected"));arc.atomic(p,raw)
        for label,damaged in (("truncated_chunk_rejected",raw[:-1]),("corrupt_chunk_rejected",bytes([raw[0]^1])+raw[1:])):
            arc.atomic(p,damaged);checks.append(rejects(lambda:inventory(out),label));arc.atomic(p,raw)
        member=out/"live/row001.json";v=member.read_bytes()
        arc.atomic(member,v+b" ");checks.append(rejects(lambda:inventory(out),"changed_indexed_spool_rejected"));arc.atomic(member,v)
        member.unlink();checks.append(rejects(lambda:inventory(out),"missing_indexed_spool_rejected"));arc.atomic(member,v)
        final=inventory(out);req(final["members"]==39 and arc.verify(out)==expected,"final identity")
        # Orphans are explicitly reported and must not enter publication inventory.
        arc.atomic(out/"packed/orphan.fixture",b"not indexed")
        orphan=inventory(out);req("orphan.fixture" in orphan["orphans"] and "orphan.fixture" not in orphan["chunks"],"orphan listing")
        checks.append("orphan_excluded_from_inventory")
        result={"status":"passed","physical_advances":0,"checks":checks,"orphan_before_index":orphan_before,"publication_inventory":orphan}
    arc.save(pathlib.Path(report),result);print(json.dumps(result),flush=True)
if __name__=="__main__":
    main(sys.argv[1])
