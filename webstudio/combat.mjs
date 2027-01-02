import {arts,active,artPose,altitude,shield,volley,cutting,cutIndex,sweep,edge} from './techniques.mjs';
// One deterministic 60 Hz duel. Distances in metres, each fighter faces local +Z.
export const moves={
 slash:{name:'横斩',start:9,end:16,total:30,damage:9,cost:7,step:.25,stun:21,push:.13},
 back:{name:'回锋',start:8,end:15,total:29,damage:10,cost:8,step:.26,stun:22,push:.15},
 thrust:{name:'追刺',start:10,end:16,total:34,damage:13,cost:10,step:.35,stun:26,push:.31},
 heavy:{name:'破势',start:23,end:32,total:54,damage:22,cost:20,step:.38,stun:35,push:.63},
 ...arts
};
export const labels={bind:'锁刃',pinned:'被制',idle:'待机',walk:'走位',guard:'格挡',evade:'侧闪',stun:'受击',break:'破防',recoil:'反震',ko:'倒地'};
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
export function ease(t,a,b){const v=clamp((t-a)/(b-a));return v*v*(3-2*v)}
const fighter=d=>({dir:d,x:-d*1.02,hp:100,qi:100,state:'idle',t:0,limit:0,push:0,
 queue:[],cool:{},landed:new Set(),guard:false,move:0,combo:0,chain:0,confirm:false,spent:false,cd:0,gait:0,flash:0});
const neutral=f=>['walk','idle'].includes(f.state);
const invincible=f=>f.state==='evade'&&f.t>=2&&f.t<=15;
export function phase(f){
 const m=moves[f.state];
 if(!m)return labels[f.state];
 return m.name+' · '+(f.t<m.start?'起手':f.t<=m.end?'出招':'收势');
}
function enter(f,state,limit=0){
 f.landed.clear();f.lock=null;f.state=state;f.t=0;f.limit=limit;f.confirm=false;f.spent=false;
}
export function bladePose(f){
 const t=f.t,m=moves[f.state],s=f.state;
 let x=-.26,y=1.06,z=.31,az=6,el=53,lean=6,twist=-15,drop=.055,side=0;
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
 }else if(neutral(f)){const breath=Math.sin(t*.10);az=-32+2.4*breath;el=63+1.8*breath;y+=.009*breath
 }else if(s==='guard'){
  x=f.high?.01:-.045;y=.96;z=.36;az=85;el=f.high?81:54;drop=.12;twist=19;
 }else if(s==='evade'){
  const w=ease(t,0,6)*(1-ease(t,15,26));
  side=.49*w;drop+=w*.21;twist-=w*67;lean+=w*22;az-=w*55;
 }else if(['stun','break','recoil','ko'].includes(s)){
  const w=ease(t,0,4)*(s==='ko'?1:1-ease(t,5,f.limit));
  lean-=w*(s==='break'?44:27);twist+=w*37;drop+=w*.14;y+=.29*w;el+=49*w;
 }
 return {x,y,z,az,el,lean,twist,drop,side};
}
// Swept weapon samples against a vertical torso capsule, including fast cuts.
export function sword(f){
 const {x,y,z,az,el,side}=bladePose(f),d=f.dir,a=az*Math.PI/180,b=el*Math.PI/180;
 const h=[f.x+d*z,y+altitude(f),-d*(x+side)];
 const v=[d*Math.cos(a)*Math.cos(b),Math.sin(b),-d*Math.sin(a)*Math.cos(b)];
 return [h,h.map((x,i)=>x+v[i]*1.03)];
}
function torso(f){
 const p=bladePose(f),y=altitude(f)-p.drop,z=-f.dir*p.side;
 return [[f.x,.71+y,z],[f.x,1.53+y,z]];
}
function contact(a,b){
 const ranged=a.state==='myriad';
 let best=null;
 function check(old,cur,id){
  const test=(u,v,r,type)=>{
   const h=sweep(old,cur,u,v,r);
   if(h&&(!best||h.time<best.time))best={...h,type,id};
  };
  if(b.state==='ward'&&active(b)){
   const center=[b.x,1.08,0];
   test([center,center],[center,center],shield(b),'shield');
  }
  if(!ranged&&b.state==='catch'&&active(b)){
   const hand=[b.x+.41*b.dir,1.17,0];
   test([hand,hand],[hand,hand],.20,'catch');
  }
  if(!ranged&&b.state==='guard')test(edge(b.previous),edge(b.blade),.056,'guard');
  test(b.oldBody,b.body,.255,'body');
 }
 if(ranged){
  for(let i=0;i<24;i++){
   const id=Math.floor(i/6),age=a.t-26-id*7;
   if(age<1||age>26||a.landed.has(id))continue;
   check(volley({...a,t:a.t-1},i),volley(a,i),id);
  }
 }else check(edge(a.previous),edge(a.blade),a.state==='echo'?cutIndex(a.t):0);
 return best;
}
function attacking(f){
 const m=moves[f.state];
 if(!m?.damage||f.t<m.start||f.t>m.end)return false;
 if(f.state==='echo')return cutting(f)&&!f.landed.has(cutIndex(f.t));
 return f.state==='myriad'||!f.spent;
}
export class Duel{
 constructor(){this.p=[fighter(1),fighter(-1)];this.frame=0;this.freeze=0;this.events=[];this.over=false}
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
  enter(f,state,duration);f.queue=[];f.push=push;f.combo=f.chain=0;
 }
 advance(f){
  f.t++;
  for(const k of Object.keys(f.cool))f.cool[k]=Math.max(0,f.cool[k]-1);
  f.cd=f.cool.draw||0;f.flash=Math.max(0,f.flash-1);
  if(f.chain>0&&!--f.chain)f.combo=0;
  f.queue=f.queue.filter(k=>k.expires>=this.frame);
  if(f.push){f.x-=f.dir*f.push*.21;f.push*=.79;if(f.push<.001)f.push=0}
  if(f.limit&&f.t>=f.limit)enter(f,'idle');
  if(f.state==='guard'&&!f.guard)enter(f,'idle');
  const m=moves[f.state],cmd=f.queue[0]?.key;
  const cancel=m&&f.confirm&&f.t>=m.end-1;
  const escape=m&&(f.t<m.start-3||f.t>=m.end+4||cancel);
  if(cmd==='evade'&&(neutral(f)||f.state==='guard'||escape)&&f.qi>=16){
   f.qi-=16;f.queue.shift();enter(f,'evade',26);
  }else if(f.guard&&neutral(f))enter(f,'guard');
  else if(cmd&&cmd!=='evade'&&(neutral(f)||cancel)){
   const key=cmd==='light'?({slash:'back',back:'thrust'}[f.state]||'slash'):cmd;
   const next=moves[key];
   f.queue.shift();
   if(f.qi>=next.cost&&!f.cool[key]){
    f.qi-=next.cost;if(next.cool)f.cool[key]=next.cool;f.cd=f.cool.draw||0;
    enter(f,key,next.total);
    const gap=this.p[1].x-this.p[0].x;
    f.stride=Math.min(next.step,Math.max(0,gap-1.14));
   }else{
    this.event(f.cool[key]?'冷却中':'体力不足',f,f,null);
   }
  }
  if(neutral(f)){
   const dx=clamp(f.move,-1,1)*.047;
   if(Boolean(dx)!==(f.state==='walk'))enter(f,dx?'walk':'idle');
   f.x+=dx;f.gait+=dx*f.dir*9;
   f.qi=Math.min(100,f.qi+.65);
  }
  if(f.state==='evade')f.x-=f.dir*.46*(ease(f.t,1,18)-ease(f.t-1,1,18));
  if(f.state==='ride'&&f.t>=8&&f.t<=41){
   const v=f.move?clamp(f.move,-1,1)*.071:f.dir*.047;
   if(v*f.dir<0||this.p[1].x-this.p[0].x>1.13)f.x+=v;
  }
  if(f.state==='echo'&&this.p[1].x-this.p[0].x>1.17)for(const k of [9,24,39])
   f.x+=f.dir*.37*(ease(f.t,k-5,k+2)-ease(f.t-1,k-5,k+2));
  const hit=moves[f.state];
  if(hit)f.x+=f.dir*f.stride*(ease(f.t,hit.start-6,hit.start+2)-ease(f.t-1,hit.start-6,hit.start+2));
 }
 tick(){
  this.events=[];
  if(this.over){
   for(const f of this.p){
    if(f.state==='ko')f.t=Math.min(45,f.t+1);
    else if(f.limit&&++f.t>=f.limit)enter(f,'idle');
    this.pose?.(f);
   }
   return;
  }
  if(this.freeze){this.freeze--;return}
  this.frame++;
  for(const f of this.p)this.advance(f);
  const [l,r]=this.p;
  l.x=clamp(l.x,-3.6,2.75);r.x=clamp(r.x,-2.75,3.6);
  if(r.x-l.x<.85){const x=(l.x+r.x)/2;l.x=x-.425;r.x=x+.425}
  l.gap=r.gap=r.x-l.x;l.high=r.state==='heavy';r.high=l.state==='heavy';
  for(const f of this.p){
   f.previous=f.blade;f.oldBody=f.body;
   f.blade=this.pose?this.pose(f):sword(f);f.previous??=f.blade;
   f.body=torso(f);f.oldBody??=f.body;
  }
  const both=attacking(l)&&attacking(r)&&l.state!=='myriad'&&r.state!=='myriad';
  const clash=both&&sweep(edge(l.previous),edge(l.blade),edge(r.previous),edge(r.blade),.054);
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
  if(hits.length===2&&Math.abs(hits[0][2].time-hits[1][2].time)<.001){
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
    this.interrupt(a,'pinned',44,0);enter(b,'bind',18);
    b.lock=p;a.lock=a.blade;
    this.freeze=5;this.event('接刃',b,a,p);return;
   }
   if(h.type==='guard'){
    if(b.t<=6){
     this.interrupt(a,'recoil',33,.44);b.qi=Math.min(100,b.qi+14);
     this.freeze=6;this.event('弹反',b,a,p);return;
    }
    b.qi=Math.max(0,b.qi-(a.state==='heavy'?55:23));
    if(b.qi>0){this.interrupt(a,'recoil',13,.15);b.push=.14;this.freeze=3;this.event('格挡',a,b,p);return}
   }
   const broken=h.type==='guard',counter=!!moves[b.state];
   b.hp=Math.max(0,b.hp-m.damage);b.flash=10;
   this.interrupt(b,!b.hp?'ko':broken?'break':'stun',broken?55:m.stun,m.push);
   a.confirm=true;a.combo++;a.chain=46;
   this.freeze=a.state==='heavy'?6:3;
   this.event(!b.hp?'胜负已分':broken?'破防':counter?'打断':'命中',a,b,p,m.damage);
   if(!b.hp)this.over=true;
  }
 }
}
export function opponent(game,mode){
 const [a,b]=game.p;
 b.move=0;b.guard=mode==='guard';
 if(mode!=='duel'||game.over||game.freeze||!neutral(b))return;
 const d=b.x-a.x;
 if(d>1.65){b.move=-1;return}
 if(game.frame%9===0&&!b.queue.length)game.input(1,['heavy','light','light','draw'][Math.floor(game.frame/39)%4]);
}


// Exercises use the same inputs and collision path as live play.
export const drills=[
 ['myriad',3.1,110],['ride',3.05,85],['echo',1.72,94],
 ['catch',1.56,80],['draw',2.48,74],['ward',3.1,108]
];
export function drillInput(g,i,t){
 const [key]=drills[i];
 if(t===9){
  g.input(0,key);
  if(key==='catch')g.input(1,'light');
  if(key==='ward')g.input(1,'myriad');
 }
 if(key==='catch'&&t===45)g.input(0,'light');
 if(key==='ride'){g.p[0].move=t<37?1:-1;if(t===61)g.input(0,'draw')}
}
