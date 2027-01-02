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
// XZ ground-plane transform, shared by simulation, effects and rig poses.
// +Z is forward and +X is the fighter's local left. dir retains only identity.
export const heading=f=>f.yaw??f.dir*Math.PI/2;
export const depth=f=>f.z??0;
export const gapBetween=(a,b)=>Math.hypot(a.x-b.x,depth(a)-depth(b));
export const angleDelta=(a,b)=>Math.atan2(Math.sin(b-a),Math.cos(b-a));
export function groundVector(f,x,z){
 const y=heading(f),a=Math.sin(y),b=Math.cos(y);
 return [x*b+z*a,-x*a+z*b];
}
export function worldPoint(f,x,y,z){
 const [dx,dz]=groundVector(f,x,z);
 return [f.x+dx,y,depth(f)+dz];
}
// Four independently released rings. The same continuous path drives rendering and CCD.
export function volley(f,i){
 const wave=Math.floor(i/6),slot=i%6,t=f.t,launch=26+wave*7;
 const spin=.079,phase=slot*Math.PI/3+wave*.53;
 const gather=ramp(t,0,16);
 const u=ramp(t,launch,launch+26);
 const orbitTime=t<=launch?t:launch+5*(1-Math.exp(-(t-launch)/5));
 const angle=phase+orbitTime*spin;
 // A slow orbit, breathing radius and staggered height keep the suspended formation alive.
 const r=(.31+.56*gather)*(1-ramp(u,.025,.36));
 const pulse=.065*Math.sin(orbitTime*.19+i*.73);
 const z=(r+pulse*(1-u))*Math.sin(angle)+.27*Math.sin(Math.PI*u)*Math.sin(phase);
 const y=1.38+r*Math.cos(angle)+wave*.095*(1-ramp(u,0,.5))+.27*Math.sin(Math.PI*u);
 const x=-.67-wave*.15+u*(5.95+wave*.15)+.08*Math.sin(angle)*(1-u);
 // The blade pitches and yaws while floating, then rotates into the outgoing trajectory.
 const align=ramp(t,launch-5,launch+6);
 const yaw=(1-align)*(.32*Math.sin(angle+.6)) + align*.11*Math.sin(phase)*(1-u);
 const pitch=(1-align)*(.65+.30*Math.sin(angle)) - align*.12*Math.sin(Math.PI*u);
 const len=.72;
 return [worldPoint(f,-f.dir*z,y,x),worldPoint(f,-f.dir*(z+len*Math.cos(pitch)*Math.sin(yaw)),y+len*Math.sin(pitch),x+len*Math.cos(pitch)*Math.cos(yaw))];
}
// Camera cues use simulation time. Dramatic angles are reserved for demo or optional cinema mode.
export function cinema(fighters,aspect,enabled=true){
 const [a,b]=fighters,gap=gapBetween(a,b),mid=(a.x+b.x)/2,midZ=(depth(a)+depth(b))/2;
 const air=Math.max(altitude(a),altitude(b));
 const broad=Math.max(4.95+air*2.15,(gap+2.67)*2/aspect);
 const f=fighters.find(p=>p.state==='myriad')||fighters.find(p=>['draw','echo','ride','catch','ward','bind','twin','twinHeavy','palm','palmHeavy','heavy','slash','back','thrust'].includes(p.state));
 let focusX=mid,focusY=1+air*.45,focusZ=midZ,distance=broad,yaw=0,lift=.55,rate=1,fov=29;
 if(enabled&&f){
  const t=f.t,s=f.state,total=arts[s]?.total||({bind:34,twin:46,twinHeavy:58,palm:31,palmHeavy:44,slash:30,back:29,thrust:34}[s]||54);
  const envelope=ramp(t,0,13)*(1-ramp(t,total-14,total));
  if(s==='myriad'){
   const gather=1-ramp(t,18,38),release=ramp(t,18,38)*(1-ramp(t,65,83));
   focusX+=envelope*((f.x-mid)*.65*gather+f.dir*.22*release);
   focusY+=envelope*(.48*gather+.13*release);
   yaw=f.dir*envelope*(-.66*gather+.28*release);
   distance=broad*(1-envelope*.33*gather+envelope*.14*release);
   fov=29-5*envelope*gather+5*envelope*release;
   lift=.55+envelope*(-.37*gather+.42*release);
   rate=1-envelope*(.40*gather+.19*release);
  }else if(s==='bind'){
   const close=ramp(t,0,9)*(1-ramp(t,20,31)),release=ramp(t,18,27)*(1-ramp(t,28,34));
   focusX+=((f.grapple?.axis?.[0]?.[0]??mid)-mid)*.65*close;
   focusZ+=((f.grapple?.axis?.[0]?.[2]??midZ)-midZ)*.72*close;
   focusY+=.13*close;distance=broad*(1-.34*close+.13*release);
   fov=29-6*close+5*release;yaw=-f.dir*.35*close;
   lift=.55-.34*close;rate=1-.37*close;
  }else if(s==='twin'||s==='twinHeavy'){
   const beats=s==='twin'?[11,25]:[21,34];
   let push=0,pull=0;
   for(const beat of beats){
    push=Math.max(push,ramp(t,beat-9,beat-1)*(1-ramp(t,beat,beat+4)));
    pull=Math.max(pull,ramp(t,beat,beat+5)*(1-ramp(t,beat+5,beat+13)));
   }
   distance=broad*(1-.25*push+.10*pull);fov=29-4*push+3*pull;
   yaw=f.dir*.24*Math.sin(t*.15)*envelope;lift=.55-.24*push;rate=1-.25*push;
  }else{
   const start=arts[s]?.start||({twin:9,twinHeavy:18,palm:10,palmHeavy:20,slash:9,back:8,thrust:10}[s]||23);
   const pull=ramp(t,start-2,start+8)*(1-ramp(t,total-15,total));
   const strike=ramp(t,0,start-3)*(1-ramp(t,start-2,start+6));
   yaw=f.dir*envelope*(s==='ride'?.42:-.3+strike*.55);
   distance=broad*(1-.31*strike*(1-air*.5)+.10*pull);
   fov=29-4*strike+3*pull;
   focusX+=envelope*(f.x-mid)*.20;
   lift=.55+envelope*(s==='ride'?.27:-.26);
   rate=1-.21*envelope*strike;
  }
 }
 // Offset on the near side of the fight, preserving left/right orientation.
 // Raise and widen the camera when the actors separate in depth; no hard side switch.
 const dz=Math.abs(depth(a)-depth(b)),overlap=dz/Math.max(.85,gap);
 lift+=.9*overlap;distance=Math.max(distance,4.3+dz*.8);
 return {target:[focusX,focusY,focusZ],position:[focusX+Math.sin(yaw)*distance,focusY+lift,focusZ+Math.cos(yaw)*distance],rate,fov};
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
  Object.assign(p,{x:-.36,y:1.08,z:.23,az:-68,el:72,drop:.16,twist:0,lean:13});
 }else if(s==='myriad'){
  // Preparation, circular gathering, wrist-led cast, recoil and settle.
  const wind=ramp(t,0,9)*(1-ramp(t,13,23));
  const rise=ramp(t,8,22),cast=ramp(t,23,33),settle=ramp(t,34,48);
  const flick=Math.sin((t-32)*Math.PI/7)*ramp(t,32,37)*(1-ramp(t,58,68));
  const swing=Math.sin(Math.PI*ramp(t,6,24));
  Object.assign(p,{x:-.26-.27*wind-.24*swing+.19*rise+.18*cast-.09*settle,
   y:1.06-.15*wind+.61*rise-.47*cast-.08*settle+.035*flick,
   z:.31-.19*wind-.09*swing+.31*cast-.11*settle,
   az:-32-54*wind+27*rise+12*cast+7*flick,
   el:63-42*wind+37*rise-86*cast+11*settle+5*flick,
   drop:.055+.10*wind+.09*cast,twist:-15-34*wind-17*rise+57*cast-9*settle,
   lean:6-7*rise+19*cast-9*settle});
 }else if(s==='ward'){
  Object.assign(p,{x:-.16,y:1.04,z:.32,az:84,el:72,twist:Math.sin(t*.12)*12,drop:.15});
 }
 for(const [k,v] of Object.entries({x:-.26,y:1.06,z:.31,az:-32,el:63,drop:.055,twist:-15,lean:6}))
  p[k]=v+(p[k]-v)*(s==='myriad'?1-ramp(t,68,a.total):w);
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
