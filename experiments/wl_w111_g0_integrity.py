"""Zero physical steps: verify consumed fixtures against pinned archival manifests."""
import hashlib,json,pathlib,re
import wl_w111_projection as p
FIX=pathlib.Path(__file__).resolve().parents[1]/"evidence/W11/W11_1/fixtures"
PINS={"W6.5":"d4f0deb9f8a6e704eb1292d9d0b87a1dfe126e4e","W9.1":"b102f299415163657f6a3eb4a52a5a95cb1e8f24","W9.3":"ec4c5698822914b2c31f586811d0eb7f6c37fc8b","W10.1-R":"cced783798c30488d883d45f147d79744f6762d8"}
ROOTS={"W6.5":"evidence/W6/W6_5","W9.1":"evidence/W9/W9_1","W9.3":"evidence/W9/W9_3","W10.1-R":"evidence/W10/W10_1"}
CP={"W6.5":{0:"fresh/checkpoint.json",120:"CP120.json",240:"operational/checkpoint.json"},"W9.3":{0:"fresh/checkpoint.json",1200:"CP1200.json",2370:"CP2370.json",2400:"CP2400.json"},"W10.1-R":{0:"R-init/checkpoint.json",210:"R-1/checkpoint.json",240:"R-2/checkpoint.json"}}
INDEX={"W6.5":[("W6.5","science")],"W9.3":[("W9.1","event-1"),("W9.1","event-2"),("W9.1","event-3")],"W10.1-R":[("W10.1-R","R-1"),("W10.1-R","R-2")]}
ROWS={"W6.5":1,"W9.3":2371,"W10.1-R":211}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def run():
    manifests={}; report={"manifests":{},"profiles":{},"physical_attempts":0}
    for name,pin in PINS.items():
        b=(FIX/name/"manifest.json").read_bytes()
        p.req(blob(b)==pin,"manifest pin "+name)
        m={}
        for line in b.decode().splitlines():
            h,path=line.split("  ",1)
            p.req(re.fullmatch("[0-9a-f]{64}",h) and path not in m and path.startswith(ROOTS[name]+"/") and ".." not in pathlib.PurePosixPath(path).parts,"manifest entry "+path)
            m[path]=h
        manifests[name]=m; report["manifests"][name]={"blob":pin,"entries":len(m)}
    def expect(name,path,b):
        p.req(sha(b)==manifests[name][ROOTS[name]+"/"+path],"manifest hash "+name+"/"+path)
    for name,paths in CP.items():
        d=FIX/name; info={"checkpoints":{},"indexes":{},"zip_digest_links":0};report["profiles"][name]=info
        for k,path in paths.items():
            b=(d/f"{k}.json").read_bytes();expect(name,path,b);v=json.loads(b)
            p.req(v["state"]["epoch"]==v["epoch"]==k and p.digest(v["state"])==v["owner"] and p.digest(v["law"])==v["law_sha256"],"CP integrity "+name)
            info["checkpoints"][str(k)]=sha(b)
        if name=="W6.5":expect(name,"science/checkpoint.json",(d/"240.json").read_bytes())
        if name=="W9.3":expect(name,"world/checkpoint.json",(d/"2400.json").read_bytes())
        rows={}
        for i,(m,folder) in enumerate(INDEX[name]):
            b=(d/f"index{i}.json").read_bytes();expect(m,folder+"/row-index.json",b); info["indexes"][str(i)]=sha(b)
            for zipname,packet in json.loads(b).items():
                p.req(manifests[m][ROOTS[m]+"/"+folder+"/"+zipname]==packet["sha256"] and type(packet["bytes"]) is int and packet["bytes"]>0,"zip digest link "+zipname)
                info["zip_digest_links"]+=1
                for member,h in packet["members"].items():
                    p.req(re.fullmatch("row[0-9]+[.]json",member) and re.fullmatch("[0-9a-f]{64}",h),"row format")
                    k=int(member[3:-5]);p.req(k not in rows,"duplicate row");rows[k]=h
        p.req(sorted(rows)==list(range(1,max(paths)+1)),"row population")
        k=ROWS[name];b=(d/f"row{k:04d}.json").read_bytes();p.req(sha(b)==rows[k],"fixture row hash")
        row=json.loads(b);before=json.loads((d/f"{k-1}.json").read_bytes())
        p.req(row["before"]==before["owner"] and row["step"]==row["state"]["epoch"]==k and row["owner"]==p.digest(row["state"]),"fixture identity")
        if name=="W6.5":
            rb=(d/"receipt1.json").read_bytes();expect(name,"operational/receipts/0001.json",rb);rec=json.loads(rb);body=rec["body"]
            p.req(rec["sha256"]==sha(p.row_bytes(body)) and body["row_sha256"]==sha(b) and body["before"]==row["before"] and body["owner"]==row["owner"] and body["epoch"]==k and body["row_bytes"]==len(b),"receipt identity")
            p.req(row["native_owner"]==p.digest(row["native_state"]),"native identity")
            info["receipt"]=sha(rb)
        info.update(rows=len(rows),fixture_sha256=sha(b))
    report["status"]="pass";return report
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
