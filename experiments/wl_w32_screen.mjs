// Retrospective diagnostic; input: checkpoint JSON paths in argument order; no dynamics.
import fs from "node:fs";
export function screen(cp){
 const s=cp.state,a=s.air,q=a.vapor_kg/(a.dry_kg+a.vapor_kg),Ta=273.15+(a.enthalpy_J-a.vapor_kg*2.5e6)/(a.dry_kg*1005+a.vapor_kg*1850);
 const qsat=T=>{const d=T-273.15,e=.6108*Math.exp(17.27*d/(d+237.3));return .622*e/(101.325-.378*e)};
 const e=q*101.325/(.622+.378*q),ln=Math.log(e/.6108),dew=273.15+237.3*ln/(17.27-ln);
 let T=[],maxSlope=0,N=Math.sqrt(s.E.length),z=s.Mu.map((x,i)=>(x[0]+x[1]+s.Ms[i][0]+s.Ms[i][1])/2.4);
 if(!Number.isInteger(N)||!(q>0))throw Error("screen domain");
 for(let i=0;i<s.E.length;i++){if(s.E[i]<=0)continue;let t=273.15+s.E[i]/(2120000*z[i]*2.4+4180000*(s.U[i]+s.S[i]+s.H[i]));T.push(t);for(let j of [i+1,i+N])if(j<s.E.length&&s.E[j]>0&&((j===i+1&&Math.floor(j/N)===Math.floor(i/N))||j===i+N))maxSlope=Math.max(maxSlope,Math.abs(z[j]-z[i])/2)}
 return {owner:cp.owner,epoch:cp.epoch,core:T.length,Ta,q,dew,Tmin:Math.min(...T),Tmax:Math.max(...T),minMargin:Math.min(...T)-dew,condensing:T.filter(t=>qsat(t)<q).length,condensed_kg:s.internal.condensed_kg,vapor_kg:a.vapor_kg,maxInteriorSlope:maxSlope,maxSlopeDeg:Math.atan(maxSlope)*180/Math.PI};
}
if(process.argv[2])console.log(JSON.stringify(process.argv.slice(2).map(path=>({path,...screen(JSON.parse(fs.readFileSync(path,"utf8")))})),null,2));
