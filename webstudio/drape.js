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

export function refine(near,side,state,target=null){
  const upper=near[side+'Arm'],lower=near[side+'ForeArm'],hand=near[side+'Hand'];
  const origin=pos(upper),joint=pos(lower),wrist=pos(hand);
  const a=origin.distanceTo(joint),b=joint.distanceTo(wrist);
  if(Math.min(a,b)<.001)return;
  const sideAxis=origin.clone().sub(pos(near[(side==='Left'?'Right':'Left')+'Arm'])).normalize();
  const head=pos(near.Head),hip=pos(near.Hips),neck=head.clone().lerp(hip,.22);
  const width=origin.distanceTo(pos(near[(side==='Left'?'Right':'Left')+'Arm']));
  const goal=target?.clone()||wrist.clone();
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
  if(geo.attributes.skinIndex.array instanceof Uint8Array&&bones.length>255)
    geo.setAttribute('skinIndex',new T.BufferAttribute(new Uint16Array(geo.attributes.skinIndex.array),4));
  const {position:p,skinWeight:w,skinIndex:j}=geo.attributes;
  for(let i=0;i<p.count;i++){
    const entries=selector(p.getX(i),p.getY(i),p.getZ(i),i);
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
  if(!compact)return discover(meshes,byName);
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

export function simulate(near,cloth,state,strength,self=true){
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
    setWorld(b,b.userData.rest?q.clone().multiply(new Q().fromArray(b.userData.rest)):q);
  }
  return self?collide(cloth,state,scale,legs):0;
}

// Recognize separate garment meshes. Avoid treating a whole body or a rigid accessory
// as simulated cloth. Coordinates are measured after normalizing the avatar height.
function discover(meshes,map){
  const links=[],labels=new Set(),hip=pos(map.Hips);
  const width=pos(map.LeftArm).distanceTo(pos(map.RightArm));
  const span=Math.max(.1,pos(map.LeftUpLeg).distanceTo(pos(map.LeftLeg)));
  const get=(key,parent,anchor)=>{
    let b=links.find(o=>o.name===key);
    if(!b){
      b=attach(parent,key,parent.worldToLocal(anchor.clone()));
      b.userData.rest=rot(parent).toArray();
      links.push(b);
    }
    return b;
  };
  for(const m of meshes){
    const p=m.geometry.attributes.position;
    if(p.count<30)continue;
    const names=[m.name,...[m.material].flat().map(v=>v?.name)].join(' ').toLowerCase();
    if(/body|skin|armor|armour|shoe|weapon|身体|皮肤|盔甲|鞋/.test(names))continue;
    const box=new T.Box3();
    const w=m.geometry.attributes.skinWeight,j=m.geometry.attributes.skinIndex;
    const point=new V(),step=Math.max(1,Math.floor(p.count/650));
    let count=0,waist=0,head=0,arm=0;
    for(let i=0;i<p.count;i+=step){
      box.expandByPoint(point.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld));count++;
      for(let k=0;k<4;k++){
        const b=m.skeleton.bones[j.getComponent(i,k)],v=w.getComponent(i,k);
        if(b===map.Hips||b===map.Spine)waist+=v;
        if(b===map.Head)head+=v;
        if(b===map.LeftForeArm||b===map.RightForeArm)arm+=v;
      }
    }
    const size=box.getSize(new V()),center=box.getCenter(new V());
    if(size.y>1.46||size.y<.09)continue;
    const side=center.x>hip.x?'Left':'Right';
    const parent=map[side+'ForeArm'];
    const elbow=pos(parent);
    const sleeve=/sleeve|袖/.test(names)||(arm/count>.55&&box.min.y<elbow.y-.55*span);
    const skirt=/dress|gown|skirt|robe|coat|cape|cloak|裙|衣摆|披风|外套/.test(names)||
      (waist/count>.52&&size.x>width*.72&&box.min.y<hip.y-.65*span&&box.max.y<hip.y+.72*span);
    const hair=/hair|ponytail|髪|头发|髮/.test(names)||head/count>.8;
    const worldPoint=i=>point.fromBufferAttribute(p,i).applyMatrix4(m.matrixWorld);
    if(sleeve&&m.skeleton.bones.includes(parent)&&size.x<width&&box.min.y<elbow.y-.15*span){
      const anchor=elbow.lerp(pos(map[side+'Hand']),.37);
      const b=get('Drape'+side,parent,anchor);
      weight(m,[b],(x,y,z,i)=>[[0,.88*smooth(anchor.y-worldPoint(i).y,.04*span,.46*span)]]);
      labels.add('宽袖');
    }else if(skirt&&m.skeleton.bones.includes(map.Hips)&&box.min.y<hip.y-.25*span){
      const parts=[1,-1].map((sign,k)=>get('Panel'+k,map.Hips,hip.clone().add(new V(sign*.22*span,0,0))));
      parts.push(get('Coat',map.Hips,hip));
      weight(m,parts,(x,y,z,i)=>{
        const local=worldPoint(i).sub(hip).divideScalar(span);
        const v=smooth(-local.y,.01,.39)*.86;
        const front=smooth(local.z,-.105,.15),left=smooth(local.x,-.16,.16);
        return [[0,v*front*left],[1,v*front*(1-left)],[2,v*(1-front)]];
      });
      labels.add('裙摆 / 外衣');
    }else if(hair&&m.skeleton.bones.includes(map.Head)&&box.min.y<pos(map.Head).y-.46*span){
      const pivot=pos(map.Head);
      const b=get('Hair',map.Head,pivot);
      weight(m,[b],(x,y,z,i)=>{
        const rel=worldPoint(i).sub(pivot).divideScalar(span);
        return [[0,.8*smooth(-rel.y,.2,.75)*smooth(-rel.z,0,.16)]];
      });
      labels.add('长发');
    }
  }
  const result=links.map(b=>({b,pos:b.position.clone(),local:b.quaternion.clone()}));
  result.labels=[...labels];
  return result;
}

// Resolve intersections between non-adjacent strips using sphere samples
// along their centerlines. Pivot rotations preserve segment lengths.
export function separate(strips,scale){
  let hits=0;
  for(let pass=0;pass<3;pass++){
    for(let i=0;i<strips.length;i++)for(let j=i+1;j<strips.length;j++){
      const a=strips[i],b=strips[j];
      if(a.family===b.family&&a.family!=='sleeve')continue;
      const limit=(a.radius+b.radius)*scale;
      for(const u of [.4,.7,1])for(const v of [.4,.7,1]){
        const arm=a.dir.clone().multiplyScalar(a.length*u*scale);
        const other=b.dir.clone().multiplyScalar(b.length*v*scale);
        const delta=a.start.clone().add(arm).sub(b.start).sub(other);
        const distance=delta.length();
        if(distance>=limit)continue;
        if(distance<1e-6)delta.set(1,0,0);
        const correction=delta.normalize().multiplyScalar((limit-distance)*.48);
        a.dir.copy(arm.add(correction)).normalize();
        b.dir.copy(other.sub(correction)).normalize();
        hits++;
      }
    }
  }
  return hits;
}

function collide(links,state,scale,legs){
  const strips=[];
  for(const {b} of links){
    const name=b.name;
    if(name.startsWith('Seam'))continue;
    const [family,length,radius]=name.startsWith('Drape')?['sleeve',.47,.072]:
      name.startsWith('Panel')?['front',.36,.062]:
      name==='Hair'?['hair',.48,.073]:['back',name==='TrainTip' ? .38 : .41,.06];
    const q=state[name].q,dir=down.clone().applyQuaternion(q);
    strips.push({b,family,length,radius,start:pos(b),dir,original:dir.clone(),q});
  }
  const count=separate(strips,scale);
  for(const {b,dir,original,q,start,family} of strips){
    // Separating sleeves can move them into bent knees. Constrain the
    // final direction again before baking it into the skeleton.
    if(family==='sleeve'){
      const side=legs[0][0].clone().sub(legs[1][0]).normalize().multiplyScalar(b.name==='DrapeLeft'?1:-1);
      for(const h of [.43,.31,.2,.12]){
        const point=start.clone().addScaledVector(dir,h*scale);
        for(const [a,k,f] of legs){
          outside(point,a,k,.195*scale,side);
          outside(point,k,f,.176*scale,side);
        }
        const projected=point.sub(start).normalize();
        dir.lerp(projected,.76).normalize();
      }
    }
    const delta=new Q().setFromUnitVectors(original,dir);
    const target=delta.multiply(q);
    if(b.userData.rest)target.multiply(new Q().fromArray(b.userData.rest));
    setWorld(b,target);
  }
  return count;
}
