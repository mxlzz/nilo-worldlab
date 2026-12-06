"""P4RJ: read-only dimensional screen; no physical evolution or new owner."""
import csv,hashlib,io,json,math,pathlib,resource,sys,time,traceback,zipfile
import numpy as np
P=pathlib.Path("evidence/P4/P4RI");Z=P/"p4ri-horizon.zip";OUT=pathlib.Path("evidence/P4/P4RJ")
CS=2120000.;CW=4180000.;A=4.;TR=273.15;DT=.1;CE=.0013;DENS=1.2;WIND=2.;PRESSURE=101.325
K=(.25,2.,4.);L={k:math.sqrt(k*24/CS) for k in K}
SAMPLES=(261,315,370,425,480);CASES=("dry","no_mix")
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(f,n):return json.loads(f.read(n))
def qsat(T):
    d=np.asarray(T)-TR;e=.6108*np.exp(17.27*d/(d+237.3));return .622*e/(PRESSURE-.378*e)
def tracehash(tr):
    h=hashlib.sha256()
    for n in sorted(tr):
        a=np.ascontiguousarray(tr[n]);header=json.dumps([n,a.dtype.str,list(a.shape)],separators=(",",":")).encode()
        h.update(len(header).to_bytes(8,"little"));h.update(header);h.update(a.tobytes())
    return h.hexdigest()
def gitblob(p):
    b=pathlib.Path(p).read_bytes();return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def quant(a):return [float(x) for x in np.quantile(a,[0,.25,.5,.75,1])] if len(a) else []
def main():
    OUT.mkdir(parents=True,exist_ok=True);t=time.monotonic();r={"experiment":"P4RJ","physical_advances":0,"status":"running","gates":{},"samples":{},"length_m":L,"source_archive_sha256":sha(Z.read_bytes()),"protocol_commit":"4595e7a9df5363aa0d283e1c7039057a6ac55862"};g=r["gates"];rows=[]
    try:
        pins={"experiments/p4_energy.py":"138748b56755f4aa826f6bd02152f14ce85e2238","experiments/p4_evap.py":"c319b69c23d7a51a60953227d45191fa019024f5","experiments/p4rh_coupled.py":"dc0ae9edfde46ab36d4a1ed361ad34aa0e300579","experiments/p4rg_local.py":"19e0c47260718ca5a113eb7f6ed1a4bba4afa88a","experiments/p4rg_vendor/p4rb_interface.py":"3c0ce103852153854ee06c389a1e968284a08c8b","experiments/p4ra_moisture.py":"c5ef69f4baab8aef23e5a1b81ad1344b8172e960"}
        assert all(gitblob(p)==h for p,h in pins.items());r["source_pins"]=pins;g["source_pins"]=True
        assert Z.stat().st_size==5799256 and r["source_archive_sha256"]=="7a70e054704d993fa0da2c895948e4a20b57e49bb1f7551ee7ce132031fa4867"
        with zipfile.ZipFile(Z) as f:
            names=[n for n in f.namelist() if not n.endswith("/")];assert len(names)==len(set(names))==102 and f.testzip() is None
            m=json.loads((P/"archive_manifest.json").read_text());assert set(names)==set(m["members"]) and all(sha(f.read(n))==m["members"][n]["sha256"] and len(f.read(n))==m["members"][n]["bytes"] for n in names)
            rep=read(f,"p4ri-comparison.json");assert rep==json.loads((P/"readback.json").read_text()) and rep["status"]=="completed_limited" and rep["restart_exact"] and json.loads((P/"supplemental_audit.json").read_text())["status"]=="passed"
            g["archive"]=True
            for case in CASES:
                folder="p4ri-producer/"+case;rr=read(f,folder+"/rows.json")
                for k in SAMPLES:
                    path=f"{folder}/step{k}/";m=read(f,path+"manifest.json");s=read(f,path+"sidecar.json");row=rr[k-261]
                    assert row["step"]==k and m==rep["producer"]["cases"][case]["snapshots"][str(k)] and m["owner"]==row["owner"] and m["epoch"]==s["epoch"]==k and m["version"]==s["version"]=="P4RH-v1"
                    assert sha(f.read(path+"territory.nc"))==m["territory_sha256"] and sha(f.read(path+"sidecar.json"))==m["sidecar_sha256"]
                    with np.load(io.BytesIO(f.read(f"{folder}/step{k}.npz")),allow_pickle=False) as z:tr={n:z[n].copy() for n in z.files}
                    th=tracehash(tr);assert th==row["trace_sha256"]
                    ids=np.asarray(s["air"]["ids"],dtype=int);D=np.asarray(s["air"]["D"]);assert len(ids)==len(set(ids))==225 and np.all(D==.6) and s["ce"]==CE
                    V,W,H,E=(tr[n][ids] for n in ("V","W","H_before_evap","E_before_exchange"));mass=tr["exchange_mass"];v=tr["exchange_v_before_mix"]-mass
                    assert all(np.all(np.isfinite(x)) for x in (V,W,H,E,v)) and np.all(V>0) and np.all(W>=0) and np.all(H>=0) and np.all(v>=-1e-12)
                    C=CS*V+CW*(W+H);T=TR+E/C;q=v/(D+v);margin=qsat(T)-q;prop=DENS*CE*WIND*A*DT*margin
                    terr=float(np.max(np.abs(T-tr["exchange_surface_T"])));perr=float(np.max(np.abs(prop-tr["exchange_proposal"])))
                    assert terr<=1e-10 and perr<=1e-12 and np.all((T>TR)&(T<373.15)) and np.all((q>=-1e-12)&(q<1))
                    wet=1000*H>4e-5;assert np.all(C/C==1)
                    proxies={j:CS*np.minimum(V,A*L[j])+CW*(W+H) for j in K};ratio={j:C/proxies[j] for j in K}
                    assert np.all(ratio[4.]>=1) and np.all(ratio[4.]<=ratio[2.]) and np.all(ratio[2.]<=ratio[.25])
                    inside=(q>qsat(TR))&(q<qsat(373.15));tc=np.full(len(ids),np.nan)
                    x=np.log((q[inside]*PRESSURE/(.622+.378*q[inside]))/.6108);tc[inside]=TR+237.3*x/(17.27-x)
                    assert np.all(np.abs(qsat(tc[inside])-q[inside])<=1e-12)
                    below=inside&(tc<T);gap=T-tc
                    res={"wet":int(wet.sum()),"T_K":quant(T),"margin":quant(margin),"solid_equiv_m":quant(V/A),"bulk_capacity_J_K":quant(C),"ratio_wet":{str(j):quant(ratio[j][wet]) for j in K},"ratio_ge2_wet_count_k4":int(np.count_nonzero(wet&(ratio[4.]>=2))),"ratio_ge2_wet_fraction_k4":float(np.mean(ratio[4.][wet]>=2)) if wet.any() else None,"crossing_in_domain":int(inside.sum()),"crossing_below_surface":int(below.sum()),"crossing_below_domain":int(np.count_nonzero(q<=qsat(TR))),"gap_K":quant(gap[below]),"hypothetical_bulk_J":quant((C*gap)[below]),"hypothetical_proxy_k4_J":quant((proxies[4.]*gap)[below]),"T_error_K":terr,"proposal_error_kg":perr,"trace_sha256":th}
                    r["samples"][f"{case}-{k}"]=res
                    for i,n in enumerate(ids):
                        rows.append([case,k,int(n),bool(wet[i]),float(V[i]),float(W[i]),float(H[i]),float(E[i]),float(v[i]),float(T[i]),float(q[i]),float(margin[i]),float(C[i]),*[float(ratio[j][i]) for j in K],float(tc[i]) if inside[i] else None,float(gap[i]) if inside[i] else None,float(C[i]*gap[i]) if below[i] else None,float(proxies[4.][i]*gap[i]) if below[i] else None])
                    assert tracehash(tr)==th
            g["all_samples"]=len(rows)==2250 and len(r["samples"])==10
            g["reconstruction_and_controls"]=True;g["source_unchanged"]=sha(Z.read_bytes())==r["source_archive_sha256"]
        vals=[s["ratio_ge2_wet_fraction_k4"] for s in r["samples"].values()]
        r["H1_J"]="inconclusive" if None in vals else "supported" if min(vals)>=.5 else "not_supported"
        r["status"]="completed_limited" if all(g.values()) and r["H1_J"]!="inconclusive" else "inconclusive"
    except Exception as e:traceback.print_exc();r.update(status="instrument_or_guard_failure",error=repr(e))
    finally:
        r.update(rows=len(rows),wall_s=time.monotonic()-t,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        with (OUT/"cells.csv").open("w",newline="") as f:
            w=csv.writer(f);w.writerow(["case","step","id","wet","V_m3","W_m3","H_m3","E_J","v_pre_kg","T_K","q","margin_q","C_bulk_J_K","ratio_k025","ratio_k2","ratio_k4","T_cross_K","gap_K","hypothetical_bulk_J","hypothetical_proxy_k4_J"]);w.writerows(rows)
        r["cells_sha256"]=sha((OUT/"cells.csv").read_bytes());(OUT/"result.json").write_text(json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n")
        print("WORLD_P4RJ_JSON "+json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
    return int(r["status"]!="completed_limited")
if __name__=="__main__":sys.exit(main())
