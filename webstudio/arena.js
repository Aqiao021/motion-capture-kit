import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {Duel,opponent,phase,drills,drillInput} from './combat.mjs';
import {arts,volley,shield,altitude,cutting,cinema,ramp} from './techniques.mjs';
import {fighter} from './fighter.js';
const $=id=>document.getElementById(id),container=$('stage'),V=T.Vector3;
const world=new T.Scene(),camera=new T.PerspectiveCamera(29,1,.1,85);
const renderer=new T.WebGLRenderer({alpha:true,antialias:true});
renderer.setPixelRatio(Math.min(1.65,devicePixelRatio));
container.prepend(renderer.domElement);
new ResizeObserver(()=>{
 camera.aspect=container.clientWidth/container.clientHeight;camera.updateProjectionMatrix();
 renderer.setSize(container.clientWidth,container.clientHeight,false);
}).observe(container);
world.add(new T.HemisphereLight(0xfff8ee,0xc6dcfa,2.1));
const key=new T.DirectionalLight(0xffeed0,2.05);
key.position.set(-2,5,4);world.add(key);
world.fog=new T.FogExp2(0xf1e3cf,.032);
function shape(geo,color,x,y,z,parent=world){
 const o=new T.Mesh(geo,new T.MeshBasicMaterial({color,side:T.DoubleSide}));
 parent.add(o);o.position.set(x,y,z);return o;
}
const box=(x,y,z,w,h,d,c)=>shape(new T.BoxGeometry(w,h,d),c,x,y,z);
shape(new T.CircleGeometry(1.38,64),0xffe3ae,-4.2,3.45,-11);
for(let i=0;i<3;i++){
 const path=new T.Shape();path.moveTo(-43,-4);
 for(let j=-210;j<=210;j++){
  const x=j/5;
  path.lineTo(x,1.16-i*.54+.54*Math.sin(x*.57+i*3)+.28*Math.sin(x*1.7)+.09*Math.sin(x*8.41));
 }
 path.lineTo(43,-4);
 shape(new T.ShapeGeometry(path),[0xb5c6c4,0x7c9aa3,0x4d707c][i],0,0,-10+i*2);
}
for(let n=-7;n<=10;n++)box(0,-.042,n*.32,28,.08,.317,n%2?0x495b66:0x50626d);
for(let n=-28;n<=28;n++)box(n*.5,.23,-2,.047,.46,.055,0x343841);
box(0,.46,-2,28,.065,.086,0x402e31);box(0,.5,-2,28,.018,.075,0xd2ac6e);
for(const x of [-6,-3,3,6]){
 box(x,.74,-2,.053,1.48,.065,0x392e34);
 box(x,1.44,-2,.19,.34,.19,0xffcc83);
 for(const y of [1.25,1.63])box(x,y,-2,.26,.05,.26,0x392d31);
}
shape(new T.RingGeometry(1.72,1.733,96),0xd7b573,0,.002,0).rotation.x=-Math.PI/2;
const shadows=[0,1].map(()=>{
 const o=shape(new T.CircleGeometry(.39,36),0x17212b,0,.008,0);
 o.rotation.x=-Math.PI/2;o.scale.y=.48;o.material.transparent=true;o.material.opacity=.5;return o;
});
const rigs=[],trails=[],sparks=[];
let exercise=-1,game,running=false,demo=false,timer=0,shake=0,msg=0,step=0,ready=false;
const held=new Set(),buttons=new Map();
const pad=[['a','A','后退'],['d','D','前进'],['j','J','轻击','light'],['k','K','重击','heavy'],
 ['q','Q','瞬斩','draw'],['i','I','格挡'],[' ','空格','侧闪','evade'],['p','P','暂停']];
const skillKeys=['myriad','ride','echo','catch','draw','ward'];
skillKeys.forEach((id,i)=>pad.push([String(i+1),String(i+1),arts[id].name,id]));
const echoes=[];
// A forged sword silhouette, with a diamond ridge, sharpened point and hilt.
function flyingSword(color){
 const root=new T.Group();world.add(root);
 const g=new T.BufferGeometry(),points=[],colors=[],indices=[];
 const rings=[[-.5,.065,.023],[.30,.053,.018],[.5,0,0]];
 const tint=new T.Color(color);
 rings.forEach(([y,w,d])=>[[w,0],[0,d],[-w,0],[0,-d]].forEach(([x,z],j)=>{
  points.push(x,y,z); const c=tint.clone().lerp(new T.Color(j%2?0xffffff:0x5e9ba5),j%2?.65:.28);
  colors.push(c.r,c.g,c.b);
 }));
 for(let r=0;r<2;r++)for(let j=0;j<4;j++){const a=r*4+j,b=r*4+(j+1)%4;indices.push(a,b,b+4,a,b+4,a+4)}
 g.setAttribute('position',new T.Float32BufferAttribute(points,3));
 g.setAttribute('color',new T.Float32BufferAttribute(colors,3));g.setIndex(indices);
 root.add(new T.Mesh(g,new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide})));
 shape(new T.BoxGeometry(.24,.038,.055),0xc9a66a,0,-.51,0,root);
 shape(new T.CylinderGeometry(.028,.028,.22,8),0x203647,0,-.64,0,root);
 shape(new T.SphereGeometry(.041,8,6),0xc9a66a,0,-.76,0,root);
 const geometry=new T.BufferGeometry(),verts=new Float32Array(12*2*3),ix=[];
 for(let i=0;i<11;i++){const j=i*2;ix.push(j,j+1,j+2,j+1,j+3,j+2)}
 geometry.setAttribute('position',new T.BufferAttribute(verts,3).setUsage(T.DynamicDrawUsage));geometry.setIndex(ix);
 const trail=new T.Mesh(geometry,new T.MeshBasicMaterial({color,transparent:true,opacity:.45,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending}));
 trail.frustumCulled=false;world.add(trail);root.visible=trail.visible=false;
 return {root,trail};
}
const aura=[0,1].map((_,n)=>{
 const rings=Array.from({length:4},(_,i)=>shape(new T.TorusGeometry(1,.012,6,72),i%2?0x70e6f7:0xffdf91,0,0,0));
 const bolts=Array.from({length:24},()=>flyingSword(n?0xffd29a:0x9ff8ff));
 for(const o of rings)o.visible=false;
 return {rings,bolts,landTimes:new Map(),last:null};
});
function snapshot(rig){
 const ghost=new T.Group(),mat=new T.MeshBasicMaterial({color:0x8ef4ff,transparent:true,depthWrite:false,opacity:.35});
 rig.group.updateMatrixWorld(true);
 rig.group.traverse(o=>{
  if(!o.isMesh)return;
  const mesh=o.clone(false);mesh.material=mat;
  mesh.matrixAutoUpdate=false;mesh.matrix.copy(o.matrixWorld);
  if(o.isSkinnedMesh){
   const bones=o.skeleton.bones.map(b=>{const bone=new T.Bone();bone.matrixWorld.copy(b.matrixWorld);return bone});
   mesh.bind(new T.Skeleton(bones,o.skeleton.boneInverses),o.bindMatrix);
  }
  ghost.add(mesh);
 });
 world.add(ghost);echoes.push({ghost,mat,life:13});
}
function fade(clear=false){
 for(let i=echoes.length-1;i>=0;i--){
  const e=echoes[i];e.mat.opacity=.027*e.life--;
  if(clear||e.life<1){
   world.remove(e.ghost);e.ghost.traverse(o=>o.skeleton?.dispose());e.mat.dispose();echoes.splice(i,1);
  }
 }
}
function effects(f,i){
 const radius=shield(f),fx=aura[i];
 fx.rings.forEach((ring,j)=>{
  ring.visible=radius>0;
  ring.position.set(f.x,1.08,0);ring.scale.setScalar(radius);
  ring.rotation.set(.45*j,f.t*.045+j*.83,j*.7);
 });
 if(fx.last!==f){fx.last=f;fx.landTimes.clear()}
 if(f.state!=='myriad'||f.t<=1)fx.landTimes.clear();
 if(f.state==='myriad')for(const packet of f.landed)if(!fx.landTimes.has(packet))fx.landTimes.set(packet,f.t);
 fx.bolts.forEach(({root,trail},j)=>{
  const packet=Math.floor(j/6),launch=26+packet*7,hit=fx.landTimes.get(packet),t=hit??f.t;
  const fade=hit===undefined?1:1-ramp(f.t,hit,hit+5);
  const grow=ramp(f.t,j%6,j%6+8);
  root.visible=f.state==='myriad'&&grow>.001&&t<52+packet*7&&fade>.001;
  trail.visible=root.visible&&t>=launch;
  if(!root.visible)return;
  const [h,tip]=volley({...f,t},j).map(p=>new V(...p));
  root.position.lerpVectors(h,tip,.5);root.scale.setScalar(h.distanceTo(tip)*grow*fade);
  root.quaternion.setFromUnitVectors(new V(0,1,0),tip.sub(h).normalize());
  if(trail.visible){
   const pos=trail.geometry.attributes.position;
   for(let k=0;k<12;k++){
    const st=Math.max(launch,t-k*.58),[a,b]=volley({...f,t:st},j);
    const center=new V(...a).lerp(new V(...b),.63);
    const w=.045*(1-k/11)*fade;
    pos.setXYZ(k*2,center.x,center.y-w,center.z);
    pos.setXYZ(k*2+1,center.x,center.y+w,center.z);
   }
   pos.needsUpdate=true;trail.material.opacity=.42*fade;
  }
 });

}
const sequence={15:'light',28:'light',48:'heavy',105:'draw',131:'light',156:'evade',245:'draw',269:'heavy'};
function notify(text,frames=30){$('message').textContent=text;msg=frames}
function clearKeys(){held.clear();for(const b of buttons.values())b.classList.remove('on')}
function pause(){
 $('status').textContent='暂停';running=false;clearKeys();notify('已暂停 · 按 P 继续',0);
}
function reset(show=false,index=-1){
 if(!ready)return;
 clearKeys();fade(true);game=new Duel();step=0;timer=0;shake=0;exercise=index;demo=show;running=show;
 for(const fx of [...trails,...sparks]){world.remove(fx);fx.geometry.dispose();fx.material.dispose()}
 trails.length=sparks.length=0;
 const gap=index>=0?drills[index][1]:1.56;
 game.p[0].x=-gap/2;game.p[1].x=gap/2;
 game.pose=f=>rigs[game.p.indexOf(f)].pose(f);
 for(const [j,f] of game.p.entries()){
  f.blade=game.pose(f);effects(f,j);shadows[j].position.x=f.x;rigs[j].light.intensity=0;
  $('n'+j).textContent=rigs[j].label;
 }
 $('demo').textContent=demo?'退出演示':'招式演示';
 $('artsDemo').textContent=index>=0?'下一招':'六招演示';
 if(index>=0)notify(arts[drills[index][0]].name,16);else notify(show?'横斩 · 回锋 · 破势':'按 J 起手',show?14:0);hud();
}
function down(k){
 if(!ready)return;
 if(k==='r'){reset();return}
 if(k==='p'){if(game.over)return;if(running)pause();else{running=true;notify('',0)}return}
 if(!buttons.has(k)||held.has(k))return;
 if(demo)reset();
 if(game.over)return;
 if(!running)notify('',0);
 running=true;held.add(k);buttons.get(k).classList.add('on');
 const cmd=pad.find(a=>a[0]===k)[3];
 if(cmd)game.input(0,cmd);
}
function up(k){held.delete(k);buttons.get(k)?.classList.remove('on')}
for(const [k,key,label] of pad){
 const b=document.createElement('button');b.innerHTML='<b>'+key+'</b>'+label;
 b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);down(k)};
 b.onpointerup=b.onpointercancel=b.onlostpointercapture=()=>up(k);
 b.onclick=e=>{if(!e.detail){down(k);up(k)}};
 if(/^[1-6]$/.test(k)){
  b.innerHTML+='<small></small>'; $('skills').append(b);
 }else $('buttons').append(b);
 buttons.set(k,b);
}
window.onkeydown=e=>{
 if(e.target.tagName==='SELECT'||e.altKey||e.ctrlKey||e.metaKey)return;
 const k=e.key.toLowerCase();
 if(buttons.has(k)||k==='r'){e.preventDefault();if(!e.repeat)down(k)}
};
window.onkeyup=e=>up(e.key.toLowerCase());
window.onblur=()=>{if(running&&!game.over)pause();else clearKeys()};
$('mode').onchange=()=>{$('mode').blur();reset()};
$('swap').onclick=()=>{if(ready){rigs.reverse();reset()}};
$('restart').onclick=()=>reset();
$('demo').onclick=()=>reset(!demo);
$('artsDemo').onclick=()=>reset(true,(exercise+1)%drills.length);
function hud(){
 for(const [i,f] of game.p.entries()){
  $('hp'+i).style.width=f.hp+'%';$('qi'+i).style.width=f.qi+'%';
  $('s'+i).textContent=phase(f)+'  '+f.hp;
 }
 const a=game.p[0];
 skillKeys.forEach((id,j)=>{
  const b=buttons.get(String(j+1)),cd=a.cool[id]||0;
  b.lastElementChild.textContent=cd?(cd/60).toFixed(1)+' s':arts[id].cost+' 气';
  b.classList.toggle('dim',!!cd||a.qi<arts[id].cost);
  b.classList.toggle('casting',a.state===id);
 });
 $('status').textContent=demo?'招式演示':a.combo>1?a.combo+' 连击':running?'对练中':'待命';
 $('hint').textContent=game.over?'按 R 再战':demo?'按任一招式键接管并重新开局':
   (a.confirm?'命中 · 可衔接下一招':'间距 '+(game.p[1].x-a.x).toFixed(2)+' m')+'　|　'+
   (a.cd?'瞬斩 '+(a.cd/60).toFixed(1)+' s':'瞬斩就绪')+'　|　'+(a.queue.length?'已预输入 '+a.queue.length+' 招':'体力 '+Math.floor(a.qi));
}
function feedback(e){
 if(!e.point){if(!e.from)notify(e.type,22);return}
 const end=game.over;
 notify(end?(game.p.every(f=>f.hp===0)?'平局':rigs[e.from].label+' 胜'):e.type+(e.damage?'  −'+e.damage:''),end?0:22);
 shake=e.damage>=18?.095:.041;
 for(let i=0;i<14;i++){
  const o=shape(new T.BoxGeometry(.013,.013,.11),i%2?0xffce77:0xfffbea,...e.point);
  o.v=new V(Math.random()-.5,Math.random()-.32,Math.random()-.5).normalize().multiplyScalar(.04+Math.random()*.075);
  o.lookAt(o.position.clone().add(o.v));o.life=12;sparks.push(o);
 }
}
function update(){
 const [a,b]=game.p;
 if(exercise>=0){
  if(step>=drills[exercise][2]){reset(true,(exercise+1)%drills.length);return}
  drillInput(game,exercise,step);
 }else if(demo){
  if(sequence[step])game.input(0,sequence[step]);
  if(step===186)game.input(1,'heavy');
  b.move=step>161&&step<186&&b.x-a.x>1.35?-1:0;a.guard=step>=210&&step<225;
 }else{
  a.move=Number(held.has('d'))-Number(held.has('a'));a.guard=held.has('i');
  opponent(game,$('mode').value);
 }
 step++;
 if(msg&&!--msg)notify('',0);
 const heldFrame=!!game.freeze;
 game.tick();if(!heldFrame)fade();
 for(const e of game.events)feedback(e);
 for(const [i,f] of game.p.entries()){
  const rig=rigs[i];shadows[i].position.x=f.x;
  effects(f,i);
  if(!heldFrame&&f.state==='echo'&&[7,11,22,26,37,41].includes(f.t))snapshot(rig);
  if(f.previous&&f.blade&&!heldFrame&&(cutting(f)||['slash','back','heavy','thrust','draw'].includes(f.state))){
   const g=new T.BufferGeometry().setFromPoints([f.previous[0],f.previous[1],f.blade[1],f.blade[0]].map(p=>new V(...p)));
   g.setIndex([0,1,2,0,2,3]);
   const o=shape(g,i?0xffc073:0x91faff,0,0,0);o.material.transparent=true;o.material.depthWrite=false;o.life=6;trails.push(o);
  }
  rig.light.intensity=f.flash*.24;rig.light.position.set(f.x,1.2,.5);
 }
 for(const list of [sparks,trails])for(let i=list.length-1;i>=0;i--){
  const o=list[i];
  if(o.v){o.position.add(o.v);o.v.y-=.007}else o.material.opacity=o.life*.045;
  if(!--o.life){world.remove(o);o.geometry.dispose();o.material.dispose();list.splice(i,1)}
 }
 shake*=.76;
 if(game.over&&game.p.some(f=>f.t>=45&&f.state==='ko'))running=false;
 hud();
}
let last=0,look=new V(0,1,0);
function render(now){
 const dt=Math.min(.12,Math.max(0,(now-last)/1000));last=now;
 const cine=$('cinema').checked;
 const pace=ready&&demo&&cine?cinema(game.p,camera.aspect).rate:1;
 timer+=dt*pace;
 while(timer>=1/60){if(running)update();timer-=1/60}
 if(ready){
  const shot=cinema(game.p,camera.aspect,cine);
  const smooth=1-Math.exp(-dt*8);
  const desired=new V(...shot.position),target=new V(...shot.target);
  desired.y+=Math.sin(step*2.7)*shake;
  desired.x+=Math.cos(step*1.9)*shake*.65;
  camera.position.lerp(desired,smooth);
  look.lerp(target,smooth);camera.lookAt(look);
 }
 renderer.render(world,camera);
}
function practice(color){
 const root=new T.Group(),joint=(parent,name,x,y,z,r)=>{
  const b=new T.Bone();b.name=name;b.position.set(x,y,z);parent.add(b);
  if(r)shape(new T.SphereGeometry(r,18,12),color,0,0,0,b);
  if(parent.isBone){
   const v=b.position,L=v.length();
   const tube=shape(new T.CylinderGeometry(r*.76,r*.89,L,12),0x344052,v.x/2,v.y/2,v.z/2,parent);
   tube.quaternion.setFromUnitVectors(new V(0,1,0),v.clone().normalize());
  }
  return b;
 };
 const hips=joint(root,'Hips',0,.9,0,.125),spine=joint(hips,'Spine',0,.17,0,.13);
 shape(new T.SphereGeometry(.18,18,12),color,0,.145,0,spine).scale.set(1.17,1.12,.68);
 const head=joint(spine,'Head',0,.48,0,.133);
 shape(new T.BoxGeometry(.19,.052,.068),0x213540,0,.015,.10,head);
 for(const [sign,key] of [[1,'L'],[-1,'R']]){
  const arm=joint(spine,'Arm_'+key,.195*sign,.25,0,.075);
  const fore=joint(arm,'Elbow_'+key,.29*sign,0,0,.06);
  joint(fore,'Hand_'+key,.25*sign,0,0,.057);
  const thigh=joint(hips,'Thigh_'+key,.094*sign,0,0,.079);
  const knee=joint(thigh,'Knee_'+key,0,-.43,0,.072);
  const foot=joint(knee,'Foot_'+key,0,-.43,0,.056);
  shape(new T.BoxGeometry(.1,.08,.2),color,0,-.022,.05,foot);
 }
 return root;
}
async function load(){
 const loader=new GLTFLoader();
 for(const [name,label] of [['hero','云清霜'],['rival','谢无尘']]){
  let r,display=label;
  try{r=fighter((await loader.loadAsync('/assets/'+name+'.glb')).scene)}
  catch(error){
   console.warn(error);
   r=fighter(practice(name==='hero'?0x74ddce:0xf19163));
   display=name==='hero'?'青方人偶':'赤方人偶';
  }
  r.label=display;r.light=new T.PointLight(0xffa05b,0,2);
  world.add(r.group,r.sword,r.light);rigs.push(r);
 }
 camera.position.set(.16,1.55,5);ready=true;reset();renderer.setAnimationLoop(render);
}
load().catch(e=>{notify('角色未载入');$('hint').textContent='请使用含战斗绑定模型的本地包 · '+e.message})
