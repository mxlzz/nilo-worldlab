// Independent scalar readback of archived W1.3D diagnostic JSON, no solver.
// node experiments/wl_w13d_readback.mjs <candidate.json> <baseline.json>
import {readFileSync} from 'node:fs';
const result=[];
for(const path of process.argv.slice(2)){
  const j=JSON.parse(readFileSync(path,'utf8')),v=j.capture.calc_discharge_at_links,w=j.capture.calc_weighted_mean_of_parallel_links;
  const k=j.boundary_link,[q,mean,depth,slope,n]=v.args,{g,dt,where}=v.kwargs;
  let maxQ=0,maxMean=0,maxGrad=0,maxDepth=0,bad=0;
  for(const i of where){
    const neighbors=j.parallel_links[i].filter(l=>l>=0&&j.status_at_link[l]!==4);
    const av=neighbors.length?w.kwargs.theta*q[i]+(1-w.kwargs.theta)*neighbors.reduce((s,l)=>s+q[l],0)/neighbors.length:q[i];
    maxMean=Math.max(maxMean,Math.abs(av-mean[i]));
    const pressure=g*dt*depth[i]*slope[i];
    const den=1+g*dt*n[i]*n[i]*Math.abs(q[i])/(depth[i]*depth[i]*Math.cbrt(depth[i]));
    const predicted=depth[i]>1e-6?(mean[i]-pressure)/den:0;
    maxQ=Math.max(maxQ,Math.abs(predicted-v.result[i]));
    if(Math.abs(predicted-v.result[i])>1e-12)bad++;
    const t=j.tail[i],hh=j.head[i];
    maxGrad=Math.max(maxGrad,Math.abs((j.z[hh]+j.h_prev[hh]-j.z[t]-j.h_prev[t])/2-slope[i]));
    maxDepth=Math.max(maxDepth,Math.abs(Math.max(1e-8,Math.max(j.z[t]+j.h_prev[t],j.z[hh]+j.h_prev[hh])-Math.max(j.z[t],j.z[hh]))-depth[i]));
  }
  const pressure=g*dt*depth[k]*slope[k],den=1+g*dt*n[k]*n[k]*Math.abs(q[k])/(depth[k]*depth[k]*Math.cbrt(depth[k]));
  result.push({case:j.case,active:where.length,maxQ,maxMean,maxGrad,maxDepth,bad,boundary:{prev:q[k],local:w.kwargs.theta*q[k],neighbor:mean[k]-w.kwargs.theta*q[k],mean:mean[k],pressure,den,numerator:mean[k]-pressure,reconstructed:(mean[k]-pressure)/den,theta1Arithmetic:(q[k]-pressure)/den,raw:v.result[k],rawVolume:v.result[k]*2*.1},counts:j.counts,ownerExact:j.owner===j.owner_after,rawExact:JSON.stringify(v.result)===JSON.stringify(j.capture.limit.raw_q)});
}
if(result.length!==2||result.some(r=>r.bad||!r.ownerExact||!r.rawExact))throw Error("readback gates");
console.log(JSON.stringify(result,null,2));
