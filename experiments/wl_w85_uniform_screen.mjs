// W8.5 retrospective uniform-prolongation screen; node script.mjs reference CP0 CP120 CP240 CP270 CP360 CP480
import fs from 'node:fs';
function req(ok,m){if(!ok)throw Error(m)}
function screen(ref,cp){
 const p=ref.params,s=cp.state,N=p.shape[1],C=new Set(p.core);
 req(N===47&&p.shape[0]===47&&C.size===2025&&p.A_m2===4&&p.phi===.4,"profile");
 req(s.epoch===cp.epoch&&cp.law.params_sha256===ref.params_sha256&&cp.law.parent_owner===ref.owner&&typeof cp.owner==="string"&&cp.owner.length===64,"identity");
 const fields=["H","U","S","E","Mu0","Mu1","Ms0","Ms1","z"];
 const vals=Object.fromEntries(fields.map(k=>[k,Array(N*N).fill(0)]));
 for(const i of C){const [a,b]=s.Mu[i],[c,d]=s.Ms[i];const v=[s.H[i],s.U[i],s.S[i],s.E[i],a,b,c,d,(a+b+c+d)/(p.A_m2*(1-p.phi))];req(v.every(x=>Number.isFinite(x)&&x>=0),"finite stock");fields.forEach((k,j)=>vals[k][i]=v[j]);}
 const groups=[],seen=new Set();
 for(let r=1;r<=44;r+=2)for(let c=1;c<=44;c+=2){const a=r*N+c,b=[a,a+1,a+N,a+N+1];req(b.every(i=>C.has(i)&&!seen.has(i)),"block population");b.forEach(i=>seen.add(i));groups.push(b)}
 const alt=[...C].filter(i=>{const r=Math.floor(i/N),c=i%N;return r%2===1&&c%2===1&&r<45&&c<45}).map(i=>[i,i+1,i+N,i+N+1]).sort((a,b)=>a[0]-b[0]);
 req(groups.length===484&&seen.size===1936&&C.size-seen.size===89&&JSON.stringify(groups)===JSON.stringify(alt),"independent block enumeration");
 const exact=Object.fromEntries(fields.map(k=>[k,0]));let all=0,sensitivity=0,minH=Infinity,maxH=0,minZ=Infinity,maxZ=0;
 for(const g of groups){const range=Object.fromEntries(fields.map(k=>{const v=g.map(i=>vals[k][i]);return [k,Math.max(...v)-Math.min(...v)]}));
 for(const k of fields)if(range[k]===0)exact[k]++;
 if(fields.every(k=>range[k]===0))all++;
 if(fields.filter(k=>!["E","z"].includes(k)).every(k=>range[k]<=1e-12)&&range.E<=1e-6)sensitivity++;
 minH=Math.min(minH,range.H);maxH=Math.max(maxH,range.H);minZ=Math.min(minZ,range.z);maxZ=Math.max(maxZ,range.z);}
 return {epoch:cp.epoch,blocks:groups.length,grouped_cells:seen.size,ungrouped_cells:C.size-seen.size,exact_by_field:exact,exact_all:all,sensitivity_all:sensitivity,min_H_range_m3:minH,max_H_range_m3:maxH,min_z_range_m:minZ,max_z_range_m:maxZ,solid_m3:[...C].reduce((acc,i)=>acc+vals.Mu0[i]+vals.Mu1[i]+vals.Ms0[i]+vals.Ms1[i],0)};
}
function witnesses(){
 const q1=[.01,.03],q2=[.02,.02],q3=[.03,.01],T=[290,310],h=.1,dt=.1,CW=4180000,TR=273.15;
 const sum=x=>x.reduce((a,b)=>a+b,0),quad=q=>sum(q.map(x=>x*x/h)),adv=q=>sum(q.map((x,i)=>x*dt*CW*(T[i]-TR)));
 const a=quad(q1),b=quad(q2),e1=adv(q1),e3=adv(q3),delta=dt*CW*(q1[1]-q1[0])*(T[1]-T[0]);
 req(Math.abs(sum(q1)-sum(q2))<1e-15&&Math.abs(sum(q1)-sum(q3))<1e-15&&a>b&&Math.abs(e1-e3-delta)<1e-8,"witness");
 req([...q1,...q3].every(q=>q*dt<=.1),"donor");
 return {total_discharge_m3_s:sum(q1),quadratic_proxies:[a,b],relative_proxy_difference:(a-b)/b,total_transfer_m3:dt*sum(q1),enthalpies_J:[e1,e3],enthalpy_difference_J:e1-e3,independent_formula_J:delta};
}
const a=process.argv.slice(2);req(a.length===7,'7 inputs');const [ref,...cps]=a.map(p=>JSON.parse(fs.readFileSync(p,'utf8')));req(cps.every((c,i)=>c.epoch===[0,120,240,270,360,480][i]&&c.law_sha256==='de4a9a6e32b4460cde1f9ccfc69fb68c1a35c822ca911ef616fc9bb6e97a013c'),'epoch/law');const snapshots=cps.map(c=>screen(ref,c));req(snapshots.every(s=>Math.abs(s.solid_m3-snapshots[0].solid_m3)<=1e-9),'solid balance');console.log(JSON.stringify({snapshots,witnesses:witnesses()},null,2));
