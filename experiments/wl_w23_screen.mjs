// Reproduce W2.3 retrospective screening, no physical advance.
// Supply four pinned GitHub JSON files in order: reference0, CP240, CP270, CP300.
function screen(inputs){
 const p=inputs[0].params,core=new Set(p.core),sum=x=>x.reduce((a,b)=>a+b,0),median=x=>{const y=x.slice().sort((a,b)=>a-b);return (y[Math.floor((y.length-1)/2)]+y[Math.floor(y.length/2)])/2};
 const links=p.tail.map((i,j)=>[i,p.head[j]]).filter(([i,j])=>core.has(i)&&core.has(j));
 if(p.core.length!==2025||links.length!==3960||p.dt_s!==.1)throw Error("domain");
 return inputs.map(j=>{
 const s=j.state,V=s.Mu.map((v,i)=>sum(v)+sum(s.Ms[i])),C=V.map((v,i)=>p.CS*v+p.CW*(s.U[i]+s.S[i]+s.H[i])),T=C.map((v,i)=>v?p.TR+s.E[i]/v:p.TR),z=V.map(v=>v/((1-p.phi)*p.A_m2)),gaps=links.map(([i,j])=>Math.abs(T[i]-T[j]));
 const cases=[.25,2,4].map(k=>{
 const d=V.map(()=>0),g=V.map(()=>0),q=[];
 for(const [i,j] of links){const G=k*Math.min(z[i],z[j]),f=p.dt_s*G*(T[i]-T[j]);d[i]-=f;d[j]+=f;g[i]+=G;g[j]+=G;q.push(f)}
 const direct=p.core.map(i=>sum([i-1,i+1,i-p.shape[1],i+p.shape[1]].filter(j=>core.has(j)).map(j=>p.dt_s*k*Math.min(z[i],z[j])*(T[j]-T[i]))));
 const dtmax=Math.max(...p.core.map(i=>Math.abs(d[i])/C[i])),lw=p.core.map(i=>p.dt_s*p.A_m2*.95*5.670374419e-8*T[i]**4);
 return {k,abs_flux_J:sum(q.map(Math.abs)),max_net_J:Math.max(...d.map(Math.abs)),max_delta_K:dtmax,frozen_240_K:240*dtmax,max_stability:Math.max(...p.core.map(i=>p.dt_s*g[i]/C[i])),residual_J:sum(d),independent_max_J:Math.max(...p.core.map((i,j)=>Math.abs(d[i]-direct[j]))),max_local_vs_outgoing_LW:Math.max(...p.core.map((i,j)=>Math.abs(d[i])/lw[j])),max_local_vs_incoming_LW:Math.max(...d.map(Math.abs))/(p.dt_s*p.A_m2*.95*5.670374419e-8*285**4),uniform_flux_J:sum(links.map(([i,j])=>Math.abs(p.dt_s*k*Math.min(z[i],z[j])*(300-300)))),reversal_max_J:Math.max(...links.map(([i,j],a)=>Math.abs(q[a]+p.dt_s*k*Math.min(z[i],z[j])*(T[j]-T[i]))))};
 });
 return {epoch:s.epoch,owner:j.owner,core:p.core.length,links:links.length,Tmin:Math.min(...p.core.map(i=>T[i])),Tmax:Math.max(...p.core.map(i=>T[i])),max_jump_K:Math.max(...gaps),median_jump_K:median(gaps),cases};
 });
}

import {readFileSync} from "node:fs";
console.log(JSON.stringify(screen(process.argv.slice(2).map(p=>JSON.parse(readFileSync(p,"utf8")))),null,2));
