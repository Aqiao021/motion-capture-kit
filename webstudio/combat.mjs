import {arts,active,artPose,altitude,shield,volley,cutting,cutIndex,sweep,edge,closest,heading,depth,gapBetween,angleDelta,groundVector,worldPoint} from './techniques.mjs';
// One deterministic 60 Hz duel. Distances in metres, each fighter faces local +Z.
export const moves={
 slash:{name:'横斩',start:9,end:16,total:30,damage:9,cost:7,step:.25,stun:21,push:.13},
 back:{name:'回锋',start:8,end:15,total:29,damage:10,cost:8,step:.26,stun:22,push:.15},
 thrust:{name:'追刺',start:10,end:16,total:34,damage:13,cost:10,step:.35,stun:26,push:.31},
 heavy:{name:'破势',start:23,end:32,total:54,damage:22,cost:20,step:.38,stun:35,push:.63},
 twin:{name:'双剑·流光连斩',start:9,end:31,total:46,damage:11,cost:11,step:.35,stun:20,push:.16,windows:[[0,9,17],[1,23,31]]},
 twinHeavy:{name:'双剑·破岳断空',start:18,end:40,total:58,damage:16,cost:23,step:.55,stun:28,push:.24,windows:[[0,18,26],[1,32,40]]},
 palm:{name:'空手·冲掌',start:10,end:17,total:31,damage:6,cost:5,step:.58,stun:17,push:.15},
 palmHeavy:{name:'空手·沉掌',start:20,end:28,total:44,damage:12,cost:11,step:.72,stun:25,push:.35},
 ...arts
};
export const labels={bind:'锁腕夺剑',pinned:'手腕被制',idle:'待机',walk:'走位',guard:'格挡',evade:'侧闪',stun:'受击',break:'破防',recoil:'反震',ko:'倒地'};
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
export function ease(t,a,b){const v=clamp((t-a)/(b-a));return v*v*(3-2*v)}
const fighter=d=>({dir:d,x:-d*1.02,z:0,yaw:d*Math.PI/2,hp:100,qi:100,state:'idle',t:0,limit:0,push:0,
 queue:[],cool:{},landed:new Set(),guard:false,move:0,moveZ:0,dx:0,dz:0,combo:0,chain:0,confirm:false,spent:false,cd:0,gait:0,flash:0,weapons:[d===1?0:1,null],grapple:null});
export const weaponCount=f=>f.weapons.filter(id=>id!==null).length;
export const dual=f=>f.weapons[0]!==null&&f.weapons[1]!==null;
export const canUse=(f,key)=>key!=='ride'&&(key==='ward'||(f.weapons[0]!==null&&(key!=='catch'||f.weapons[1]===null)));
const neutral=f=>['walk','idle'].includes(f.state);
const forwardBy=(f,d)=>{const [dx,dz]=groundVector(f,0,d);f.x+=dx;f.z+=dz};
const awayFrom=(f,other)=>{
 const dx=f.x-other.x,dz=depth(f)-depth(other),n=Math.hypot(dx,dz);
 return n>1e-5?[dx/n,dz/n]:groundVector(f,0,-1);
};
const faceTarget=(f,target)=>{
 if(!neutral(f)&&f.state!=='guard')return;
 const dx=target.x-f.x,dz=depth(target)-depth(f);
 if(Math.hypot(dx,dz)<1e-5)return;
 const delta=angleDelta(heading(f),Math.atan2(dx,dz));
 f.yaw+=clamp(delta,-.115,.115);
};
const invincible=f=>f.state==='evade'&&f.t>=2&&f.t<=15;
export function phase(f){
 const m=moves[f.state];
 if(f.state==='bind'||f.state==='pinned'){
  const t=f.grapple?.t||0;
  return t<8?'错身引剑':t<16?'贴近制剑':t<22?'夺剑蓄力':'双剑回势';
 }
 if(!m)return labels[f.state];
 return m.name+' · '+(f.t<m.start?'起手':f.t<=m.end?'出招':'收势');
}
function enter(f,state,limit=0){
 f.landed.clear();f.lock=null;f.releaseGrip=null;f.state=state;f.t=0;f.limit=limit;f.confirm=false;f.spent=false;
}
export function bladePose(f){
 const t=f.t,m=moves[f.state],s=f.state;
 let x=-.26,y=1.06,z=.31,az=6,el=53,lean=6,twist=-15,drop=.055,side=0;
 if(m?.windows){
  const p=dualPose(f,0),u=ease(t,2,8)*(1-ease(t,m.end,m.total));
  return {...p,side:0,drop:.055+.115*u,lean:6+13*u,twist:dualTwist(f)};
 }
 if(s==='palm'||s==='palmHeavy'){
  const u=ease(t,m.start-6,m.start+2)*(1-ease(t,m.end,m.total-3));
  const w=ease(t,0,m.start-6)*(1-ease(t,m.end,m.total));
  return {x:-.25+.18*u,y:1.15+.07*u,z:.22-.12*w+.49*u,az:8,el:4,lean:6+23*u,twist:-15+44*u,drop:.055+.13*w,side:0};
 }
 if(s==='bind'||s==='pinned'){
  const tick=f.grapple?.t||t,c=s==='bind';
  const step=ease(tick,0,9),load=ease(tick,4,13),turn=ease(tick,10,22);
  const settle=ease(tick,c?22:17,c?34:22),arc=step*(1-settle);
  // Root shift precedes the shoulder turn; the pelvis drops into the supporting step.
  return {x:-.28-.04*arc,y:1.06+.07*load-.06*turn,z:.23-.09*turn,
   az:-37-23*arc+22*settle,el:59+8*arc,lean:6+16*load-11*turn-5*settle,
   twist:(c?-37:26)*load*(1-settle)+(c?18:-20)*turn*(1-settle),
   drop:.055+.12*load*(1-settle),side:(c?.19:.065)*arc};
 }
 if(arts[s]&&s!=='draw')return artPose(f,{x,y,z,az,el,lean,twist,drop,side});
 if(m){
  const u=ease(t,m.start-3,m.end+2),w=ease(t,0,m.start-2)*(1-ease(t,m.end,m.total));
  const sign=s==='back'?-1:1;
  const arc=(2*u-1)*sign;
  drop+=w*(s==='heavy'?.165:.08);lean+=w*(8+9*u);twist+=w*(15+arc*44);
  x+=w*(.15+.32*arc);y+=w*(.16+.13*arc);z+=w*(.24-.18*arc*arc);
  az+=w*(arc*79-6);el+=w*(-51+arc*10);
  if(s==='heavy'){
   x=-.26+.19*w;y=1.06+w*(.67-.88*u);z=.31+w*(-.21+.54*u);
   el=53+w*(65-163*u);az=6*(1-w);twist=-15+34*u*w;
  }else if(s==='thrust'){
   const extend=ease(t,7,12)*(1-ease(t,16,27));
   x=-.26+.21*w;y=1.06+.13*w;z=.31-.2*w+.48*extend;
   el=53-50*w;az=6*(1-w);twist=-15+w*(44*u-15);
  }else if(s==='draw'){
   x=-.26+w*(.19-.37*arc);y=1.06+w*(.09+.37*arc);
   az=6+w*(7-108*arc);el=53+w*(-53+arc*18);twist=-15-arc*w*50;
   drop+=w*.105;
  }
 }else if(neutral(f)){
  const breath=Math.sin(t*.10);az=-32+2.4*breath;el=63+1.8*breath;y+=.009*breath;
  if(s==='walk'){
   const [rx,rz]=groundVector(f,1,0),[fx,fz]=groundVector(f,0,1);
   const lateral=clamp(((f.dx||0)*rx+(f.dz||0)*rz)/.047,-1,1);
   const forward=clamp(((f.dx||0)*fx+(f.dz||0)*fz)/.047,-1,1);
   const gait=Math.sin(f.gait);
   lean+=forward*6;twist+=7*lateral+5*gait;drop+=.025+.018*Math.abs(gait);
   y+=.022*gait;z+=.04*gait;
  }
 }else if(s==='guard'){
  x=f.high?.01:-.045;y=.96;z=.36;az=85;el=f.high?81:54;drop=.12;twist=19;
 }else if(s==='evade'){
  const w=ease(t,0,6)*(1-ease(t,15,26));
  const [lx,lz]=groundVector(f,1,0);
  const lateral=f.evadeDir?f.evadeDir[0]*lx+f.evadeDir[1]*lz:1;
  const sign=lateral<0?-1:1;
  side=(f.evadeDir ? .13 : .49)*lateral*w;drop+=w*.21;twist-=w*67*sign;lean+=w*22;az-=w*55*sign;
 }else if(['stun','break','recoil','ko'].includes(s)){
  const w=ease(t,0,4)*(s==='ko'?1:1-ease(t,5,f.limit));
  lean-=w*(s==='break'?44:27);twist+=w*37;drop+=w*.14;y+=.29*w;el+=49*w;
 }
 if(f.weapons&&f.weapons[0]===null&&neutral(f)){x=-.20;y=1.17;z=.42;az=8;el=8}
 return {x,y,z,az,el,lean,twist,drop,side};
}
// Two staggered attacks use separate hand poses and independent active windows.
export function dualPose(f,slot){
 const sign=slot===0?-1:1,m=moves[f.state],win=m?.windows?.find(w=>w[0]===slot);
 let x=sign*.34,y=1.10,z=.30,az=sign*38,el=59;
 if(win){
  const [_,start,end]=win,t=f.t,heavy=f.state==='twinHeavy';
  const w=ease(t,start-9,start-2)*(1-ease(t,end,end+10));
  const arc=2*ease(t,start-3,end+2)-1;
  x=sign*(.31-.29*arc*w);z=.30+.27*w-.11*w*arc*arc;
  y=1.10+w*(heavy?.27-.31*arc:.10+.13*arc);
  az=sign*38*(1-w)-sign*arc*(heavy?86:80)*w;
  el=59*(1-w)+w*(heavy?30-63*arc:arc*13);
 }else if(f.state==='guard'){x=sign*.17;y=1.04;z=.39;az=sign*77;el=68}
 return {x,y,z,az,el};
}
function dualTwist(f){
 const m=moves[f.state];let v=-12;
 for(const [slot,start,end] of m.windows)v+=(slot===0?1:-1)*44*ease(f.t,start-6,start+2)*(1-ease(f.t,end,end+9));
 return v;
}
function axisFromPose(f,p,len){
 const a=p.az*Math.PI/180,b=p.el*Math.PI/180;
 const h=worldPoint(f,p.x+(p.side||0),p.y+altitude(f),p.z);
 const [vx,vz]=groundVector(f,Math.sin(a)*Math.cos(b),Math.cos(a)*Math.cos(b));
 const v=[vx,Math.sin(b),vz];
 return [h,h.map((x,i)=>x+v[i]*len)];
}
export function sword(f){
 const g=f.grapple;
 if(f.state==='pinned'&&g?.slot===0)return g.axis;
 return axisFromPose(f,bladePose(f),f.weapons?.[0]===null?.16:1.03);
}
export function leftSword(f){
 if(f.state==='bind'&&f.grapple)return f.grapple.axis;
 if(f.state==='pinned'&&f.grapple?.slot===1)return f.grapple.axis;
 return axisFromPose(f,dualPose(f,1),1.03);
}
function strikeSegments(f){
 const m=moves[f.state];
 if(m?.windows)return m.windows.filter(([slot,start,end])=>f.t>=start&&f.t<=end&&f.weapons[slot]!==null&&!f.landed.has(slot))
  .map(([slot])=>({old:slot===0?f.previous:f.previousLeft,now:slot===0?f.blade:f.leftBlade,id:slot,slot,armed:true}));
 if(f.state==='myriad'||!m?.damage)return [];
 return [{old:f.previous,now:f.blade,id:f.state==='echo'?cutIndex(f.t):0,slot:0,armed:f.weapons[0]!==null}];
}
function torso(f){
 const p=bladePose(f),y=altitude(f)-p.drop;
 return [worldPoint(f,p.side,.71+y,0),worldPoint(f,p.side,1.53+y,0)];
}
function contact(a,b){
 const ranged=a.state==='myriad';
 let best=null;
 function check(old,cur,id,slot,armed){
  const test=(u,v,r,type)=>{
   const h=sweep(old,cur,u,v,r);
   if(h&&(!best||h.time<best.time))best={...h,type,id,slot,armed};
  };
  if(b.state==='ward'&&active(b)){
   const center=worldPoint(b,0,1.08,0);
   test([center,center],[center,center],shield(b),'shield');
  }
  if(!ranged&&armed&&b.state==='catch'&&active(b)&&canUse(b,'catch')){
   const hand=b.catchHand||worldPoint(b,0,1.17,.41),oldHand=b.oldCatchHand||hand;
   test([oldHand,oldHand],[hand,hand],.20,'catch');
  }
  if(!ranged&&b.state==='guard'){
   if(b.weapons[0]!==null)test(edge(b.previous),edge(b.blade),.056,'guard');
   if(b.weapons[1]!==null)test(edge(b.previousLeft),edge(b.leftBlade),.056,'guard');
  }
  test(b.oldBody,b.body,.255,'body');
 }
 if(ranged){
  for(let i=0;i<24;i++){
   const id=Math.floor(i/6),age=a.t-26-id*7;
   if(age<1||age>26||a.landed.has(id))continue;
   check(volley({...a,t:a.t-1},i),volley(a,i),id,null,false);
  }
 }else for(const {old,now,id,slot,armed} of strikeSegments(a))if(old&&now)check(edge(old),edge(now),id,slot,armed);
 return best;
}
function attacking(f){
 const m=moves[f.state];
 if(!m?.damage||f.t<m.start||f.t>m.end)return false;
 if(m.windows)return strikeSegments(f).length>0;
 if(f.state==='echo')return cutting(f)&&!f.landed.has(cutIndex(f.t));
 return f.state==='myriad'||!f.spent;
}
export class Duel{
 constructor(){this.p=[fighter(1),fighter(-1)];this.frame=0;this.freeze=0;this.events=[];this.over=false;this.grapple=null}
 input(i,key){
  const f=this.p[i];
  if(this.over||(!['light','heavy','evade'].includes(key)&&!Object.hasOwn(arts,key)))return;
  if(key==='evade')f.queue.length=0;
  if(f.queue.length<2)f.queue.push({key,expires:this.frame+16});
 }
 event(type,a,b,point,damage=0){
  this.events.push({type,from:this.p.indexOf(a),target:this.p.indexOf(b),point,damage,frame:this.frame});
 }
 interrupt(f,state,duration,push){
  enter(f,state,duration);f.queue=[];f.push=push;f.pushDir=awayFrom(f,this.p[1-this.p.indexOf(f)]);f.combo=f.chain=0;
 }
 advance(f){
  const other=this.p[1-this.p.indexOf(f)];
  f.dx=f.dz=0;
  f.t++;
  for(const k of Object.keys(f.cool))f.cool[k]=Math.max(0,f.cool[k]-1);
  f.cd=f.cool.draw||0;f.flash=Math.max(0,f.flash-1);
  if(f.chain>0&&!--f.chain)f.combo=0;
  f.queue=f.queue.filter(k=>k.expires>=this.frame);
  if(f.push){const [dx,dz]=f.pushDir||groundVector(f,0,-1);f.x+=dx*f.push*.21;f.z+=dz*f.push*.21;f.push*=.79;if(f.push<.001)f.push=0}
  if(f.limit&&f.t>=f.limit)enter(f,'idle');
  if(f.state==='guard'&&!f.guard)enter(f,'idle');
  const m=moves[f.state],cmd=f.queue[0]?.key;
  const cancel=m&&f.confirm&&f.t>=m.end-1;
  const escape=m&&(f.t<m.start-3||f.t>=m.end+4||cancel);
  if(cmd==='evade'&&(neutral(f)||f.state==='guard'||escape)&&f.qi>=16){
   f.qi-=16;f.queue.shift();enter(f,'evade',26);
   const mag=Math.hypot(f.move,f.moveZ||0);f.evadeDir=mag>.1?[f.move/mag,(f.moveZ||0)/mag]:null;
  }else if(f.guard&&neutral(f)&&weaponCount(f)>0)enter(f,'guard');
  else if(cmd&&cmd!=='evade'&&(neutral(f)||cancel)){
   const key=cmd==='light'?(dual(f)?'twin':f.weapons[0]===null?'palm':({slash:'back',back:'thrust'}[f.state]||'slash')):
     cmd==='heavy'?(dual(f)?'twinHeavy':f.weapons[0]===null?'palmHeavy':'heavy'):cmd;
   const next=moves[key];
   f.queue.shift();
   if(Object.hasOwn(arts,key)&&!canUse(f,key)){
    this.event(key==='ride'?'御剑飞行已移至交通动作库':key==='catch'&&weaponCount(f)>0?'无空闲手夺剑':'需要手持剑',f,f,null);
   }else if(f.qi>=next.cost&&!f.cool[key]){
    f.qi-=next.cost;if(next.cool)f.cool[key]=next.cool;f.cd=f.cool.draw||0;
    enter(f,key,next.total);
    const gap=gapBetween(f,other);
    f.stride=Math.min(next.step,Math.max(0,gap-(key.startsWith('palm')?.90:1.14)));
   }else{
    this.event(f.cool[key]?'冷却中':'体力不足',f,f,null);
   }
  }
  if(neutral(f)){
   const x=clamp(f.move,-1,1),z=clamp(f.moveZ||0,-1,1),mag=Math.hypot(x,z),scale=.047/Math.max(1,mag);
   const dx=x*scale,dz=z*scale;
   if(Boolean(mag)!==(f.state==='walk'))enter(f,mag?'walk':'idle');
   f.x+=dx;f.z+=dz;f.dx=dx;f.dz=dz;
   f.gait+=Math.hypot(dx,dz)*9;
   f.qi=Math.min(100,f.qi+.65);
  }
  if(f.state==='evade'){
   const amount=ease(f.t,1,18)-ease(f.t-1,1,18);
   if(f.evadeDir){f.x+=f.evadeDir[0]*.75*amount;f.z+=f.evadeDir[1]*.75*amount}
   else forwardBy(f,-.46*amount);
  }
  if(f.state==='ride'&&f.t>=8&&f.t<=41){
   const v=f.move?clamp(f.move,-1,1)*.071:f.dir*.047;
   if(v*f.dir<0||gapBetween(f,other)>1.13)forwardBy(f,v*f.dir);
  }
  if(f.state==='echo'&&gapBetween(f,other)>1.17)for(const k of [9,24,39])
   forwardBy(f,.37*(ease(f.t,k-5,k+2)-ease(f.t-1,k-5,k+2)));
  if(moves[f.state]?.windows&&gapBetween(f,other)>1.13){
   const start=moves[f.state].windows[1][1];
   forwardBy(f,.25*(ease(f.t,start-6,start+2)-ease(f.t-1,start-6,start+2)));
  }
  const hit=moves[f.state];
  if(hit)forwardBy(f,f.stride*(ease(f.t,hit.start-6,hit.start+2)-ease(f.t-1,hit.start-6,hit.start+2)));
 }
 startGrapple(victim,captor,h){
  const slot=h.slot,weapon=victim.weapons[slot],axis=(slot===0?victim.blade:victim.leftBlade).map(p=>p.slice());
  const capture=closest(axis,[h.point,h.point]);
  this.interrupt(victim,'pinned',46,0);enter(captor,'bind',34);
  const g={victim,captor,slot,weapon,t:0,initial:axis,axis,contact:capture.s,grip:capture.point,transferred:false,advance:0};
  this.grapple=g;victim.grapple=captor.grapple=g;
  this.freeze=5;this.event('接刃',captor,victim,h.point);
 }
 updateGrapple(){
  const g=this.grapple;if(!g)return;
  const {captor:c,victim:v}=g;
  if(c.state!=='bind'||(!g.transferred&&v.state!=='pinned')){
   c.grapple=v.grapple=null;this.grapple=null;return;
  }
  const t=++g.t,turn=ease(t,5,22),recover=ease(t,22,34);
  // Move the capture side into range before the exchange. The support-foot IK
  // takes actual steps instead of translating both planted feet.
  const advance=.125*ease(t,0,11)*(1-.24*ease(t,22,34));
  const shift=Math.max(0,Math.min(advance-g.advance,gapBetween(c,v)-.86));
  const delta=advance<g.advance?advance-g.advance:shift;
  forwardBy(c,delta);g.advance+=delta;
  const lerp=(a,b,u)=>a.map((x,i)=>x+(b[i]-x)*u);
  const [fx,fz]=groundVector(c,.14,-.075);
  const final=[(c.x+v.x)/2+fx,1.16,(depth(c)+depth(v))/2+fz],stance=worldPoint(c,.34,1.10,.30);
  if(t===22)g.releaseHilt=final.slice();
  // A continuous loaded arc, followed by the inward exchange and recovery.
  const h=lerp(lerp(g.initial[0],g.releaseHilt||final,turn),stance,recover);
  const arc=ease(t,0,8)*(1-ease(t,8,22));
  const [ax,az]=groundVector(c,.055*arc,0);h[0]+=ax;h[1]+=.065*arc;h[2]+=az;
  const vec=g.initial[1].map((x,i)=>x-g.initial[0][i]);
  const [trx,trz]=groundVector(c,.30,.48),finishDir=[trx,.82,trz],idle=axisFromPose(c,dualPose(c,1),1.03);
  const rest=idle[1].map((x,i)=>x-idle[0][i]);
  const d=lerp(lerp(vec,finishDir,turn),rest,recover);
  const n=Math.hypot(...d)||1;
  g.axis=[h,h.map((x,i)=>x+d[i]*1.03/n)];
  const slide=g.contact*(1-ease(t,2,15));
  g.grip=lerp(g.axis[0],g.axis[1],slide);
  if(t===22&&!g.transferred){
   if(v.weapons[g.slot]!==g.weapon||c.weapons[1]!==null){c.grapple=v.grapple=null;this.grapple=null;return}
   v.weapons[g.slot]=null;c.weapons[1]=g.weapon;g.transferred=true;
   v.grapple=null;this.interrupt(v,'recoil',24,.31);
   v.releaseGrip={point:g.axis[0].slice(),slot:g.slot};
   this.freeze=3;this.event('夺剑',c,v,g.axis[0]);
  }
 }
 tick(){
  this.events=[];
  if(this.over){
   for(const f of this.p){
    if(f.state==='ko')f.t=Math.min(45,f.t+1);
    else if(f.limit&&++f.t>=f.limit)enter(f,'idle');
    f.blade=this.pose?this.pose(f):sword(f);
    if(!this.pose)f.leftBlade=leftSword(f);
   }
   return;
  }
  if(this.freeze){this.freeze--;return}
  this.frame++;
  const [l,r]=this.p;
  faceTarget(l,r);faceTarget(r,l);
  const start=this.p.map(f=>[f.x,f.z]);
  for(const f of this.p)this.advance(f);
  // Symmetric planar separation, including when the fighters swap sides.
  for(const f of this.p){f.x=clamp(f.x,-3.6,3.6);f.z=clamp(f.z,-3.6,3.6)}
  const gap=gapBetween(l,r);
  if(gap<.85){
   const dx=gap>1e-6?(r.x-l.x)/gap:Math.sin(heading(l)),dz=gap>1e-6?(r.z-l.z)/gap:Math.cos(heading(l));
   const midX=(l.x+r.x)/2,midZ=(l.z+r.z)/2;
   const cx=clamp(midX,-3.6+Math.abs(dx)*.425,3.6-Math.abs(dx)*.425);
   const cz=clamp(midZ,-3.6+Math.abs(dz)*.425,3.6-Math.abs(dz)*.425);
   l.x=cx-dx*.425;r.x=cx+dx*.425;l.z=cz-dz*.425;r.z=cz+dz*.425;
  }
  for(const [i,f] of this.p.entries())if(f.state==='walk'){f.dx=f.x-start[i][0];f.dz=f.z-start[i][1]}
  l.gap=r.gap=gapBetween(l,r);l.high=r.state==='heavy';r.high=l.state==='heavy';
  this.updateGrapple();l.gap=r.gap=gapBetween(l,r);
  for(const [f,other] of [[l,r],[r,l]]){f.targetX=other.x;f.targetZ=other.z;}
  for(const f of this.p){
   f.previous=f.blade;f.previousLeft=f.leftBlade;f.oldBody=f.body;f.oldCatchHand=f.catchHand;
   f.leftBlade=null;f.catchHand=null;
   f.blade=this.pose?this.pose(f):sword(f);f.previous??=f.blade;
   f.leftBlade??=leftSword(f);f.previousLeft??=f.leftBlade;
   f.body=torso(f);f.oldBody??=f.body;
  }
  let clash=null;
  if(attacking(l)&&attacking(r))for(const a of strikeSegments(l))for(const b of strikeSegments(r)){
   if(!a.armed||!b.armed)continue;
   const h=sweep(edge(a.old),edge(a.now),edge(b.old),edge(b.now),.054);
   if(h&&(!clash||h.time<clash.time))clash=h;
  }
  const hits=[];
  for(const [a,b] of [[l,r],[r,l]]){
   const m=moves[a.state];
   if(!attacking(a)||invincible(b))continue;
   const p=contact(a,b);if(p)hits.push([a,b,p,m]);
  }
  if(clash&&hits.every(h=>h[2].time>=clash.time)){
   for(const f of this.p)this.interrupt(f,'recoil',16,.23);
   this.freeze=4;this.event('交锋',l,r,clash.point);return;
  }
  if(hits.length===2&&hits.every(h=>h[2].type==='body')&&Math.abs(hits[0][2].time-hits[1][2].time)<.001){
   for(const [a,b,h,m] of hits){
    b.hp=Math.max(0,b.hp-m.damage);b.flash=10;
    this.interrupt(b,b.hp?'stun':'ko',m.stun,m.push);
    this.event('互击',a,b,h.point,m.damage);
   }
   this.over=!l.hp||!r.hp;this.freeze=4;return;
  }
  hits.sort((x,y)=>x[2].time-y[2].time);
  for(const [a,b,h,m] of hits){
   if(!attacking(a))continue;
   const p=h.point;
   a.landed.add(h.id);a.spent=true;
   if(h.type==='shield'){
    if(a.state!=='myriad')this.interrupt(a,'recoil',22,.34);
    this.freeze=3;this.event('护体',b,a,p);return;
   }
   if(h.type==='catch'){
    this.startGrapple(a,b,h);return;
   }
   if(h.type==='guard'){
    if(b.t<=6){
     this.interrupt(a,'recoil',33,.44);b.qi=Math.min(100,b.qi+14);
     this.freeze=6;this.event('弹反',b,a,p);return;
    }
    b.qi=Math.max(0,b.qi-(a.state==='heavy'?55:23));
    if(b.qi>0){this.interrupt(a,'recoil',13,.15);b.push=.14;b.pushDir=awayFrom(b,a);this.freeze=3;this.event('格挡',a,b,p);return}
   }
   const broken=h.type==='guard',counter=!!moves[b.state],twin=!!m.windows;
   b.hp=Math.max(0,b.hp-m.damage);b.flash=10;
   this.interrupt(b,!b.hp?'ko':broken?'break':'stun',broken?55:m.stun,m.push);
   a.confirm=true;a.combo++;a.chain=46;
   this.freeze=(a.state==='heavy'||a.state==='twinHeavy')?6:3;
   this.event(!b.hp?'胜负已分':broken?'破防':twin?(h.slot===0?'右剑命中':'左剑命中'):counter?'打断':'命中',a,b,p,m.damage);
   if(!b.hp)this.over=true;
  }
 }
}
export function opponent(game,mode){
 const [a,b]=game.p;
 b.move=b.moveZ=0;b.guard=mode==='guard';
 if(mode!=='duel'||game.over||game.freeze||!neutral(b))return;
 const d=gapBetween(a,b),phase=game.frame%150;
 // Occasionally circle instead of approaching on a rail, then re-enter range.
 if(weaponCount(b)&&phase>=62&&phase<86&&d>=1.45&&d<=2.4&&!b.queue.length){
  const x=(a.x-b.x)/d,z=(a.z-b.z)/d,sign=Math.floor(game.frame/150)%2?1:-1;
  b.move=x*.18-z*sign*.88;b.moveZ=z*.18+x*sign*.88;return;
 }
 if(d>(weaponCount(b)?1.65:1.19)){b.move=(a.x-b.x)/d;b.moveZ=(a.z-b.z)/d;return}
 if(game.frame%9===0&&!b.queue.length)game.input(1,(weaponCount(b)?['heavy','light','light','draw']:['light','heavy','light','heavy'])[Math.floor(game.frame/39)%4]);
}


// Exercises use the same inputs and collision path as live play.
export const drills=[
 ['myriad',3.1,110],['echo',1.72,94],
 ['catch',1.56,230],['draw',2.48,74],['ward',3.1,108]
];
export function drillInput(g,i,t){
 const [key]=drills[i];
 if(t===9){
  g.input(0,key);
  if(key==='catch')g.input(1,'light');
  if(key==='ward')g.input(1,'myriad');
 }
 if(key==='catch'&&t>35){
  const [a,b]=g.p;
  if(dual(a)&&neutral(a)&&!a.queue.length){
   if(!a.demoCuts){g.input(0,'light');a.demoCuts=1}
   else if(a.demoCuts===1){if(gapBetween(a,b)>1.55){const d=gapBetween(a,b);a.move=(b.x-a.x)/d;a.moveZ=(b.z-a.z)/d;}else{a.move=a.moveZ=0;g.input(0,'heavy');a.demoCuts=2}}
  }
 }

}


// Choreographed free-roaming sparring. These are movement inputs, not root teleports.
// A circle preserves a safe weapon distance; close, strike, withdraw, then reverse.
export const FOOTWORK_TICKS=480;
export function footworkInput(game,t){
 const [a,b]=game.p;
 for(const f of game.p){f.move=f.moveZ=0;f.guard=false;}
 const d=Math.max(.001,gapBetween(a,b)),x=(b.x-a.x)/d,z=(b.z-a.z)/d;
 const steer=(f,forward,side)=>{
  const sign=f===a?1:-1;
  f.move=sign*(x*forward-z*side);f.moveZ=sign*(z*forward+x*side);
 };
 // Orbit / step out: no attacks queued so both characters turn continuously.
 if(t<85||(t>=178&&t<264)||(t>=356&&t<FOOTWORK_TICKS)){
  const sign=t<85?1:t<264?-1:1,r=clamp((d-2.35)*.9,-.7,.7);
  steer(a,r,sign*.82);steer(b,r,sign*.82);return;
 }
 const attacker=t<178?a:b,defender=attacker===a?b:a,slot=game.p.indexOf(attacker);
 if(t===85||t===264)attacker.demoStrikes=0;
 if(d>1.55)steer(attacker,1,0);
 // Real collision windows, not scripted damage. Retreat and face after two strikes.
 if(neutral(attacker)&&d<=1.62&&!attacker.queue.length&&(attacker.demoStrikes||0)<2){
  game.input(slot,attacker.demoStrikes?'heavy':'light');attacker.demoStrikes=(attacker.demoStrikes||0)+1;
 }
 if(attacker.demoStrikes===2&&neutral(attacker))steer(attacker,-.75,.32);
}
