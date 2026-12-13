// W8.3 exact W6.8 adaptation. node script.mjs <reference> <CP0> <CP120> <CP240> <CP270> <CP360> <CP480>
import fs from "node:fs";
function screen(ref,cp){
  const p=ref.params,s=cp.state,req=(x,msg)=>{if(!x)throw Error(msg)};
  req(cp.epoch===s.epoch&&cp.law.params_sha256===ref.params_sha256&&cp.law.parent_owner===ref.owner&&typeof cp.owner==="string"&&cp.owner.length===64,"cp identity");
  const N=p.shape[1],core=new Set(p.core),z=s.Mu.map((m,i)=>(m.reduce((a,x)=>a+x,0)+s.Ms[i].reduce((a,x)=>a+x,0))/(p.A_m2*(1-p.phi))),h=s.H.map(v=>v/p.A_m2);
  req(p.core.length===2025&&p.dx_m===2&&p.A_m2===4&&p.upper_thickness_m===.2,"profile");
  req([s.Mu.flat(),s.Ms.flat(),s.H,s.U,s.S].every(a=>a.every(v=>Number.isFinite(v)&&v>=0))&&s.q.every(Number.isFinite),"finite");
  const edges=[],adj=Array.from({length:z.length},()=>[]),edgeMap=new Map(),key=(i,j)=>i<j?i+":"+j:j+":"+i;
  for(let k=0;k<p.tail.length;k++){let i=p.tail[k],j=p.head[k];if(!p.active_surface[k]||!core.has(i)||!core.has(j))continue;req(Math.abs(i-j)===N||Math.abs(i-j)===1&&Math.floor(i/N)===Math.floor(j/N),"D4");let axis=Math.abs(i-j)===N?1:0;req(!edgeMap.has(key(i,j)),"duplicate edge");edges.push([i,j,k,axis]);edgeMap.set(key(i,j),k);adj[i].push([j,k,axis]);adj[j].push([i,k,axis]);}
  req(edges.length===3960,"edge count");
  const a={contacts:0,practical:0,max_contact_m:0,max_exposure_m:0,max_depth_m:0,max_abs_tangential_q_m2s:0,practical_max_abs_tangential_q_m2s:0},b={...a};
  function add(out,i,j,q){let hi=z[i]>z[j]?i:j,lo=hi===i?j:i,gap=z[hi]-z[lo],depth=h[lo],contact=Math.min(gap,depth),exposure=Math.max(0,gap-depth);if(contact>p.film_m&&exposure>0){out.contacts++;out.max_contact_m=Math.max(out.max_contact_m,contact);out.max_exposure_m=Math.max(out.max_exposure_m,exposure);out.max_depth_m=Math.max(out.max_depth_m,depth);out.max_abs_tangential_q_m2s=Math.max(out.max_abs_tangential_q_m2s,q);if(depth>=.01&&exposure>=p.upper_thickness_m){out.practical++;out.practical_max_abs_tangential_q_m2s=Math.max(out.practical_max_abs_tangential_q_m2s,q);}}}
  for(const [i,j,k,axis] of edges){const lo=z[i]>z[j]?j:i;add(a,i,j,Math.max(0,...adj[lo].filter(x=>x[2]!==axis).map(x=>Math.abs(s.q[x[1]]))));}
  let count=0;for(const i of core)for(const d of [1,N]){const j=i+d;if(!core.has(j)||d===1&&Math.floor(i/N)!==Math.floor(j/N))continue;req(edgeMap.has(key(i,j)),"raster edge");count++;const lo=z[i]>z[j]?j:i,perp=d===1?N:1;let q=0;for(const k of [lo-perp,lo+perp]){if(!core.has(k)||perp===1&&Math.floor(k/N)!==Math.floor(lo/N))continue;const l=edgeMap.get(key(lo,k));req(l!==undefined,"raster tangential edge");q=Math.max(q,Math.abs(s.q[l]));}add(b,i,j,q);}
  req(count===3960&&JSON.stringify(a)===JSON.stringify(b),"independent raster agreement");
  return {...a,film_m:p.film_m,max_surface_depth_m:Math.max(...p.core.map(i=>h[i])),surface_water_m3:p.core.reduce((a,i)=>a+s.H[i],0),solid_m3:p.core.reduce((a,i)=>a+s.Mu[i].reduce((u,v)=>u+v,0)+s.Ms[i].reduce((u,v)=>u+v,0),0)};
}
function fixtures(){const v=(gap,h,film=.00001)=>({contact:Math.min(gap,h),exposure:Math.max(0,gap-h),eligible:Math.min(gap,h)>film&&gap>h});if(v(1,0).eligible||v(1,1).eligible||!v(1,.1).eligible||v(0,.1).eligible)throw Error("fixtures");return "dry/filled/partial/flat passed";}
const args=process.argv.slice(2);if(args.length!==7)throw Error("7 inputs");const [ref,...cps]=args.map(p=>JSON.parse(fs.readFileSync(p,"utf8")));const law="de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c";const epochs=[0,120,240,270,360,480];if(!cps.every((cp,i)=>cp.epoch===epochs[i]&&cp.law_sha256===law)||JSON.stringify(cps[0].state)!==JSON.stringify(ref.state)||cps[0].owner!==ref.owner)throw Error("identity");const snapshots=cps.map(cp=>({epoch:cp.epoch,...screen(ref,cp)}));if(!snapshots.every(s=>Math.abs(s.solid_m3-snapshots[0].solid_m3)<=1e-9))throw Error("solid");console.log(JSON.stringify({fixtures:fixtures(),snapshots,selection_pass:snapshots.slice(1).some(s=>s.practical>0)},null,2));
