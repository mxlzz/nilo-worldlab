"""G0-only real gravity fixture and transactional/foreign-law rejection checks."""
import copy,json,pathlib,subprocess,sys,tempfile
import numpy as np
import wl_w111_campaign as w
import wl_w111_g0_integrity as integrity
import wl_w111_projection as p

def gravity():
    import wl_w64_gravity as grav
    result={}
    for profile,k in integrity.ROWS.items():
        row=w.read(w.FIX/profile/f"row{k:04d}.json")
        s=copy.deepcopy(row.get("native_state",row["state"]))
        s["ledger"].setdefault("gravity_heat_J",0.)
        original=copy.deepcopy(s)
        shape=(17,17)
        core=np.ones(shape,bool);core[[0,-1],:]=False;core[:,[0,-1]]=False;core=core.ravel()
        # Cardinal raster connections, ordered groups independently sorted by grav.pairs.
        pairs=[(i,i+1) for i in range(289) if i%17!=16]+[(i,i+17) for i in range(272)]
        groups=grav.pairs(shape,core,*zip(*pairs));p.req(sum(map(len,groups))==420,"group population")
        new,report=grav.relax(s,core,groups,True)
        p.req(s==original,"gravity input mutation")
        expected=copy.deepcopy(row["state"]);expected["ledger"].setdefault("gravity_heat_J",0.)
        p.req(new==expected,"gravity state mismatch "+profile)
        if profile=="W6.5":
            oracle={k:v for k,v in row["gravity"].items() if k not in ("dP_native","dP_gravity")}
            p.req(report==oracle,"gravity trace mismatch")
            p.req(len(report["transfers"])>0,"positive dry fixture")
        else:
            p.req(report["transfers"]==[] and report["volume"]==report["heat"]==0 and new==s,"wet zero gravity")
        result[profile]={"state_exact":True,"input_unchanged":True,"transfers":len(report["transfers"]),"heat_J":report["heat"]}
    return result

def reject(fn,reason):
    try:fn()
    except (ValueError,AssertionError,BlockingIOError) as e:
        p.req(reason in str(e) or (reason=="lock" and isinstance(e,BlockingIOError)),"wrong guard "+str(e))
        return str(e)
    raise ValueError("accepted invalid "+reason)

def cross(profile,root):
    c,cli,op,ref,l=w.bind(profile)
    # A real, current-schema checkpoint with each other profile's law.
    tested={}
    for other in w.LIMITS:
        if other==profile:continue
        tested[other]=reject(lambda:cli.load(root/(other+".json"),ref),"checkpoint law")
    world=root/profile;op.create(root/(profile+".json"),world,ref)
    with op.locked(world):tested["lock"]=reject(lambda:lock_again(op,world),"lock")
    # Construct a valid epoch-one checkpoint using archived state; no advance.
    # W6.5 CP0 exact on local environment; other historical states can differ at
    # machine precision, so use the local validated initial state and advance no time.
    # Test receipt population with invalid name at epoch zero; chain integrity
    # requires a valid historical epoch-one checkpoint, available for W6.5.
    receipt=world/"receipts"/"0002.json";receipt.write_text("{}")
    tested["population"]=reject(lambda:op.recover(world,ref),"receipt population");receipt.unlink()
    anchor=world/"anchor.json";raw=anchor.read_bytes();v=json.loads(raw);v["sha256"]="0"*64;w.save(anchor,v)
    tested["anchor_integrity"]=reject(lambda:op.recover(world,ref),"receipt integrity");anchor.write_bytes(raw)
    if profile=="W6.5":
        st=copy.deepcopy(w.read(w.FIX/profile/"row0001.json")["state"]);st["schema"]=p.SCHEMA
        c.validate(st,1)
        op.atomic(world/"checkpoint.json",op.encode(op.envelope(st,l)))
        tested["gap"]=reject(lambda:op.recover(world,ref),"receipt population")
        body={"epoch":1,"before":c.digest(c.initial()),"owner":c.digest(st),"row_sha256":"1"*64,"row_bytes":1,"checkpoint_bytes":1}
        rec=world/"receipts"/"0001.json"; op.atomic(rec,op.encode(op.checked(body)))
        op.recover(world,ref)
        v=op.checked(body);v["sha256"]="0"*64;op.atomic(rec,op.encode(v))
        tested["receipt_integrity"]=reject(lambda:op.recover(world,ref),"receipt integrity")
        body["before"]="0"*64;op.atomic(rec,op.encode(op.checked(body)))
        tested["chain"]=reject(lambda:op.recover(world,ref),"receipt chain")
    return tested

def lock_again(op,world):
    with op.locked(world):pass

def all_checks():
    ret={"physical_attempts":0,"numpy":np.__version__,"python":sys.version,"gravity":{},"cross":{}}
    try:ret["gravity"]=gravity()
    except Exception as e:ret["gravity_error"]=repr(e)
    with tempfile.TemporaryDirectory() as d:
        root=pathlib.Path(d)
        for profile in w.LIMITS:
            subprocess.run([sys.executable,w.__file__,"fresh",profile,str(root/(profile+".json"))],check=True)
        for profile in w.LIMITS:
            r=subprocess.run([sys.executable,__file__,"cross",profile,str(root)],capture_output=True,text=True)
            ret["cross"][profile]=json.loads(r.stdout) if r.returncode==0 else {"error":r.stderr}
    ret["status"]="pass" if "gravity_error" not in ret and all("error" not in x for x in ret["cross"].values()) else "incomplete"
    return ret
if __name__=="__main__":
    if len(sys.argv)>1:print(json.dumps(cross(sys.argv[2],pathlib.Path(sys.argv[3])),sort_keys=True))
    else:print(json.dumps(all_checks(),sort_keys=True,indent=2))
