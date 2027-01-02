import {altitude,ramp} from './techniques.mjs';
import * as T from 'three';
import {dress,simulate} from './drape.js';
import {bladePose,ease,moves} from './combat.mjs';
const V=T.Vector3,Q=T.Quaternion;
const pos=b=>b.getWorldPosition(new V()),rot=b=>b.getWorldQuaternion(new Q());
const orient=(bone,q)=>bone.quaternion.copy(rot(bone.parent).invert().multiply(q));
const euler=(pitch,yaw=0,roll=0)=>new Q().setFromEuler(new T.Euler(pitch,yaw,roll,'YXZ'));
function aim(a,b,target){
 const origin=pos(a);
 const delta=new Q().setFromUnitVectors(pos(b).sub(origin).normalize(),target.clone().sub(origin).normalize());
 orient(a,delta.multiply(rot(a)));
}
function solve(a,b,c,target,pole){
 const origin=pos(a),v=target.clone().sub(origin),u=pos(b).distanceTo(origin),w=pos(c).distanceTo(pos(b));
 const d=T.MathUtils.clamp(v.length(),Math.abs(u-w)+.0001,u+w-.0001);
 v.normalize();
 const side=pole.projectOnPlane(v).normalize(),x=(u*u-w*w+d*d)/(2*d);
 aim(a,b,origin.clone().addScaledVector(v,x).addScaledVector(side,Math.sqrt(Math.max(0,u*u-x*x))));
 aim(b,c,origin.addScaledVector(v,d));
}
const names={Hips:'Hips',Spine:'Spine',Head:'Head'};
for(const [word,s] of [['Left','L'],['Right','R']]){
 for(const [a,b] of Object.entries({Arm:'Arm',ForeArm:'Elbow',Hand:'Hand',UpLeg:'Thigh',Leg:'Knee',Foot:'Foot'}))
  names[word+a]=b+'_'+s;
}
export function fighter(model){
 const group=new T.Group();group.add(model);
 const b=Object.fromEntries(Object.entries(names).map(([key,n])=>[key,model.getObjectByName(n)]));
 if(Object.values(b).some(x=>!x?.isBone))throw Error('需要战斗绑定版人形骨架');
 group.updateMatrixWorld(true);
 const foot=b.RightFoot,knee=b.RightLeg;
 group.scale.setScalar(.855/(pos(knee).distanceTo(pos(foot))+pos(knee).distanceTo(pos(b.RightUpLeg))));
 group.updateMatrixWorld(true);
 const cloth=dress(model,b),rest=[];
 model.traverse(o=>{
  if(o.isBone)rest.push([o,o.position.clone(),o.quaternion.clone()]);
  if(o.isMesh)o.frustumCulled=false;
 });
 const sword=new T.Group(),steel=new T.MeshStandardMaterial({color:0xe1f9ff,metalness:.3,roughness:.3});
 const gold=new T.MeshStandardMaterial({color:0xf9ba5b});
 for(const [length,width,y,mat] of [[.86,.024,.55,steel],[.24,.022,0,gold],[.032,.094,.115,gold]]){
  const m=new T.Mesh(new T.CylinderGeometry(y===.55?.007:width,width,length,8),mat);
  m.position.y=y;sword.add(m);
 }
 const tip=new T.Mesh(new T.ConeGeometry(.01,.1,6),steel);tip.position.y=1.03;sword.add(tip);
 let state={},prev,owner,feet=[],stride=null;
 // A planted ankle stays in world coordinates. Only the swing foot chases a
 // moving target, with a short airborne phase for dashes and large knockback.
 function plan(f,targets,air){
  if(!feet.length||air){
   stride=null;
   feet=targets.map(p=>p.clone());
   return feet;
  }
  const errors=feet.map((p,i)=>p.distanceTo(targets[i]));
  if(!stride&&Math.max(...errors)>.092){
   const i=errors[0]>errors[1]?0:errors[1]>errors[0]?1:f.move*f.dir<0?1:0;
   const from=feet[i].clone(),lead=f.state==='walk'?f.move*.13:0;
   const to=targets[i].clone();to.x+=lead;
   stride={i,from,to,t:0,duration:f.state==='walk'?6:5};
  }
  if(stride){
   const {i,from,to,duration}=stride;
   const u=++stride.t/duration;
   feet[i].lerpVectors(from,to,ramp(u,0,1));feet[i].y+=.095*Math.sin(u*Math.PI);
   if(u>=1)stride=null;
  }
  return feet;
 }
 function pose(f){
  if(owner!==f){owner=f;prev=null;state={};feet=[];stride=null}
  for(const [o,p,q] of rest){o.position.copy(p);o.quaternion.copy(q)}
  const raw=bladePose(f),p={...raw};
  if(prev)for(const key in p){
   const m=moves[f.state],striking=m&&f.t>=m.start-3&&f.t<=m.end+1;
   const factor=f.state==='myriad'?.65:striking?.91:m?.68:.46;
   p[key]=T.MathUtils.lerp(prev[key],raw[key],factor);
  }
  prev=p;
  const rad=Math.PI/180,face=euler(0,f.dir*Math.PI/2),ko=f.state==='ko'?ease(f.t,0,24):0;
  const flying=f.state==='ride',lift=altitude(f);
  const dash=f.state==='draw'?Math.sin(Math.PI*ramp(f.t,9,20)):0;
  group.position.set(f.x,lift+.115*dash,-p.side*f.dir);
  group.quaternion.copy(face);
  const local=(x,y,z)=>new V(x,y,z).applyQuaternion(face).add(group.position);
  const relative=(x,y,z)=>new V(x,y,z).applyQuaternion(face);
  const walk=f.state==='walk',bob=walk?-.045-.025*Math.abs(Math.sin(f.gait)):.008*Math.sin(f.t*.08);
  const goals=[-1,1].map(s=>local(s*(flying?.036:.144),.079,-s*.16+ko*.35));
  const anchors=plan(f,goals,flying||dash>.001||ko>0);
  f.feet=anchors.map((p,i)=>({point:p.toArray(),planted:!flying&&!dash&&!ko&&stride?.i!==i}));
  const hip=local(0,.909-p.drop+bob-ko*.53,-.04-ko*.19);
  b.Hips.position.copy(b.Hips.parent.worldToLocal(hip));
  orient(b.Hips,face.clone().multiply(euler(p.lean*.003-ko*1.26,p.twist*.007)));
  orient(b.Spine,face.clone().multiply(euler(p.lean*rad-ko*1.14,p.twist*rad)));
  orient(b.Head,face.clone().multiply(euler(p.lean*.006-ko*1.1,p.twist*.004)));
  // Lower the pelvis just enough for both IK chains to reach their anchors.
  if(!ko){
   let lower=0;
   for(const [i,side] of ['Right','Left'].entries()){
    const upper=b[side+'UpLeg'],joint=b[side+'Leg'],end=b[side+'Foot'];
    const length=pos(upper).distanceTo(pos(joint))+pos(joint).distanceTo(pos(end))-.001;
    const v=pos(upper).sub(anchors[i]);
    lower=Math.max(lower,v.y-Math.sqrt(Math.max(0,length*length-v.x*v.x-v.z*v.z)));
   }
   b.Hips.position.y-=Math.min(.16,lower)/group.scale.y;
  }
  for(const [name,s] of [['Right',-1],['Left',1]]){
   const foot=b[name+'Foot'],leg=b[name+'Leg'],upper=b[name+'UpLeg'];
   const index=s===-1?0:1;
   solve(upper,leg,foot,anchors[index],relative(s*.24,.08,1));
   f.feet[index].solved=pos(foot).toArray();
   orient(foot,face.clone().multiply(euler(-ko*.8,s*.13)));
   const arm=b[name+'Arm'],elbow=b[name+'ForeArm'],hand=b[name+'Hand'];
   const goal=s<0?local(p.x,p.y-ko*.68,p.z):local(.3+p.twist*.002,1.14-p.drop*.65-ko*.68,.28-p.twist*.004);
   if(f.state==='myriad'&&s>0){
    const t=f.t,wind=ramp(t,0,9)*(1-ramp(t,14,23)),lift=ramp(t,7,22)*(1-ramp(t,27,36));
    const release=ramp(t,23,36)*(1-ramp(t,52,86));
    goal.add(relative(.20*wind+.15*lift, .16*lift-.13*release, -.14*wind+.22*release));
   }
   if(flying)goal.copy(local(s*.57,1.2+s*.08,.1));
   if(f.state==='catch')goal.copy(local(s*.046,1.13,.41));
   if(f.state==='bind')goal.fromArray(f.lock).add(relative(.04*s,-.04,0));
   if(f.state==='pinned'&&s<0)goal.fromArray(f.lock[0]);
   solve(arm,elbow,hand,goal,relative(s*.78,-1,-.42));
  }
  if(cloth.length)simulate(b,cloth,state,.6,true);
  sword.visible=!['catch','bind'].includes(f.state);
  const h=pos(b.RightHand);
  if(flying){
   h.copy(local(0,.017,-.45));
   sword.position.copy(h);
   sword.quaternion.setFromUnitVectors(new V(0,1,0),relative(0,0,1));
   sword.scale.set(3.6,1.19,3.6);
   return [h.toArray(),h.clone().add(relative(0,0,1.22)).toArray()];
  }
  sword.scale.setScalar(1);
  const dir=relative(Math.sin(p.az*rad)*Math.cos(p.el*rad),Math.sin(p.el*rad),Math.cos(p.az*rad)*Math.cos(p.el*rad));
  if(f.state==='pinned')dir.fromArray(f.lock[1]).sub(h).normalize();
  // Keep the follow-through beside the opponent, even at minimum range.
  if(f.spent&&f.gap&&moves[f.state]){
   const dx=f.x+f.dir*f.gap-h.x,dz=-h.z;
   const d=Math.hypot(dx,dz),flat=Math.hypot(dir.x,dir.z);
   const along=(dx*dir.x+dz*dir.z)/(flat*flat+1e-8);
   if(d>.05&&along>0&&along<1.3&&Math.abs(dx*dir.z-dz*dir.x)<flat*.24){
    const turn=Math.asin(Math.min(.95,.24/d))*(f.state==='back'?-1:1);
    dir.x=flat*(dx*Math.cos(turn)-dz*Math.sin(turn))/d;
    dir.z=flat*(dz*Math.cos(turn)+dx*Math.sin(turn))/d;
   }
  }
  sword.position.copy(h);
  sword.quaternion.setFromUnitVectors(new V(0,1,0),dir);
  return [h.toArray(),h.clone().addScaledVector(dir,1.03).toArray()];
 }
 // The catalog has shared-space skeleton trajectories. Retarget with the same IK
 // chains as live play, retaining source hip rotation, weapon axes and foot targets.
 function replay(frame,reset=false,advance=true){
  if(reset){owner=null;prev=null;state={};feet=[];stride=null}
  for(const [o,p,q] of rest){o.position.copy(p);o.quaternion.copy(q)}
  const p=Object.fromEntries(Object.entries(frame.p).map(([k,v])=>[k,new V(...v)]));
  const axis=euler(0,Math.PI/2);
  const turn=k=>axis.clone().multiply(new Q(...frame.q[k]).normalize());
  group.position.set(p.Hips.x,0,p.Hips.z);group.quaternion.copy(axis);
  group.updateMatrixWorld(true);
  b.Hips.position.copy(b.Hips.parent.worldToLocal(p.Hips.clone()));
  orient(b.Hips,turn('Hips'));orient(b.Spine,turn('Chest'));orient(b.Head,turn('Head'));
  for(const side of ['Left','Right']){
   const pole=(a,c,end)=>p[c].clone().sub(p[a]).projectOnPlane(p[end].clone().sub(p[a]).normalize());
   const f=side+'Foot',l=side+'Leg',u=side+'UpLeg';
   solve(b[u],b[l],b[f],p[f],pole(u,l,f));orient(b[f],turn(f));
   const a=side+'Arm',e=side+'ForeArm',h=side+'Hand';
   const gripped=side==='Right'&&frame.weapon&&p[h].distanceTo(new V(...frame.weapon[0]))<.22;
   const grip=gripped?new V(...frame.weapon[0]):p[h];
   // Compensate shoulder proportions conservatively before solving a shared weapon grip.
   if(gripped){
    const shoulder=pos(b[a]),reach=grip.clone().sub(shoulder);
    const length=pos(b[e]).distanceTo(shoulder)+pos(b[h]).distanceTo(pos(b[e]));
    const excess=Math.max(0,reach.length()-length+.001);
    if(excess>0){
     const shift=Math.min(.065,excess);
     b[a].position.copy(b[a].parent.worldToLocal(shoulder.addScaledVector(reach.normalize(),shift)));
     const stretch=Math.min(1.15,Math.max(1,(grip.distanceTo(pos(b[a]))+.001)/length));
     b[e].position.multiplyScalar(stretch);b[h].position.multiplyScalar(stretch);
    }
   }
   solve(b[a],b[e],b[h],grip,pole(a,e,h));
  }
  if(cloth.length&&advance)simulate(b,cloth,state,.6,true);
  sword.visible=!!frame.weapon;
  if(!frame.weapon)return null;
  const [h,tip]=frame.weapon.map(v=>new V(...v)),dir=tip.clone().sub(h);
  sword.position.copy(h);sword.quaternion.setFromUnitVectors(new V(0,1,0),dir.clone().normalize());
  sword.scale.set(1,dir.length()/1.03,1);
  return frame.weapon;
 }
 return {group,sword,pose,replay,bones:b};
}
