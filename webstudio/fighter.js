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
 let state={},prev,owner;
 function pose(f){
  if(owner!==f){owner=f;prev=null;state={}}
  for(const [o,p,q] of rest){o.position.copy(p);o.quaternion.copy(q)}
  const raw=bladePose(f),p={...raw};
  if(prev)for(const key in p)p[key]=T.MathUtils.lerp(prev[key],raw[key],moves[f.state]&&f.t>4?.91:.46);
  prev=p;
  const rad=Math.PI/180,face=euler(0,f.dir*Math.PI/2),ko=f.state==='ko'?ease(f.t,0,24):0;
  group.position.set(f.x,0,-p.side*f.dir);
  group.quaternion.copy(face);
  const local=(x,y,z)=>new V(x,y,z).applyQuaternion(face).add(group.position);
  const relative=(x,y,z)=>new V(x,y,z).applyQuaternion(face);
  const walk=f.state==='walk',bob=walk?.036*Math.abs(Math.sin(f.gait)):.008*Math.sin(f.t*.08);
  const hip=local(0,.909-p.drop+bob-ko*.53,-.04-ko*.19);
  b.Hips.position.copy(b.Hips.parent.worldToLocal(hip));
  orient(b.Hips,face.clone().multiply(euler(p.lean*.003-ko*1.26,p.twist*.007)));
  orient(b.Spine,face.clone().multiply(euler(p.lean*rad-ko*1.14,p.twist*rad)));
  orient(b.Head,face.clone().multiply(euler(p.lean*.006-ko*1.1,p.twist*.004)));
  for(const [name,s] of [['Right',-1],['Left',1]]){
   const foot=b[name+'Foot'],leg=b[name+'Leg'],upper=b[name+'UpLeg'];
   const step=walk?s*Math.cos(f.gait):0;
   const rise=walk?.12*Math.max(0,s*Math.sin(f.gait)):0;
   const ankle=local(s*.144,.079+rise,-s*.19+step*.19+ko*.35);
   solve(upper,leg,foot,ankle,relative(s*.24,.08,1));
   orient(foot,face.clone().multiply(euler(-ko*.8,s*.13)));
   const arm=b[name+'Arm'],elbow=b[name+'ForeArm'],hand=b[name+'Hand'];
   const goal=s<0?local(p.x,p.y-ko*.68,p.z):local(.3+p.twist*.002,1.14-p.drop*.65-ko*.68,.28-p.twist*.004);
   solve(arm,elbow,hand,goal,relative(s*.78,-1,-.42));
  }
  if(cloth.length)simulate(b,cloth,state,.6,true);
  const h=pos(b.RightHand);
  const dir=relative(Math.sin(p.az*rad)*Math.cos(p.el*rad),Math.sin(p.el*rad),Math.cos(p.az*rad)*Math.cos(p.el*rad));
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
 return {group,sword,pose,bones:b};
}
