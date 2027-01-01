import * as T from 'three';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {FBXLoader} from 'three/addons/loaders/FBXLoader.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const V=T.Vector3,Q=T.Quaternion;
const clamp=x=>Math.min(1,Math.max(0,x));
const position=o=>o.getWorldPosition(new V());
const normal=(x,y,z)=>new V(x,y,z).normalize();
export async function parseModel(buffer,name,manager){
  if(/\.obj$/i.test(name))return new OBJLoader(manager).parse(new TextDecoder().decode(buffer));
  if(/\.fbx$/i.test(name))return new FBXLoader(manager).parse(buffer,'');
  const gltf=await new GLTFLoader(manager).parseAsync(buffer,'');
  const extensions=gltf.parser.json.extensions||{};
  const list=extensions.VRM?.humanoid?.humanBones||
    Object.entries(extensions.VRMC_vrm?.humanoid?.humanBones||{}).map(([bone,data])=>({bone,...data}));
  const tags={};
  for(const {bone,node} of list){
    if(!Number.isInteger(node))continue;
    const obj=await gltf.parser.getDependency('node',node);
    const key=(bone.charAt(0).toUpperCase()+bone.slice(1))
      .replace('UpperArm','Arm').replace('LowerArm','ForeArm').replace('UpperLeg','UpLeg').replace('LowerLeg','Leg')
      .replace('Toes','ToeBase');
    tags[key]=obj.name;
  }
  gltf.scene.userData.vrmBones=tags;
  return gltf.scene;
}

function child(parent,name,offset){
  const bone=new T.Bone();
  bone.name=name;bone.position.copy(offset);parent.add(bone);
  return bone;
}

// Initial fit for static, symmetric Y-up humanoids in a relaxed A or T pose.
export function autoRig(source){
  source.updateMatrixWorld(true);
  const box=new T.Box3().setFromObject(source),size=box.getSize(new V()),mid=box.getCenter(new V());
  const h=size.y,span=size.x/h;
  if(!Number.isFinite(span)||span<.42||span>1.4||size.z>h*.58||h<1e-6)
    throw Error('自动绑定需要正面朝 +Z、Y 轴向上、双臂展开的 A 或 T 姿人形模型');
  const root=new T.Group(),bones=[],lines=[],surfaces=[];
  function add(name,parent,x,y,z){
    const pt=new V(x,y,z);
    const b=child(parent?.b||root,name,parent?pt.clone().sub(parent.pt):pt);
    const result={b,pt,id:bones.length};bones.push(b);return result;
  }
  const pelvis=add('Hips',null,0,.52,0);
  const spine=add('Spine',pelvis,0,.61,0),chest=add('Chest',spine,0,.72,0);
  const neck=add('Neck',chest,0,.815,0),head=add('Head',neck,0,.865,0);
  const line=(base,end)=>lines.push([base.id,base.pt,end.pt||end]);
  line(pelvis,spine);line(spine,chest);line(chest,neck);line(neck,head);line(head,new V(0,1,0));
  const drop=Math.sqrt(Math.max(0,.395**2-(span/2-.103)**2));
  for(const [side,s] of [['Left',1],['Right',-1]]){
    const shoulder=add(side+'Shoulder',chest,.047*s,.78,0);
    const arm=add(side+'Arm',shoulder,.103*s,.78,0);
    const elbow=add(side+'ForeArm',arm,s*(.103+.42*(span/2-.103)),.78-.42*drop,0);
    const hand=add(side+'Hand',elbow,s*(.103+.806*(span/2-.103)),.78-.806*drop,0);
    line(shoulder,arm);line(arm,elbow);line(elbow,hand);line(hand,new V(s*span/2,.78-drop,0));
    const thigh=add(side+'UpLeg',pelvis,s*.052,.51,0);
    const knee=add(side+'Leg',thigh,s*.054,.282,.007);
    const foot=add(side+'Foot',knee,s*.054,.046,0);
    const toe=add(side+'ToeBase',foot,s*.054,.021,.077);
    line(thigh,knee);line(knee,foot);line(foot,toe);line(toe,new V(s*.054,.02,.117));
  }
  source.traverse(m=>{
    if(!m.isMesh)return;
    const geo=m.geometry.clone().applyMatrix4(m.matrixWorld);
    geo.translate(-mid.x,-box.min.y,-mid.z);geo.scale(1/h,1/h,1/h);
    const p=geo.attributes.position,n=p.count;
    const j=new Uint16Array(n*4),w=new Float32Array(n*4);
    const point=new V(),temp=new V();
    const segments=lines.map(([id,a,b])=>[id,new T.Line3(a,b)]);
    for(let i=0;i<n;i++){
      point.fromBufferAttribute(p,i);
      let best=Infinity,next=Infinity,one=0,two=0;
      for(const [id,segment] of segments){
        segment.closestPointToPoint(point,true,temp);
        const d=temp.distanceToSquared(point);
        if(d<best){next=best;two=one;best=d;one=id}
        else if(d<next){next=d;two=id}
      }
      const blend=1/(1+Math.exp(Math.min(50,(best-next)/.00058)));
      j[4*i]=one;j[4*i+1]=two;w[4*i]=blend;w[4*i+1]=1-blend;
    }
    geo.setAttribute('skinIndex',new T.BufferAttribute(j,4));geo.setAttribute('skinWeight',new T.BufferAttribute(w,4));
    const skinned=new T.SkinnedMesh(geo,m.material);skinned.name=m.name;
    surfaces.push(skinned);root.add(skinned);
  });
  if(!surfaces.length)throw Error('没有可绑定的三角网格');
  root.updateMatrixWorld(true);
  const skeleton=new T.Skeleton(bones);
  for(const mesh of surfaces)mesh.bind(skeleton);
  root.userData.autoRig=true;
  return root;
}

const fingers=['Thumb','Index','Middle','Ring','Pinky'];
const percentile=(a,f)=>a.slice().sort((x,y)=>x-y)[Math.floor((a.length-1)*f)];
// Infer digit rays from the wrist-weighted point cloud, in wrist bind space.
export function addFingers(meshes,map,side){
  const key=side+'Hand',hand=map[key],fore=map[side+'ForeArm'];
  if(Object.keys(map).some(k=>k.startsWith(key)&&k!==key)||
     hand.children.some(n=>n.isBone))return 0;
  const local=hand.worldToLocal(position(fore)).negate(),len=local.length();
  if(len<1e-6)return 0;
  const axis=local.normalize(),cloud=[],groups=new Map();
  for(const m of meshes){
    const index=m.skeleton.bones.indexOf(hand);
    if(index<0)continue;
    const {position:p,skinIndex:j,skinWeight:w}=m.geometry.attributes;
    const frame=m.skeleton.boneInverses[index].clone().multiply(m.bindMatrix);
    for(let i=0;i<p.count;i++){
      let k=0;
      while(k<4&&j.getComponent(i,k)!==index)k++;
      if(k===4||w.getComponent(i,k)<.45)continue;
      const v=new V().fromBufferAttribute(p,i).applyMatrix4(frame),along=v.dot(axis);
      if(along<-.08*len||v.length()>.85*len)continue;
      const entry={i,k,v,along};cloud.push(entry);
      if(!groups.has(m))groups.set(m,[]);
      groups.get(m).push(entry);
    }
  }
  if(cloud.length<60)return 0;
  const length=percentile(cloud.map(e=>e.along),.99);
  if(length<.13*len||length>.84*len)return 0;
  const center=cloud.reduce((v,e)=>v.add(e.v),new V()).divideScalar(cloud.length);
  const plane=cloud.map(e=>e.v.clone().sub(center).projectOnPlane(axis));
  let spread=new V(0,0,1).projectOnPlane(axis).normalize();
  if(spread.lengthSq()<.1)spread.set(1,0,0);
  for(let iter=0;iter<10;iter++)spread=plane.reduce((v,p)=>v.addScaledVector(p,p.dot(spread)),new V()).normalize();
  const across=cloud.map(e=>e.v.dot(spread)),lo=percentile(across,.025),hi=percentile(across,.975);
  if(hi-lo<.08*len||hi-lo>.8*len)return 0;
  const bins=fingers.map(()=>[]);
  cloud.forEach((e,i)=>{
    e.f=Math.round(clamp((hi-across[i])/(hi-lo))*4);
    bins[e.f].push(e);
  });
  if(bins.some(b=>b.filter(e=>e.along>.32*length).length<4))return 0;
  const joints=[],ranges=[];
  for(const [digit,bin] of bins.entries()){
    const reach=percentile(bin.map(e=>e.along),.98),base=reach*(digit===0?.1:.28);
    const off=bin.reduce((v,e)=>v.add(e.v),new V()).divideScalar(bin.length).projectOnPlane(axis);
    let parent=hand,prior=new V();
    for(const [i,t] of [0,.43,.76].entries()){
      const at=off.clone().addScaledVector(axis,base+t*(reach-base));
      const name=key+fingers[digit]+(i+1);
      parent=map[name]=child(parent,name,at.clone().sub(prior));
      parent.userData.digitAxis=axis.toArray();
      joints.push(parent);prior=at;
    }
    ranges.push([base,reach]);
  }
  for(const [mesh,entries] of groups){
    const old=mesh.skeleton,bones=old.bones.slice(),inv=old.boneInverses.map(m=>m.clone());
    for(const bone of joints){
      bone.updateMatrix();
      inv.push(bone.matrix.clone().invert().multiply(inv[bones.indexOf(bone.parent)]));
      bones.push(bone);
    }
    const g=mesh.geometry=mesh.geometry.clone();
    const j=g.attributes.skinIndex,w=g.attributes.skinWeight;
    const indices=new Uint16Array(j.count*4),weights=new Float32Array(j.count*4);
    for(let i=0;i<j.count;i++)for(let k=0;k<4;k++){
      indices[4*i+k]=j.getComponent(i,k);weights[4*i+k]=w.getComponent(i,k);
    }
    for(const {i,k,along,f} of entries){
      const [base,reach]=ranges[f];
      const u=clamp((along-base)/(reach-base)),share=T.MathUtils.smoothstep(u,0,.24);
      if(!share)continue;
      const index=old.bones.length+3*f,portion=weights[4*i+k]*share;
      const x=2*clamp((u-.18)/.69),a=Math.min(1,Math.floor(x));
      const list=[[index+a,portion*(1-x+a)],[index+a+1,portion*(x-a)]];
      for(let l=0;l<4;l++)list.push([indices[4*i+l],weights[4*i+l]-(l===k?portion:0)]);
      list.sort((a,b)=>b[1]-a[1]);list.length=4;
      const sum=list.reduce((n,v)=>n+v[1],0);
      list.forEach(([id,weight],l)=>{indices[4*i+l]=id;weights[4*i+l]=weight/sum});
    }
    g.setAttribute('skinIndex',new T.BufferAttribute(indices,4));
    g.setAttribute('skinWeight',new T.BufferAttribute(weights,4));
    mesh.skeleton=new T.Skeleton(bones,inv);
  }
  return joints.length;
}
