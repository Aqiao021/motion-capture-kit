import * as T from 'three';
const V=T.Vector3,Q=T.Quaternion;
const pos=b=>b.getWorldPosition(new V()),rot=b=>b.getWorldQuaternion(new Q());
const down=new V(0,-1,0),up=new V(0,1,0);
const clamp=(v,l,h)=>Math.max(l,Math.min(v,h));
const smooth=(x,a,b)=>T.MathUtils.smoothstep(x,a,b);
function setWorld(b,q){
  b.quaternion.copy(rot(b.parent).invert().multiply(q));
}
function aim(b,end,target){
  const p=pos(b);
  const delta=new Q().setFromUnitVectors(pos(end).sub(p).normalize(),target.clone().sub(p).normalize());
  setWorld(b,delta.multiply(rot(b)));
}

// A capsule correction works in the normalized preview coordinate system.
// Use the measured flexion plane as the pole and preserve both segment lengths.
function outside(point,a,b,r,backup){
  const axis=b.clone().sub(a);
  const s=clamp(point.clone().sub(a).dot(axis)/Math.max(axis.lengthSq(),1e-9),0,1);
  const near=a.clone().addScaledVector(axis,s);
  const delta=point.clone().sub(near);
  if(delta.lengthSq()>=r*r)return;
  if(delta.lengthSq()<1e-10)delta.copy(backup);
  point.copy(near).addScaledVector(delta.normalize(),r);
}

export function refine(near,side,state){
  const upper=near[side+'Arm'],lower=near[side+'ForeArm'],hand=near[side+'Hand'];
  const origin=pos(upper),joint=pos(lower),wrist=pos(hand);
  const a=origin.distanceTo(joint),b=joint.distanceTo(wrist);
  if(Math.min(a,b)<.001)return;
  const sideAxis=origin.clone().sub(pos(near[(side==='Left'?'Right':'Left')+'Arm'])).normalize();
  const head=pos(near.Head),hip=pos(near.Hips),neck=head.clone().lerp(hip,.22);
  const width=origin.distanceTo(pos(near[(side==='Left'?'Right':'Left')+'Arm']));
  const goal=wrist.clone();
  outside(goal,hip,neck,width*.45,sideAxis);
  outside(goal,neck,head,width*.47,sideAxis);
  const knee=pos(near[side+'Leg']);
  outside(goal,pos(near[side+'UpLeg']),knee,width*.37,sideAxis);
  const axis=goal.clone().sub(origin);
  const d=clamp(axis.length(),Math.abs(a-b)+.00001,a+b);
  axis.normalize();
  if(axis.lengthSq()<.1)return;
  const pole=new V();
  outside(joint,hip,neck,width*.44,sideAxis);
  pole.copy(joint).sub(origin).projectOnPlane(axis);
  const old=state[side];
  if(pole.length()<.002)pole.copy(old||sideAxis).projectOnPlane(axis);
  if(pole.lengthSq()<1e-9)return;
  // Near extension, keep the last reliable bend plane instead of flipping the elbow.
  const reliability=smooth(pole.length()/a,.035,.23);
  pole.normalize();
  if(old)pole.lerp(old,.86-.78*reliability).projectOnPlane(axis).normalize();
  state[side]=pole.clone();
  const x=(a*a-b*b+d*d)/(2*d);
  const elbow=origin.clone().addScaledVector(axis,x).addScaledVector(pole,Math.sqrt(Math.max(0,a*a-x*x)));
  const handRot=rot(hand);
  aim(upper,lower,elbow);
  aim(lower,hand,origin.clone().addScaledVector(axis,d));
  setWorld(hand,handRot);
}

// Append joints in bind space. Never edit the source buffer or change unrelated skins.
function attach(parent,name,v){
  const bone=new T.Bone();
  bone.name=name;bone.position.copy(v);parent.add(bone);
  return bone;
}
function weight(mesh,joints,selector){
  const old=mesh.skeleton;
  const bones=old.bones.slice(),inv=old.boneInverses.map(q=>q.clone());
  for(const joint of joints){
    const index=bones.indexOf(joint.parent);
    if(index===-1)throw Error('服装骨架不完整');
    bones.push(joint);
    joint.updateMatrix();
    inv.push(joint.matrix.clone().invert().multiply(inv[index]));
  }
  const geo=mesh.geometry=mesh.geometry.clone();
  const {position:p,skinWeight:w,skinIndex:j}=geo.attributes;
  for(let i=0;i<p.count;i++){
    const entries=selector(p.getX(i),p.getY(i),p.getZ(i));
    if(!entries.length)continue;
    const keep=1-entries.reduce((s,e)=>s+e[1],0);
    const list=entries.map(([index,v])=>[index+old.bones.length,v]);
    for(let k=0;k<4;k++)list.push([j.getComponent(i,k),keep*w.getComponent(i,k)]);
    list.sort((a,b)=>b[1]-a[1]);list.length=4;
    const sum=list.reduce((s,e)=>s+e[1],0);
    j.setXYZW(i,...list.map(e=>e[0]));w.setXYZW(i,...list.map(e=>e[1]/sum));
  }
  mesh.skeleton=new T.Skeleton(bones,inv);
}

export function dress(model,byName){
  const meshes=[];
  model.traverse(o=>{if(o.isSkinnedMesh)meshes.push(o)});
  const hair=model.getObjectByName('Hair'),coat=model.getObjectByName('Coat');
  const compact=hair?.parent===byName.Head&&coat?.parent===byName.Hips&&
    hair.isBone&&coat.isBone&&byName.RightForeArm.name==='Elbow_R';
  if(!compact)return [];
  const links=[hair,coat];
  // This garment layout is specific to the split long-sleeve combat model.
  const counts=[37260,27303,8807,8472,3867,5052,5094,5303,3445,2177,2233,2011,
    4540,1460,1871,1405,1270,1413,1025,1307,1133,568,223];
  if(meshes.length===counts.length&&meshes.every((m,i)=>m.geometry.attributes.position.count===counts[i])){
    for(const [side,sign,parts] of [['Left',1,[3,5,19,21]],['Right',-1,[2,4,20,22]]]){
      const sleeve=attach(byName[side+'ForeArm'],'Drape'+side,new V(sign*.012,-.044,.006));
      links.push(sleeve);
      for(const index of parts)weight(meshes[index],[sleeve],(x,y)=>[[0,1-smooth(y,.46,.574)]]);
    }
    const panels=[1,-1].map((s,i)=>attach(byName.Hips,'Panel'+i,new V(.043*s,-.014,-.005)));
    const seams=[1,-1].map((s,i)=>attach(byName.Hips,'Seam'+i,new V(.032*s,.078,-.004)));
    const hem=attach(coat,'TrainTip',new V(0,-.235,0));
    links.push(...panels,...seams,hem);
    for(const index of [1,8])weight(meshes[index],[...panels,...seams,hem],(x,y,z)=>{
      const front=smooth(z,.008,.062)*(1-smooth(y,.493,.566));
      const left=smooth(x,-.032,.032);
      const seam=smooth(Math.abs(x),.04,.075)*(1-smooth(y,.505,.575))*
        smooth(y,.24,.395)*smooth(z,-.007,.01)*(1-smooth(z,.046,.087));
      return [[0,front*left*(1-seam)],[1,front*(1-left)*(1-seam)],[x>0?2:3,seam],[4,(1-smooth(y,.24,.38))*(1-front)*(1-seam)]];
    });
  }
  return links.map(b=>({b,pos:b.position.clone(),local:b.quaternion.clone()}));
}

function lag(state,key,anchor,amount){
  const history=state[key]??={p:anchor.clone(),v:new V(),offset:new V(),speed:new V()};
  const velocity=anchor.clone().sub(history.p);
  const impulse=velocity.clone().sub(history.v).multiplyScalar(-amount).clampLength(0,.09);
  history.speed.multiplyScalar(.76).addScaledVector(history.offset,-.19).add(impulse);
  history.offset.add(history.speed).clampLength(0,.22);
  history.v.copy(velocity);history.p.copy(anchor);
  return history.offset;
}

export function simulate(near,cloth,state,strength){
  const hip=pos(near.Hips),head=pos(near.Head);
  const lateral=pos(near.LeftUpLeg).sub(pos(near.RightUpLeg)).normalize();
  const ahead=lateral.clone().cross(up).normalize();
  const yaw=new Q().setFromUnitVectors(new V(0,0,1),ahead);
  const scale=pos(near.LeftUpLeg).distanceTo(pos(near.LeftLeg))/.43;
  const legs=['Left','Right'].map(s=>[pos(near[s+'UpLeg']),pos(near[s+'Leg']),pos(near[s+'Foot'])]);
  for(const {b} of cloth){
    const origin=pos(b),name=b.name;
    const lagged=lag(state,name,origin,1.6/scale).clone().multiplyScalar(strength);
    const dir=down.clone().add(lagged);
    if(name.startsWith('Drape')){
      const sign=name==='DrapeLeft'?1:-1;
      const [thigh,knee]=legs[sign===1?0:1];
      const fold=smooth(knee.y-thigh.y,-.38*scale,-.04*scale);
      dir.addScaledVector(lateral,sign*(.16+.65*fold));
      dir.addScaledVector(ahead,.18*fold);
      // Project several points along each hanging sleeve out of the torso and legs.
      for(let n=0;n<2;n++)for(const h of [.39,.23,.13]){
        const p=origin.clone().addScaledVector(dir.normalize(),h*scale);
        const side=lateral.clone().multiplyScalar(sign);
        outside(p,hip,head,.211*scale,side);
        for(const [a,k,f] of legs){
          outside(p,a,k,.19*scale,side);
          outside(p,k,f,.17*scale,side);
        }
        dir.copy(p).sub(origin).normalize();
      }
    }else if(name.startsWith('Seam')){
      const side=Number(name.at(-1));
      const [a,k]=legs[side];
      dir.lerp(k.clone().sub(a).normalize(),.47);
      dir.addScaledVector(lateral,side?-.26:.26);
    }else if(name.startsWith('Panel')){
      const [a,k]=legs[Number(name.at(-1))];
      dir.copy(k).sub(a).normalize().addScaledVector(lagged,.25);
    }else if(name==='TrainTip'){
      const h=clamp((origin.y-.078*scale)/(.503*scale),.08,1);
      dir.addScaledVector(ahead,-Math.sqrt(1-h*h)/h-.08);
    }else if(name==='Hair'){
      dir.addScaledVector(ahead,-.16);
      const tip=origin.clone().addScaledVector(dir,.4*scale);
      outside(tip,hip,head,.216*scale,ahead.clone().negate());
      dir.copy(tip).sub(origin);
    }else{
      // Keep the back hem clear of the floor by trailing farther during a crouch.
      const h=clamp((origin.y-.04*scale)/(.91*scale),.18,1);
      dir.addScaledVector(ahead,-(cloth.length>2 ? .54 : 1)*Math.sqrt(1-h*h)/h-.09);
    }
    const target=new Q().setFromUnitVectors(down,dir.normalize()).multiply(yaw);
    const q=state[name].q??=target.clone();
    q.slerp(target,name.startsWith('Panel') ? .92 : .55);
    setWorld(b,q);
  }
}
