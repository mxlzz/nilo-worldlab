"""SR09C retention feasibility: exact archived bytes, zero physical advances.
Compare standard solid LZMA packing with content-addressed NPY dictionaries.
No physical solver, no changes to archived inputs, no new compressed copies committed.
"""
import hashlib,io,json,lzma,pathlib,struct,sys,time,zipfile,resource
import numpy as np
def req(x,m):
    if not bool(x):raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def encode(files,arrays=True):
    pool={};records={};narrays=0;fallback=0
    def put(b):
        k=sha(b)
        if k in pool:req(pool[k]==b,"hash collision")
        else:pool[k]=b
        return k
    for name,b in files.items():
        if arrays and name.endswith(".npz"):
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                names=z.namelist()
                req(z.testzip() is None and len(names)==len(set(names)),"NPZ CRC/names")
                # Standard NPZ writer: verify byte exact reconstruction; otherwise preserve original bytes.
                raw={n:z.read(n) for n in names}
            arr={n[:-4]:np.load(io.BytesIO(v),allow_pickle=False) for n,v in raw.items()}
            f=io.BytesIO();np.savez_compressed(f,**arr)
            if f.getvalue()==b:
                records[name]={"kind":"npz","keys":[[n,put(v)] for n,v in raw.items()],"sha":sha(b),"size":len(b)}
                narrays+=len(raw)
                continue
            fallback+=1
        records[name]={"kind":"raw","key":put(b),"sha":sha(b),"size":len(b)}
    header=canonical({"version":1,"records":records,"pool":[[k,len(v)] for k,v in pool.items()]})
    payload=struct.pack("<Q",len(header))+header+b"".join(pool.values())
    return lzma.compress(payload,preset=1),{"unique_blobs":len(pool),"npz_arrays":narrays,"fallback_npz":fallback}
def decode(blob):
    raw=lzma.decompress(blob);n=struct.unpack("<Q",raw[:8])[0];head=json.loads(raw[8:8+n]);off=8+n;pool={}
    req(head["version"]==1,"version")
    for k,size in head["pool"]:
        b=raw[off:off+size];off+=size
        req(len(b)==size and sha(b)==k and k not in pool,"pool integrity")
        pool[k]=b
    req(off==len(raw),"payload length")
    out={}
    for name,r in head["records"].items():
        if r["kind"]=="raw":b=pool[r["key"]]
        elif r["kind"]=="npz":
            a={n[:-4]:np.load(io.BytesIO(pool[k]),allow_pickle=False) for n,k in r["keys"]}
            f=io.BytesIO();np.savez_compressed(f,**a);b=f.getvalue()
        else:raise ValueError("record kind")
        req(len(b)==r["size"] and sha(b)==r["sha"],"reconstructed bytes "+name)
        out[name]=b
    return out
def main(out):
    start=time.monotonic();out.mkdir(parents=True,exist_ok=True);reports=[]
    for seed in (26061203,26061204):
        root=pathlib.Path(f"evidence/P2/WL_SR_09A_E_{seed}")
        mf=read(root/"archive_manifest.json")
        for name,meta in sorted(mf.items()):
            b=(root/name).read_bytes();req(len(b)==meta["bytes"] and sha(b)==meta["sha256"],"archive")
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                req(z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(meta["members"]),"archive member names")
                files={n:z.read(n) for n in z.namelist()}
            for n,v in files.items():req(len(v)==meta["members"][n]["bytes"] and sha(v)==meta["members"][n]["sha256"],"member "+n)
            r={"seed":seed,"archive":name,"original_bytes":len(b),"members":len(files)}
            for mode,arrays in (("solid_raw",False),("dedup_npy",True)):
                t=time.monotonic();packed,info=encode(files,arrays);enc=time.monotonic()-t;t=time.monotonic();restored=decode(packed);dec=time.monotonic()-t
                req(restored==files,"exact reconstruction "+name)
                r[mode]={"bytes":len(packed),"encode_s":enc,"decode_s":dec,**info}
            reports.append(r);(out/"chunks.json").write_text(json.dumps(reports,indent=2)+"\n")
            print(seed,name,r["original_bytes"],r["solid_raw"]["bytes"],r["dedup_npy"]["bytes"],flush=True)
    totals={mode:{"bytes":sum(r[mode]["bytes"] for r in reports),"encode_s":sum(r[mode]["encode_s"] for r in reports),"decode_s":sum(r[mode]["decode_s"] for r in reports),"max_bytes":max(r[mode]["bytes"] for r in reports)} for mode in ("solid_raw","dedup_npy")}
    old=sum(r["original_bytes"] for r in reports)
    for m in totals.values():m["ratio"]=m["bytes"]/old;m["projected_1022_bytes"]=m["bytes"]/392*1022
    res={"status":"complete","physical_advances":0,"archives":len(reports),"members":sum(r["members"] for r in reports),"original_bytes":old,"alternatives":totals,"exact_members_both":sum(r["members"] for r in reports),"dedup_npy_arrays":sum(r["dedup_npy"]["npz_arrays"] for r in reports),"fallback_npz":sum(r["dedup_npy"]["fallback_npz"] for r in reports),"wall_s":time.monotonic()-start,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (out/"result.json").write_text(json.dumps(res,indent=2)+"\n");print(json.dumps(res,indent=2),flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
