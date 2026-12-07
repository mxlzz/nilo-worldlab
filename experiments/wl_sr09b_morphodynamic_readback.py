"""SR09B retrospective paired morphodynamics. Reads archives only; no physics imports."""
import hashlib,json,math,pathlib,sys,time,zipfile
import numpy as np
def req(v,m):
    if not bool(v):raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def digest(x):return sha(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode())
def main(out):
    start=time.monotonic();out.mkdir(parents=True,exist_ok=True)
    results={};series=[];spatial=[];members=archives=0
    for seed in (26061203,26061204):
        root=pathlib.Path(f"evidence/P2/WL_SR_09A_E_{seed}")
        mf=read(root/"archive_manifest.json");data={}
        for name,meta in mf.items():
            p=root/name;b=p.read_bytes();req(len(b)==meta["bytes"] and sha(b)==meta["sha256"],"archive "+name)
            with zipfile.ZipFile(p) as z:
                req(z.testzip() is None and len(z.namelist())==len(set(z.namelist())) and set(z.namelist())==set(meta["members"]),"zip names/CRC")
                for n,info in meta["members"].items():
                    raw=z.read(n);req(len(raw)==info["bytes"] and sha(raw)==info["sha256"],"member "+n);req(n not in data,"duplicate member "+n)
                    data[n]=raw
                members+=len(meta["members"])
            archives+=1
        get=lambda n:json.loads(data[n])
        ref=get("preflight.json");P=ref["params"];ini=ref["state"];req(digest(ini)==ref["owner"] and digest(P)==ref["params_sha256"],"reference")
        req(P["seed"]==seed,"seed")
        c=np.zeros(len(P["z0"]),bool);c[P["core"]]=True;t=np.array(P["tail"]);h=np.array(P["head"]);A=P["A_m2"];phi=P["phi"];dx=P["dx_m"]
        arr=lambda x:np.asarray(x,float)
        z=lambda s:(arr(s["Mu"])+arr(s["Ms"])).sum(axis=1)/((1-phi)*A)
        mx=lambda x:float(np.max(np.abs(x)))
        modes={}
        for mode in ("pulse","no_rain"):
            rows={lab:{k:get(f"{lab}/row{k:03d}.json") for k in range(1 if lab==mode else 31,61)} for lab in (mode,mode+"_K0")}
            x,y=rows[mode],rows[mode+"_K0"];parent=x[30]["state"]
            req(get(mode+"_K0/initial.json")==parent,"fork")
            prev=x[30]["owner"]
            for k in range(31,61):
                req(y[k]["before"]==prev and digest(y[k]["state"])==y[k]["owner"],"K0 chain");prev=y[k]["owner"]
            prev=x[30]["owner"]
            for k in range(31,61):
                req(x[k]["before"]==prev and digest(x[k]["state"])==x[k]["owner"],"active chain");prev=x[k]["owner"]
            dz0=z(parent);dzini=z(ini);sum_g=[0.,0.];sum_abs_link=0.;cum=np.zeros((len(t),2));cum_abs=np.zeros((len(t),2));first={};last_dz=np.zeros(len(c))
            max_incidence=0.;max_pair_z=0.
            for k in range(31,61):
                a,b=x[k],y[k];sa,sb=a["state"],b["state"];za,zb=z(sa),z(sb);dd=za-zb
                qa,qb=arr(sa["q"]),arr(sb["q"]);rawa,rawb=arr(a["raw_fs_m3"]),arr(b["raw_fs_m3"])
                ca,cb=arr(a["accepted_class_m3"]),arr(b["accepted_class_m3"])
                fa=np.sign(rawa)[:,None]*ca;fb=np.sign(rawb)[:,None]*cb;df=fa-fb;cum+=df;cum_abs+=np.abs(df);sum_abs_link+=float(np.abs(df).sum());sum_g[0]+=float(ca.sum());sum_g[1]+=float(cb.sum())
                dmu=arr(sa["Mu"])-arr(sb["Mu"]);inc=np.zeros_like(dmu);np.add.at(inc,t,-cum);np.add.at(inc,h,cum)
                res=mx(dmu-inc);max_incidence=max(max_incidence,res)
                req(res<=1e-10,"paired sediment incidence")
                max_pair_z=max(max_pair_z,mx(dd[c]))
                vals={"q_m2s":mx(qa-qb),"raw_sed_m3":mx(rawa-rawb),"accepted_signed_m3":mx(df),"Mu_class_m3":mx(dmu[c]),"z_m":mx(dd[c])}
                for key,v in vals.items():
                    if v>0 and key not in first:first[key]={"epoch":k,"max":v}
                series.append({"seed":seed,"mode":mode,"epoch":k,**vals,"active_dz_since_fork_m":mx((za-dz0)[c]),"K0_dz_since_fork_m":mx((zb-dz0)[c]),"paired_incidence_residual_m3":res})
                last_dz=dd
            a,b=x[60]["state"],y[60]["state"];dmu=arr(a["Mu"])-arr(b["Mu"]);za,zb=z(a),z(b);dd=za-zb;maxid=int(np.argmax(np.abs(dd)*c));den=mx((za-dz0)[c]);totalden=mx((za-dzini)[c])
            # Spatial gradient perturbation on core-core links, independent of static routing thresholds.
            inner=c[t]&c[h];dgrad=(dd[h]-dd[t])/dx
            g0=(dz0[h]-dz0[t])/dx;ga=(za[h]-za[t])/dx;gb=(zb[h]-zb[t])/dx
            flips=inner&(np.sign(ga)!=np.sign(gb));changed=np.count_nonzero(dd[c])
            # Descriptive ranking/steepest descent topology, including ties explicitly.
            def downhill(zz):
                choices={}
                for i in P["core"]:
                    adjacent=[int(h[l] if t[l]==i else t[l]) for l in np.flatnonzero((t==i)|(h==i)) if c[h[l] if t[l]==i else t[l]]]
                    drops=[zz[i]-zz[j] for j in adjacent];v=max([0.]+drops)
                    choices[i]=sorted([j for j,d in zip(adjacent,drops) if d==v and v>0])
                return choices
            da,db=downhill(za),downhill(zb)
            maxlink=int(np.argmax(np.abs(cum).sum(axis=1)))
            r={"first_nonzero_descriptive":first,"active_gross_solid_post_m3":sum_g[0],"K0_gross_solid_post_m3":sum_g[1],"difference_gross_solid_m3":sum_g[0]-sum_g[1],"sum_abs_paired_link_class_transfer_m3":sum_abs_link,"max_cumulative_link_class_difference_m3":mx(cum),"max_link":maxlink,"max_pair_z_over_window_m":max_pair_z,"final_max_pair_z_m":mx(dd[c]),"final_rms_pair_z_m":float(np.sqrt(np.mean(dd[c]**2))),"final_mean_abs_pair_z_m":float(np.mean(np.abs(dd[c]))),"max_node":maxid,"final_pair_Mu_L1_by_class_m3":np.abs(dmu[c]).sum(axis=0).tolist(),"final_pair_Mu_max_by_class_m3":np.max(np.abs(dmu[c]),axis=0).tolist(),"active_max_dz_since_fork_m":den,"K0_max_dz_since_fork_m":mx((zb-dz0)[c]),"active_max_dz_since_epoch0_m":totalden,"pair_to_active_post_max_ratio":mx(dd[c])/den if den else None,"pair_to_grid_spacing_ratio":mx(dd[c])/dx,"initial_core_relief_range_m":float(np.ptp(dzini[c])),"changed_core_nodes_exact":int(changed),"core_core_gradient_delta_max":mx(dgrad[inner]),"core_core_gradient_sign_disagreements":int(flips.sum()),"steepest_downhill_core_neighbor_disagreements":sum(da[i]!=db[i] for i in da),"paired_incidence_max_residual_m3":max_incidence,"water_export_difference_m3":a["ledger"]["out"]-b["ledger"]["out"],"solid_export_m3":0.,"note":"retrospective descriptive, not confirmation of functional threshold; no routing solver"}
            modes[mode]=r
            for i in P["core"]:spatial.append({"seed":seed,"mode":mode,"node":i,"x_m":(i%17)*dx,"y_m":(i//17)*dx,"delta_z_m":float(dd[i]),"delta_coarse_m3":float(dmu[i,0]),"delta_fine_m3":float(dmu[i,1]),"active_z_m":float(za[i]),"K0_z_m":float(zb[i])})
        results[str(seed)]=modes
    report={"status":"complete","physical_advances":0,"archives":archives,"members":members,"paired_steps":len(series),"results":results,"wall_s":time.monotonic()-start}
    for name,v in (("result.json",report),("series.json",series),("spatial.json",spatial)):(out/name).write_text(json.dumps(v,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report,indent=2),flush=True)
if __name__=="__main__":main(pathlib.Path(sys.argv[1]))
