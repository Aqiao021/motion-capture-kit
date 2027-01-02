// Real-time variants use the catalog identifiers. Times are 60 Hz simulation ticks.
export const arts={
 myriad:{name:'万剑归宗',cost:39,cool:290,start:26,end:73,total:86,damage:6,stun:9,push:.09,step:0},
 ride:{name:'踏剑飞行',cost:21,cool:160,start:8,end:41,total:52,damage:0,step:0},
 echo:{name:'残影连斩',cost:32,cool:225,start:9,end:47,total:60,damage:9,stun:17,push:.22,step:0},
 catch:{name:'空手接白刃',cost:15,cool:110,start:4,end:20,total:34,damage:0,step:0},
 draw:{name:'拔刀瞬斩',cost:26,cool:120,start:16,end:23,total:48,damage:18,step:1.2,stun:30,push:.46},
 ward:{name:'剑气护体',cost:28,cool:265,start:5,end:75,total:87,damage:0,step:0}
};
export const active=f=>{const a=arts[f.state];return !!a&&f.t>=a.start&&f.t<=a.end};
export function ramp(t,a,b){const u=Math.max(0,Math.min(1,(t-a)/(b-a)));return u*u*(3-2*u)}
export function altitude(f){
 return f.state==='ride'?1.02*ramp(f.t,6,19)*(1-ramp(f.t,30,46)):0;
}
export function shield(f){
 return f.state==='ward'?.92*ramp(f.t,0,5)*(1-ramp(f.t,75,85)):0;
}
export function volley(f,i){
 const wave=Math.floor(i/6),t=f.t,launch=26+wave*7;
 const angle=i*Math.PI/3+wave*.32+Math.min(t,26)*.037;
 const u=ramp(t,launch,launch+26),v=ramp(t,0,20);
 const radius=(.36+.54*v)*(1-ramp(u,.06,.44));
 const x=f.x+f.dir*(-.68+u*5.95),z=radius*Math.sin(angle);
 const y=1.23+radius*Math.cos(angle);
 return [[x,y,z],[x+f.dir*.61,y+.25*(1-v),z*.83]];
}
export const cutIndex=t=>Math.floor((t-9)/15);
export const cutting=f=>f.state==='echo'&&active(f)&&(f.t-9)%15<=8;
export function artPose(f,p){
 const s=f.state,t=f.t,a=arts[s];
 if(!a||s==='draw')return p;
 const w=ramp(t,0,a.start)*(1-ramp(t,a.end,a.total));
 if(s==='echo'){
  const n=Math.max(0,Math.min(2,Math.floor((t-5)/15)));
  const arc=(2*ramp(t,6+15*n,19+15*n)-1)*(n===1?-1:1);
  Object.assign(p,{x:-.12+.29*arc,y:1.21+.19*arc,z:.54-.14*Math.abs(arc),
   az:arc*78,el:arc*14,drop:.14,twist:arc*43,lean:17});
 }else if(s==='ride'){
  Object.assign(p,{x:-.55,y:1.24,z:.11,twist:20*Math.sin(t*.14),lean:14,drop:.14});
 }else if(s==='catch'){
  Object.assign(p,{x:-.045,y:1.18,z:.43,drop:.16,twist:0,lean:13});
 }else if(s==='myriad'){
  const cast=ramp(t,20,31);
  Object.assign(p,{x:-.15,y:1.68-.48*cast,z:.13+.41*cast,az:0,el:78-74*cast,
   drop:.11,twist:-32+52*cast,lean:3+cast*11});
 }else if(s==='ward'){
  Object.assign(p,{x:-.16,y:1.04,z:.32,az:84,el:72,twist:Math.sin(t*.12)*12,drop:.15});
 }
 for(const [k,v] of Object.entries({x:-.26,y:1.06,z:.31,az:-32,el:63,drop:.055,twist:-15,lean:6}))
  p[k]=v+(p[k]-v)*w;
 return p;
}

// Exact closest points at a given time, including parallel and degenerate segments.
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const sub=(a,b)=>a.map((v,i)=>v-b[i]);
const lerp=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t);
const clamp=t=>Math.min(1,Math.max(0,t));
export function closest([a,b],[c,d]){
 const u=sub(b,a),v=sub(d,c),w=sub(a,c);
 const A=dot(u,u),B=dot(u,v),C=dot(v,v),D=dot(u,w),E=dot(v,w),den=A*C-B*B;
 let s=den>1e-12?clamp((B*E-C*D)/den):0;
 let t=C>1e-12?clamp((B*s+E)/C):0;
 s=A>1e-12?clamp((B*t-D)/A):0;
 const p=lerp(a,b,s),q=lerp(c,d,t);
 return {point:lerp(p,q,.5),distance:Math.hypot(...sub(p,q)),s,t};
}
// Conservative advancement bounded by both endpoints' relative speed.
export function sweep(prev,now,oldTarget,target,radius){
 const speed=(p,q)=>Math.max(...p.map((v,i)=>Math.hypot(...sub(q[i],v))));
 const bound=speed(prev,now)+speed(oldTarget,target);
 const at=(a,b,u)=>a.map((v,i)=>lerp(v,b[i],u));
 let u=0;
 for(let i=0;i<64&&u<=1;i++){
  const h=closest(at(prev,now,u),at(oldTarget,target,u));
  if(h.distance<=radius+.0001)return {...h,time:u};
  if(bound<1e-9)return null;
  u+=(h.distance-radius)/bound;
 }
 return null;
}
export const edge=([a,b])=>[lerp(a,b,.115),b];
