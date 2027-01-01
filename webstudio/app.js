import {projection} from './projection.js';
import {dress,refine,simulate} from './drape.js';
import * as T from 'three';
import {parseModel,autoRig,addFingers} from './fit.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js';

const $=id=>document.getElementById(id), video=$('video'), view=$('view');
const V=T.Vector3,Q=T.Quaternion, scene=new T.Scene(), camera=new T.PerspectiveCamera(33,1,.01,100);
const renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(Math.min(2,devicePixelRatio));
view.append(renderer.domElement);
const controls=new OrbitControls(camera,renderer.domElement);
controls.target.set(0,.89,0);
controls.minDistance=.8; controls.maxDistance=11;
const grid=new T.GridHelper(16,64,0x508c86,0x46535e);
grid.material.transparent=true;grid.material.opacity=.42;
scene.add(grid,new T.HemisphereLight(0xfffaff,0xcbd9fa,2.1));
const sun=new T.DirectionalLight(0xfff8ed,1.65);
sun.position.set(-2,4,3);scene.add(sun);
let rig,take,mixer,clip,busy=false,sourceURL,config={},last=-1;
function status(text,error=false){
  $('status').textContent=text;$('status').classList.toggle('error',error);
}
function update(){
  $('capture').disabled=busy||!video.src||!!video.error||config.preview;
  $('convert').disabled=busy||!inputMovie||config.preview;
  $('addDigits').disabled=busy;
  $('collide').disabled=busy||!rig?.cloth.length;
  $('bvh').disabled=busy||!take;
  $('glb').disabled=busy||!clip;
  $('demo').disabled=busy||!config.demo;
  for(const id of ['fileVideo','fileRig','smooth','travel','plant','detail','flow','fingers','combat','join','align']) $(id).disabled=busy;
  $('flow').disabled=busy||!rig?.cloth.length;
  $('pickRig').hidden=!!rig;$('pickVideo').hidden=!!video.src;
}
async function task(fn){
  if(busy)return;
  busy=true;update();
  try{await fn()}catch(e){status(e.message||String(e),true);console.error(e)}
  finally{busy=false;update()}
}
async function post(url,body){
  const res=await fetch(url,{method:'POST',headers:{'X-Studio':'1'},body});
  const result=await res.json();
  if(!res.ok)throw Error(result);
  return result;
}
function angle(x,z){
  controls.target.set(0,.89,0);
  camera.position.set(x,1.03,z);controls.update();
}
$('front').onclick=()=>angle(0,3.7);
$('side').onclick=()=>angle(3.7,0);
$('home').onclick=()=>angle(.75,3.7);
$('home').click();
new ResizeObserver(()=>{
  const w=view.clientWidth,h=view.clientHeight;
  renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
  drawCurve();last=-1;
}).observe(view);

const world=b=>b.getWorldPosition(new V()), rotation=b=>b.getWorldQuaternion(new Q());
function clearMotion(){
  $('metric').textContent='等待视频与角色';$('worst').disabled=true;$('worst').textContent='查看最大偏差';
  mixer?.stopAllAction();mixer=null;clip=null;
  if(rig) for(const item of [...rig.links,...rig.cloth]){
    item.b.position.copy(item.pos);item.b.quaternion.copy(item.local);
  }
  last=-1;
}
function dispose(model){
  model.traverse(o=>{
    if(!o.isMesh)return;
    o.geometry.dispose();
    for(const m of [o.material].flat()){
      for(const v of Object.values(m))if(v?.isTexture)v.dispose();
      m.dispose();
    }
  });
}
async function matchBones(bones,hints={}){
  const {bones:names,required,body}=await post('/map?partial',JSON.stringify([...bones.keys()]));
  const allowed=new Set(body);
  for(const [key,value] of Object.entries(hints)){
    if(allowed.has(key)&&bones.has(value))names[key]=value;
  }
  if(required.every(k=>names[k])&&new Set(Object.values(names)).size===Object.keys(names).length)return names;
  if(bones.size<required.length)throw Error('骨骼不足，请导入包含脊柱、头部及四肢的人形模型');
  const modal=$('mapping'),fields=$('fields');
  fields.replaceChildren();
  const labels={Hips:'骨盆',Spine:'脊柱',Head:'头',Arm:'上臂',ForeArm:'前臂',Hand:'手腕',UpLeg:'大腿',Leg:'小腿',Foot:'脚踝'};
  const selects=[];
  for(const k of required){
    const label=document.createElement('label'),select=document.createElement('select');
    label.textContent=(k.startsWith('Left')?'左':k.startsWith('Right')?'右':'')+labels[k.replace(/^(Left|Right)/,'')];
    select.add(new Option('选择骨骼',''));
    for(const n of bones.keys())select.add(new Option(n,n));
    select.value=names[k]||'';
    select.required=true;select.name=k;
    label.append(select);fields.append(label);selects.push(select);
  }
  $('mapForm').onsubmit=e=>{
    e.preventDefault();
    if(new Set(selects.map(s=>s.value)).size!==required.length){
      $('mapMsg').textContent='每个部位必须对应不同的骨骼';return;
    }
    for(const s of selects)names[s.name]=s.value;
    for(const k of Object.keys(names)){
      if(!required.includes(k)&&required.some(r=>names[r]===names[k]))delete names[k];
    }
    modal.close('apply');
  };
  $('mapMsg').textContent='部分骨骼名称未匹配，请检查下方对应关系。';
  modal.returnValue='';
  modal.showModal();
  await new Promise(resolve=>modal.onclose=resolve);
  if(modal.returnValue!=='apply')throw Error('已取消导入，保留原角色');
  return names;
}
$('cancelMap').onclick=()=>$('mapping').close('cancel');
async function loadRig(file,name){
  status('正在检查模型与骨骼…');
  const buffer=file instanceof File?await file.arrayBuffer():await (await fetch(file)).arrayBuffer();
  const manager=new T.LoadingManager();
  manager.setURLModifier(url=>{
    if(!/^(blob:|data:)/.test(url))throw Error('请导入贴图已内嵌的 GLB');
    return url;
  });
  let model=await parseModel(buffer,name,manager);
  let skinned=false;
  model.traverse(o=>{if(o.isSkinnedMesh)skinned=true});
  if(!skinned)model=autoRig(model);
  const surfaces=[];
  const bones=new Map();
  model.traverse(o=>{
    if(o.isSkinnedMesh){
      surfaces.push(o);o.frustumCulled=false;
      for(const b of o.skeleton.bones)bones.set(b.name,b);
    }
  });
  if(!bones.size)throw Error('无法识别人物骨骼');
  const names=await matchBones(bones,model.userData.vrmBones);
  const byName=Object.fromEntries(Object.entries(names).map(([key,n])=>[key,bones.get(n)]));
  const group=new T.Group();group.add(model);group.updateMatrixWorld(true);
  // Frame only deforming geometry. Blender's custom bone display mesh can
  // arrive as a detached Icosphere enclosing the character in FBX exports.
  const box=new T.Box3();
  for(const m of surfaces)box.expandByObject(m);
  const helpers=[];
  model.traverse(o=>{
    if(!o.isMesh||o.isSkinnedMesh||o.children.length||!/^Icosphere(\d+)?$/i.test(o.name))return;
    if(o.geometry.attributes.position.count<=240&&new T.Box3().setFromObject(o).containsBox(box))
      helpers.push(o);
  });
  helpers.forEach(o=>o.removeFromParent());
  const h=box.max.y-box.min.y;
  if(!Number.isFinite(h)||h<=0)throw Error('角色尺寸无效');
  const scale=1.78/h;
  group.scale.setScalar(scale);
  group.position.copy(box.getCenter(new V())).multiplyScalar(-scale);
  group.position.y=-box.min.y*scale;
  group.updateMatrixWorld(true);
  let added=0;
  if($('addDigits').checked){
    for(const side of ['Left','Right'])added+=addFingers(surfaces,byName,side);
  }
  group.updateMatrixWorld(true);
  const axis={};
  for(const [side,s] of [['Left',1],['Right',-1]]){
    for(const [a,b,v] of [['Arm','ForeArm',[s,0,0]],['ForeArm','Hand',[s,0,0]],
        ['UpLeg','Leg',[0,-1,0]],['Leg','Foot',[0,-1,0]]]){
      const dir=world(byName[side+b]).sub(world(byName[side+a])).normalize();
      axis[side+a]=new Q().setFromUnitVectors(dir,new V(...v));
    }
  }
  const links=[];
  model.traverse(b=>{
    const key=Object.keys(byName).find(n=>byName[n]===b);
    if(!key)return;
    const src=key==='Spine'&&!byName.Chest?'Chest':key;
    const digit=key.match(/^(Left|Right)Hand(Thumb|Index|Middle|Ring|Pinky)([123])$/);
    const parentKey=digit&&(digit[3]==='1'?digit[1]+'Hand':key.slice(0,-1)+(Number(digit[3])-1));
    if(b.userData.digitAxis){
      const direction=new V().fromArray(b.userData.digitAxis).applyQuaternion(rotation(b));
      axis[key]=new Q().setFromUnitVectors(direction,new V(key.startsWith('Left')?1:-1,0,0));
    }
    links.push({key,src,b,parentKey,local:b.quaternion.clone(),pos:b.position.clone(),
      offset:(axis[key]||new Q()).multiply(rotation(b))});
  });
  const root=byName.Hips,foot=byName.LeftFoot;
  const length=world(byName.LeftUpLeg).distanceTo(world(byName.LeftLeg))+
               world(byName.LeftLeg).distanceTo(world(foot));
  const cloth=dress(model,byName);
  clearMotion();
  if(rig){scene.remove(rig.group);dispose(rig.model)}
  const types=cloth.labels?.join('、')||(cloth.length>2?'宽袖、衣摆、长发':cloth.length?'衣摆、长发':'未识别独立衣片');
  const fingerCount=links.filter(l=>l.parentKey).length;
  $('fitNote').textContent=(model.userData.autoRig?'自动绑定初稿，请检查肩膝位置':'已有骨架')+
    ' · '+types+' · 指骨 '+fingerCount+' 根（自动补 '+added+' 根）';
  rig={model,group,links,cloth,root,byName,base:world(root),scale:length/.86,
       sole:Math.min(world(foot).y,world(byName.RightFoot).y)};
  scene.add(group);
  $('bones').textContent=links.length+' 根人体骨骼 · '+cloth.length+' 根衣发骨骼';
  $('flow').disabled=!cloth.length;
  $('rname').textContent=name;
  $('home').click();bake();
  status(take?'模型已匹配 · 播放查看同步动作':'角色已加载 · 请提取视频动作');
}

function pinLeg({upper,lower,foot,a,b},goal){
  const top=world(upper),axis=goal.clone().sub(top);
  const d=Math.max(.00001,axis.length());axis.normalize();
  const pole=world(lower).sub(top).projectOnPlane(axis);
  if(pole.lengthSq()<1e-6)pole.set(0,0,1).projectOnPlane(axis);
  const along=(a*a-b*b+d*d)/(2*d);
  const knee=top.clone().addScaledVector(axis,along)
    .addScaledVector(pole.normalize(),Math.sqrt(Math.max(0,a*a-along*along)));
  for(const [joint,end,target] of [[upper,lower,knee],[lower,foot,goal]]){
    const origin=world(joint);
    const delta=new Q().setFromUnitVectors(world(end).sub(origin).normalize(),target.clone().sub(origin).normalize());
    joint.quaternion.copy(rotation(joint.parent).invert().multiply(delta).multiply(rotation(joint)));
  }
  foot.quaternion.copy(rotation(foot.parent).invert().multiply(rig.links.find(l=>l.b===foot).offset));
}
for(const id of ['detail','flow','collide','align','join'])$(id).onchange=()=>{video.pause();bake();update()};
$('plant').onchange=()=>{if($('plant').checked)$('travel').checked=false;bake();update()};
$('travel').onchange=()=>{if($('travel').checked){$('plant').checked=false;bake();update()}};
// Bake in hierarchy order. Offsets account for A-pose arms and bone roll.
function bake(){
  clearMotion();
  if(!take||!rig)return;
  const {links,root,base,scale,byName,sole}=rig;
  const detail=$('detail').checked;
  const flow=Number($('flow').value);
  const comparison=projection(take,video.videoWidth/video.videoHeight,$('align').checked,$('plant').checked,$('join').checked);
  let contacts=0;
  const state={},clothState={},all=[...links,...rig.cloth];
  const times=take.root.map((_,i)=>i/take.report.fps);
  const legs=['Left','Right'].map(side=>{
    const [upper,lower,foot]=['UpLeg','Leg','Foot'].map(k=>byName[side+k]);
    return {upper,lower,foot,a:world(upper).distanceTo(world(lower)),b:world(lower).distanceTo(world(foot))};
  });
  let anchors;
  const sleeveRoll={};
  const values=all.map(()=>[]),positions=[];
  for(let i=0;i<times.length;i++){
    for(const {b,src,offset,key,parentKey,local} of links){
      if(parentKey){
        b.quaternion.copy(local);
        if(take.turns[src]){
          const relative=new Q().fromArray(take.turns[parentKey][i]).invert()
            .multiply(new Q().fromArray(take.turns[src][i]));
          b.quaternion.multiply(offset.clone().invert().multiply(relative).multiply(offset));
        }
        continue;
      }
      const q=new Q().fromArray(take.turns[src][i]).multiply(offset);
      // Compact robe rigs bind wide sleeves to the forearms. Constrain only
      // axial twist so the measured elbow-to-wrist vector stays unchanged.
      if(key.endsWith('ForeArm')&&/^Elbow_[LR]$/.test(b.name)&&rig.model.getObjectByName('Coat')){
        const side=key.slice(0,-7),wrist=byName[side+'Hand'];
        const axis=wrist.position.clone().normalize().applyQuaternion(q);
        const down=new V(0,-1,0);
        const cloth=down.clone().applyQuaternion(q).projectOnPlane(axis).normalize();
        const goal=down.projectOnPlane(axis);
        const weight=Math.min(1,goal.lengthSq()*2);
        const a=Math.atan2(axis.dot(cloth.clone().cross(goal)),cloth.dot(goal));
        const prior=sleeveRoll[key]||0;
        const delta=Math.atan2(Math.sin(a-prior),Math.cos(a-prior));
        sleeveRoll[key]=prior+delta*weight*.38;
        q.premultiply(new Q().setFromAxisAngle(axis,sleeveRoll[key]));
      }
      b.quaternion.copy(rotation(b.parent).invert().multiply(q));

    }
    const p=new V().fromArray(take.root[i]).multiplyScalar(scale);
    p.x+=base.x;p.z+=base.z;
    root.position.copy(root.parent.worldToLocal(p));
    // Transfer the support height to the target's actual ankle-to-sole distance.
    const floor=Math.min(world(byName.LeftFoot).y,world(byName.RightFoot).y);
    const toeY=take.floor?.[i]??0;
    const lift=sole+Math.max(0,toeY)*scale-floor;
    const goal=world(root);goal.y+=lift;
    root.position.copy(root.parent.worldToLocal(goal));
    if($('plant').checked){
      const ankles=legs.map(l=>world(l.foot));
      anchors??=ankles.map(a=>a.clone().setY(sole));
      // Follow the observed squat backward while keeping the first stance fixed.
      const center=world(root);
      ankles.forEach((a,j)=>center.addScaledVector(anchors[j].clone().sub(a),.5));
      root.position.copy(root.parent.worldToLocal(center));
      let drop=0;
      for(const [j,l] of legs.entries()){
        const u=world(l.upper).sub(anchors[j]);
        const maxY=Math.sqrt(Math.max(0,(l.a+l.b-.0001)**2-u.x*u.x-u.z*u.z));
        drop=Math.max(drop,u.y-maxY);
      }
      root.position.copy(root.parent.worldToLocal(world(root).add(new V(0,-drop,0))));
      legs.forEach((l,j)=>pinLeg(l,anchors[j]));
    }
    if(detail){
      for(const side of ['Left','Right']){
        refine(byName,side,state);
        const hand=byName[side+'Hand'];
        const rest=links.find(l=>l.b===hand).local;
        const delta=rest.angleTo(hand.quaternion);
        if(delta>1.12)hand.quaternion.slerp(rest,1-1.12/delta);
      }
    }
    comparison.solve(byName,i);
    if(flow&&rig.cloth.length)contacts+=simulate(byName,rig.cloth,clothState,flow,$('collide').checked);
    all.forEach(({b},j)=>values[j].push(...b.quaternion.toArray()));
    positions.push(...root.position.toArray());
  }
  const result=comparison.report();
  $('metric').textContent=result?'画面方向误差 · 中位数 '+result.median.toFixed(1)+'°　P90 '+result.p90.toFixed(1)+'°　共 '+result.count+' 次对照'+(result.joined?' · 靠拢修正 '+result.joined+' 帧':''):'无可用对照';
  $('worst').disabled=!result;
  $('worst').textContent=result?'定位偏差 · '+result.worst.joint+' '+result.worst.error.toFixed(1)+'°':'无对照';
  $('worst').onclick=()=>{video.pause();video.currentTime=result.worst.time};
  $('collisions').textContent=flow&&rig.cloth.length&&$('collide').checked?'衣片约束修正 '+contacts+' 次':'';
  const tracks=all.map(({b},i)=>new T.QuaternionKeyframeTrack(b.uuid+'.quaternion',times,values[i]));
  tracks.push(new T.VectorKeyframeTrack(root.uuid+'.position',times,positions));
  clip=new T.AnimationClip('Captured',times.length/30,tracks);
  mixer=new T.AnimationMixer(rig.model);
  const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play();
  mixer.setTime(0);
}

function drawCurve(){
  const c=$('wave'),ctx=c.getContext('2d');
  c.width=c.clientWidth*2;c.height=70;
  ctx.fillStyle='#242d35';ctx.fillRect(0,0,c.width,70);
  ctx.fillStyle='#40505a';
  for(let x=0;x<c.width;x+=32)ctx.fillRect(x,0,2,x%160?8:16);
  if(!take)return;
  const ys=take.root.map(p=>p[1]),min=Math.min(...ys),span=Math.max(.02,Math.max(...ys)-min);
  ctx.beginPath();
  ys.forEach((y,i)=>ctx.lineTo(i*c.width/(ys.length-1),60-44*(y-min)/span));
  ctx.strokeStyle='#6bd9c1';ctx.lineWidth=3;ctx.stroke();
}
function dots(t){
  const c=$('marks'),ctx=c.getContext('2d');
  c.width=video.videoWidth||720;c.height=video.videoHeight||1280;
  if(!take||!$('overlay').checked)return;
  const ts=take.times;
  let i=ts.findIndex(s=>s>t);i=i<0?ts.length-1:Math.max(0,i-1);
  const p=take.points[i].map(([x,y])=>[x*c.width,y*c.height]);
  ctx.lineWidth=c.width/220;ctx.lineCap='round';ctx.strokeStyle='#52ffda';ctx.fillStyle='white';
  for(const chain of [[11,12,24,23,11],[11,13,15],[12,14,16],[23,25,27,31],[24,26,28,32]]){
    for(let j=0;j<chain.length;j++){
      const a=p[chain[j]],b=p[chain[j+1]];
      if(a[0]<0)continue;
      if(b&&b[0]>=0){ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke()}
      ctx.beginPath();ctx.arc(...a,c.width/135,0,7);ctx.fill();
    }
  }
}
const fmt=t=>new Date(t*1000).toISOString().slice(14,22);
function sync(){
  const t=video.currentTime;
  if(t!==last){
    last=t;$('seek').value=t;
    $('clock').value=fmt(t)+' / '+fmt(video.duration||0);
    if(take){
      const f=Math.min(take.root.length-1,Math.round(t*30));
      $('frame').textContent='髋部高度 · '+(f+1)+' / '+take.root.length+' 帧';
      mixer?.setTime(Math.min(t,(take.root.length-1)/30));
    }
    dots(t);
  }
  renderer.render(scene,camera);
}
renderer.setAnimationLoop(sync);
$('overlay').onchange=()=>last=-1;
function toggle(){
  if(!video.src)return;
  if(video.paused)video.play().catch(e=>status(e.message,true));else video.pause();
}
video.onplay=()=>$('play').textContent='Ⅱ';
video.onpause=()=>$('play').textContent='▶';
$('play').onclick=toggle;
$('seek').oninput=e=>{video.pause();if(video.src)video.currentTime=Number(e.target.value)};
$('rate').onchange=e=>video.playbackRate=Number(e.target.value);
for(const [id,d] of [['prev',-1],['next',1]])$(id).onclick=()=>{
  if(!video.src)return;
  video.pause();video.currentTime=Math.max(0,Math.min(video.duration,(Math.round(video.currentTime*30)+d)/30));
};
onkeydown=e=>{
  if(e.code==='Space'&&!['INPUT','BUTTON','SELECT'].includes(e.target.tagName)){e.preventDefault();toggle()}
};
let inputMovie=null;
async function prepareMovie(file){
  const start=$('start').valueAsNumber,seconds=$('seconds').valueAsNumber;
  if(!(start>=0&&seconds>=.1&&seconds<=60))throw Error('起点不能为负，时长需在 0.1–60 秒内');
  status('本地转换视频，请稍候…');
  const res=await fetch('/prepare?start='+start+'&seconds='+seconds,{
    method:'POST',headers:{'X-Studio':'1'},body:file});
  if(!res.ok)throw Error(await res.json());
  return res.blob();
}
$('convert').onclick=()=>task(()=>loadVideo(inputMovie,true));
async function loadVideo(file,force=false){
  if(file?.size>512*1024**2)throw Error('单个视频请控制在 512 MB 以内');
  inputMovie=file;
  let data=file;
  const convert=!!file&&!config.preview&&(force||!/[.](mp4|webm)$/i.test(file.name)||
    file.size>128*1024**2||$('start').valueAsNumber>0||$('seconds').valueAsNumber<60);
  if(convert)data=await prepareMovie(file);
  video.pause();clearMotion();take=null;drawCurve();$('collisions').textContent='';$('plant').checked=!file;
  $('frame').textContent='待提取';$('info').textContent='单人全身 · 自动骨骼匹配';
  if(sourceURL)URL.revokeObjectURL(sourceURL);
  sourceURL=URL.createObjectURL(data||await (await fetch('/assets/sample.mp4')).blob());
  $('vname').textContent=file?.name||'深蹲示例 · TensorFlow.js';
  try{await new Promise((ok,fail)=>{
    video.onloadeddata=ok;video.onerror=()=>fail(Error('无法解码，请使用 H.264 MP4 或 WebM'));
    video.src=sourceURL;video.load();
  })}catch(err){
    if(file&&!convert&&!config.preview)return loadVideo(file,true);
    throw err;
  }
  if(file&&!convert&&!config.preview&&!(video.duration<=60))return loadVideo(file,true);
  if(convert)$('vname').textContent=file.name+' · 从 '+$('start').value+' 秒开始';
  $('seek').max=video.duration;video.playbackRate=Number($('rate').value);
  if(!(video.duration<=60.05))throw Error('请将视频裁剪至 60 秒以内');
  status('视频已就绪 · 点击提取动作');
}
function apply(data){
  take=data;bake();drawCurve();last=-1;
  const hand=data.report.hand_frames;
  $('info').textContent=data.report.input_frames+' 帧输入 · '+data.report.lost_frames.length+' 帧躯干缺失 · 30 fps 输出';
  if(data.report.combat)$('info').textContent+=' · 快动作精捕';
  if(hand)$('info').textContent+=' · 手部有效帧 左 '+hand.Left+' / 右 '+hand.Right;
  status(rig?'动作已同步 · 拖动时间轴对照姿势':'动作已提取 · 导入 GLB 驱动角色');
}
async function demo(){
  await loadVideo(null);
  if(!rig&&config.hero)await loadRig('/assets/hero.glb','云清霜 · 战斗绑定.glb');
  $('smooth').value='1';$('travel').checked=false;
  const demoData=await (await fetch('/assets/sample.json')).json();
  $('fingers').checked=!!demoData.report.hand_frames;
  apply(demoData);
  video.currentTime=1.6;
}
$('demo').onclick=()=>task(demo);
$('capture').onclick=()=>task(async()=>{
  video.pause();
  if(!(video.duration<=60.05))throw Error('视频不可用或超过 60 秒');
  const blob=await (await fetch(video.src)).blob();
  if(blob.size>128*1024**2)throw Error('文件超过 128 MB');
  status('正在提取姿态…');
  let active=true;
  const timer=setInterval(async()=>{
    const msg=await (await fetch('/progress')).json();
    if(active&&msg)status(msg);
  },600);
  try{
    const result=await post('/capture?smooth='+$('smooth').value+'&travel='+Number($('travel').checked)+'&fingers='+Number($('fingers').checked)+'&combat='+Number($('combat').checked),blob);
    apply(result);video.currentTime=0;
  }finally{active=false;clearInterval(timer)}
});
for(const [id,panel] of [['Video','src'],['Rig','dst']]){
  const input=$('file'+id);
  const accept=file=>{if(file)task(()=>id==='Video'?loadVideo(file):loadRig(file,file.name))};
  $('pick'+id).onclick=()=>input.click();
  input.onchange=()=>{accept(input.files[0]);input.value=''};
  $(panel).ondragover=e=>e.preventDefault();
  $(panel).ondrop=e=>{e.preventDefault();accept(e.dataTransfer.files[0])};
}
function save(data,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data]));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
$('bvh').onclick=()=>save(take.bvh,'Capture.bvh');
$('glb').onclick=()=>task(async()=>{
  video.pause();status('正在写入动画…');
  const data=await new GLTFExporter().parseAsync(rig.model,{binary:true,animations:[clip]});
  save(data,'Capture.glb');status('角色与动作已经导出');
});
task(async()=>{
  config=await (await fetch('/config')).json();
  if(config.preview)$('capture').textContent='仅预览 · 请用 WebStudio.cmd 提取';
  if(config.demo)await demo();else status('导入单人全身视频和已绑定的角色模型');
});
