"""Archive each indexed chunk without repeating decode; full restoration in audit."""
import pathlib,sys,json,shutil
import wl_cf02_archive as arc
from wl_cf02_run import meta_files,copy,req
from wl_cf02_retention_fixture import LABELS,PATTERN
def main(src,dest):
    dest.mkdir(parents=True,exist_ok=True)
    idx=arc.index(src);members={}
    for name,r in idx["chunks"].items():
        p=src/"packed"/name;b=p.read_bytes()
        req(len(b)==r["bytes"] and arc.sha(b)==r["sha256"],"chunk identity")
        copy(p,dest/"packed"/name)
        for n,v in r["members"].items():
            req(n not in members,"duplicate member")
            raw=(src/n).read_bytes();req(len(raw)==v["bytes"] and arc.sha(raw)==v["sha256"],"spool identity "+n)
            members[n]=v["sha256"]
    expected={str(p.relative_to(src)) for label in LABELS if (src/label).is_dir() for p in (src/label).iterdir() if p.is_file() and PATTERN.fullmatch(p.name)}
    if (src/"packed/index.json").exists():copy(src/"packed/index.json",dest/"packed/index.json")
    for p,r in meta_files(src):copy(p,dest/r)
    missing=sorted(expected-set(members))
    arc.save(dest/"publication.json",{"members":members,"chunks":sorted(idx["chunks"]),"unindexed_spool":missing,"orphan_chunks":sorted(p.name for p in (src/"packed").iterdir() if p.is_file() and p.name not in set(idx["chunks"])|{"index.json"}) if (src/"packed").exists() else []})
    req(not missing and set(members)==expected,"incomplete indexed spool")
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:]))
