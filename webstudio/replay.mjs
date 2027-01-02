import {ramp} from './techniques.mjs';
const lerp=(a,b,u)=>a.map((x,i)=>x+(b[i]-x)*u);
const world=p=>[p[2],p[1],-p[0]];
function quat(a,b,t){
 const sign=a.reduce((sum,v,i)=>sum+v*b[i],0)<0?-1:1;
 const q=lerp(a,b.map(v=>v*sign),t),n=Math.hypot(...q);
 return q.map(v=>v/n);
}
export function sampleReplay(data,clip,frame){
 const t=Math.max(0,Math.min(clip.frames-1,frame)),i=Math.floor(t),j=Math.min(i+1,clip.frames-1),u=t-i;
 return clip.actors.map(track=>{
  const [p,q,w]=track[i],[p2,q2,w2]=track[j];
  return {p:Object.fromEntries(data.joints.map((k,n)=>[k,world(lerp(p[n],p2[n],u))])),
   q:Object.fromEntries(data.rotations.map((k,n)=>[k,quat(q[n],q2[n],u)])),
   weapon:w&&w2?w.map((v,n)=>world(lerp(v,w2[n],u))):w? w.map(world):null};
 });
}
export const contactCue=label=>/接刃|截剑|压刃|角力|震开|回击|下劈|旋踢|反击|追剑|破防|回剑|震出|落地|着地/.test(label);
export function replayShot(poses,clip,t,aspect,on=true){
 const a=poses[0].p.Hips,b=poses[1]?.p.Hips||a;
 const x=(a[0]+b[0])/2,z=(a[2]+b[2])/2,high=Math.max(a[1],b[1]);
 const gap=Math.hypot(a[0]-b[0],a[2]-b[2]);
 const wide=Math.max(4.6,(gap+2.9)*2/aspect,4.1+Math.max(0,high-1)*2);
 let push=0,release=0,slow=0;
 for(const [f,label] of clip.events){
  const beat=contactCue(label);
  if(!beat)continue;
  push=Math.max(push,ramp(t,f-15,f-2)*(1-ramp(t,f+1,f+7)));
  release=Math.max(release,ramp(t,f+1,f+8)*(1-ramp(t,f+8,f+21)));
  slow=Math.max(slow,ramp(t,f-4,f-1)*(1-ramp(t,f+3,f+7)));
 }
 if(!on){push=release=slow=0}
 const phase=clip.frames>1?t/(clip.frames-1):0;
 const yaw=on?(.24*Math.sin(phase*Math.PI*2)-.24*push+.17*release):0;
 const focus=[x,Math.max(.87,high+.14)+.12*push,z];
 const d=wide*(1-.36*push+.14*release),fov=29-5*push+5*release;
 return {target:focus,position:[x+d*Math.sin(yaw),focus[1]+.61-.43*push+.51*release,z+d*Math.cos(yaw)],fov,rate:1-.61*slow};
}
// Camera recoil is applied in real display time after the tracking filter, not averaged away.
export function impactKick(age,strength){
 const u=Math.max(0,age),env=Math.exp(-u*11);
 return {push:strength*.55*env,shake:strength*.14*env*Math.cos(u*57),
  roll:strength*.025*env*Math.sin(u*44),flash:strength*.26*Math.exp(-u*20)};
}
