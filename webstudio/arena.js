import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {Duel,opponent,phase,drills,drillInput,weaponCount,canUse,footworkInput,FOOTWORK_TICKS} from './combat.mjs';
import {arts,volley,shield,altitude,cutting,cinema,ramp,closest,gapBetween,depth} from './techniques.mjs';
import {sampleReplay,replayShot,contactCue,impactKick} from './replay.mjs';
import {makeView,viewPosition,rotateView,panView,zoomView,walkView,viewKeys} from './view-camera.mjs';
import {fighter,syncWeapons} from './fighter.js';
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
for(let n=-15;n<=15;n++)box(0,-.042,n*.32,28,.08,.317,n%2?0x495b66:0x50626d);
for(let n=-28;n<=28;n++)box(n*.5,.23,-4.7,.047,.46,.055,0x343841);
box(0,.46,-4.7,28,.065,.086,0x402e31);box(0,.5,-4.7,28,.018,.075,0xd2ac6e);
for(const x of [-6,-3,3,6]){
 box(x,.74,-4.7,.053,1.48,.065,0x392e34);
 box(x,1.44,-4.7,.19,.34,.19,0xffcc83);
 for(const y of [1.25,1.63])box(x,y,-4.7,.26,.05,.26,0x392d31);
}
shape(new T.RingGeometry(1.72,1.733,96),0xd7b573,0,.002,0).rotation.x=-Math.PI/2;
const shadows=[0,1].map(()=>{
 const o=shape(new T.CircleGeometry(.39,36),0x17212b,0,.008,0);
 o.rotation.x=-Math.PI/2;o.scale.y=.48;o.material.transparent=true;o.material.opacity=.5;return o;
});
const rigs=[],trails=[],sparks=[];
let footwork=false,singleExercise=false,exercise=-1,game,running=false,demo=false,timer=0,shake=0,msg=0,step=0,ready=false;
let library=null,reel=null,reelFrame=0,reelPoses=[],reelIndex=-1,reelHold=0;
let lastImpact=-100,impactStrength=0,audioContext=null;
const held=new Set(),buttons=new Map(),freeKeys=new Set();
let free=null,pointer=null;
const pad=[['w','W','向前'],['s','S','向后'],['a','A','向左'],['d','D','向右'],['j','J','轻击','light'],['k','K','重击','heavy'],
 ['q','Q','瞬斩','draw'],['i','I','格挡'],[' ','空格','侧闪','evade'],['p','P','暂停']];
const skillKeys=['myriad','echo','catch','draw','ward'],skillButtons=['1','3','4','5','6'];
skillKeys.forEach((id,i)=>pad.push([skillButtons[i],skillButtons[i],arts[id].name,id]));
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
  ring.position.set(f.x,1.08,depth(f));ring.scale.setScalar(radius);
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
function reset(show=false,index=-1,only=false,roam=false){
 if(!ready)return;
 clearKeys();fade(true);reel=null;reelHold=0;lastImpact=-100;game=new Duel();step=0;timer=0;shake=0;exercise=index;singleExercise=only;demo=show;footwork=roam;running=show;
 for(const fx of [...trails,...sparks]){world.remove(fx);fx.geometry.dispose();fx.material.dispose()}
 trails.length=sparks.length=0;
 const gap=roam?2.35:index>=0?drills[index][1]:1.56;
 game.p[0].x=-gap/2;game.p[1].x=gap/2;
 game.pose=f=>rigs[game.p.indexOf(f)].pose(f);
 for(const [j,f] of game.p.entries()){
  rigs[j].group.visible=true;shadows[j].visible=true;shadows[j].position.z=0;f.blade=game.pose(f);effects(f,j);shadows[j].position.x=f.x;rigs[j].light.intensity=0;
  $('n'+j).textContent=rigs[j].label;
 }
 syncWeapons(rigs,game.p);
 $('libraryDemo').textContent='动作库演练';
 $('demo').textContent=demo&&!footwork?'退出演示':'招式演示';
 $('footwork').textContent=footwork?'重演走位':'走位交锋演示';
 $('artsDemo').textContent=index>=0&&!only?'下一招':'五招演示';
 $('disarmDemo').textContent=only?'重演夺剑':'夺剑反杀';
 if(index>=0)notify(only?'接刃 · 夺剑 · 双剑反击':arts[drills[index][0]].name,25);else notify(roam?'环绕试探 · 贴身进攻 · 拉开再战':show?'横斩 · 回锋 · 破势':'WASD 走位 · J 起手',show?30:0);hud();
}
function down(k){
 if(!ready)return;
 unlockSound();
 if(k==='r'){reset();return}
 if(k==='p'){if(game.over&&!reel)return;if(running)pause();else{running=true;notify('',0)}return}
 if(!buttons.has(k)||held.has(k))return;
 if(demo){
  if(reel)reset(); // authored replay has no live combat state
  else{
   demo=false;exercise=-1;singleExercise=false;footwork=false;clearKeys();
   for(const f of game.p){f.move=f.moveZ=0;f.guard=false}
   $('artsDemo').textContent='五招演示';$('disarmDemo').textContent='夺剑反杀';$('demo').textContent='招式演示';$('footwork').textContent='走位交锋演示';
   notify('已接管当前战斗',24);
  }
 }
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
function focusView(){
 if(!ready||!free)return;
 const centers=reel?reelPoses.map(p=>p.p.Hips):game.p.map(f=>[f.x,1,f.depth??depth(f)]);
 if(!centers.length)return;
 free.target=[centers.reduce((x,p)=>x+p[0],0)/centers.length,1.05,centers.reduce((x,p)=>x+p[2],0)/centers.length];
}
function toggleView(){
 if(!ready)return;
 clearKeys();freeKeys.clear();pointer=null;
 if(free){free=null;baseCam.copy(camera.position);baseFov=camera.fov}
 else{free=makeView(camera.position.toArray(),look.toArray());free.dist=Math.max(.8,free.dist)}
 $('freeView').setAttribute('aria-pressed',String(!!free));$('freeView').textContent=free?'返回电影镜头':'自由观察';
 $('focusView').disabled=!free;container.classList.toggle('free',!!free);
 $('viewHelp').hidden=!free;
}
$('freeView').onclick=toggleView;$('focusView').onclick=focusView;
renderer.domElement.onpointerdown=e=>{
 if(!free)return;
 e.preventDefault();pointer={id:e.pointerId,x:e.clientX,y:e.clientY,pan:e.button===2||e.shiftKey};
 renderer.domElement.setPointerCapture(e.pointerId);
};
renderer.domElement.onpointermove=e=>{
 if(!free||!pointer||pointer.id!==e.pointerId)return;
 const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;
 (pointer.pan?panView:rotateView)(free,dx,dy);pointer.x=e.clientX;pointer.y=e.clientY;
};
renderer.domElement.onpointerup=renderer.domElement.onpointercancel=renderer.domElement.onlostpointercapture=()=>{pointer=null};
renderer.domElement.oncontextmenu=e=>{if(free)e.preventDefault()};
renderer.domElement.addEventListener('wheel',e=>{if(free){e.preventDefault();zoomView(free,e.deltaY)}},{passive:false});
window.onkeydown=e=>{
 if(e.target.tagName==='SELECT'||e.altKey||e.ctrlKey||e.metaKey)return;
 const k=e.key.toLowerCase();
 if(k==='v'){e.preventDefault();if(!e.repeat)toggleView();return}
 if(free&&k==='n'){e.preventDefault();if(ready&&!e.repeat){if(running)pause();update()}return}
 if(free&&(viewKeys.has(k)||k==='home'||k==='escape')){
  e.preventDefault();if(k==='home')focusView();else if(k==='escape')toggleView();else freeKeys.add(k);return;
 }
 const moveKey=({arrowup:'w',arrowdown:'s',arrowleft:'a',arrowright:'d'})[k]||k;
 if(buttons.has(moveKey)||moveKey==='r'){e.preventDefault();if(!e.repeat)down(moveKey)}
};
window.onkeyup=e=>{const k=e.key.toLowerCase();freeKeys.delete(k);up(({arrowup:'w',arrowdown:'s',arrowleft:'a',arrowright:'d'})[k]||k)};
window.onblur=()=>{freeKeys.clear();pointer=null;if(running&&!game.over)pause();else clearKeys()};
$('mode').onchange=()=>{$('mode').blur();reset()};
$('swap').onclick=()=>{if(ready){rigs.reverse();reset()}};
$('restart').onclick=()=>reset();
$('demo').onclick=()=>{unlockSound();reset(!demo||footwork)};
$('footwork').onclick=()=>{unlockSound();reset(true,-1,false,true)};
$('libraryDemo').onclick=()=>{if(ready)startReel(reel?reelIndex+1:Number($('libraryClip').value)||0)};
$('libraryClip').onchange=()=>{if(ready){$('libraryClip').blur();startReel(Number($('libraryClip').value))}};
$('sound').onchange=unlockSound;
$('artsDemo').onclick=()=>{unlockSound();reset(true,(exercise+1)%drills.length)};
$('disarmDemo').onclick=()=>{unlockSound();reset(true,drills.findIndex(d=>d[0]==='catch'),true)};
function hud(){
 for(const [i,f] of game.p.entries()){
  $('hp'+i).style.width=f.hp+'%';$('qi'+i).style.width=f.qi+'%';
  $('s'+i).textContent=phase(f)+'  '+f.hp;
  $('w'+i).textContent=['空手','单剑','双剑'][weaponCount(f)];
 }
 const a=game.p[0];
 skillKeys.forEach((id,j)=>{
  const b=buttons.get(skillButtons[j]),cd=a.cool[id]||0;
  b.lastElementChild.textContent=!canUse(a,id)?(id==='catch'&&weaponCount(a)?'需空闲左手':'缺剑'):cd?(cd/60).toFixed(1)+' s':arts[id].cost+' 气';
  b.classList.toggle('dim',!!cd||a.qi<arts[id].cost||!canUse(a,id));
  b.classList.toggle('casting',a.state===id);
 });
 const names=['冲掌','轻击','双剑连斩'],heavies=['沉掌','重击','双剑破岳'];
 for(const [k,key,label] of [['j','J',names[weaponCount(a)]],['k','K',heavies[weaponCount(a)]]]){
  const b=buttons.get(k),v='<b>'+key+'</b>'+label;if(b.innerHTML!==v)b.innerHTML=v;
 }
 $('status').textContent=demo?(footwork?'走位交锋':'招式演示'):a.combo>1?a.combo+' 连击':running?'对练中':'待命';
 $('hint').textContent=game.over?'按 R 再战':demo?(singleExercise?'按 J / K 接管当前战斗 · 已夺剑时直接使用双剑':'按任一招式键接管当前战斗'):
   (a.confirm?'命中 · 可衔接下一招':'间距 '+gapBetween(a,game.p[1]).toFixed(2)+' m')+'　|　'+
   (a.cd?'瞬斩 '+(a.cd/60).toFixed(1)+' s':'瞬斩就绪')+'　|　'+(a.queue.length?'已预输入 '+a.queue.length+' 招':'体力 '+Math.floor(a.qi));
}
function unlockSound(){
 if(!$('sound').checked)return;
 try{audioContext??=new (window.AudioContext||window.webkitAudioContext)();audioContext.resume().catch(()=>{})}catch{}
}
function impactSound(strength,metal){
 if(!audioContext||audioContext.state!=='running'||!$('sound').checked)return;
 const c=audioContext,t=c.currentTime,gain=c.createGain();
 gain.connect(c.destination);gain.gain.setValueAtTime(.0001,t);
 gain.gain.exponentialRampToValueAtTime(.12*strength,t+.008);
 gain.gain.exponentialRampToValueAtTime(.0001,t+(metal?.24:.15));
 const noise=c.createBuffer(1,Math.floor(c.sampleRate*.07),c.sampleRate);
 const samples=noise.getChannelData(0);
 for(let i=0;i<samples.length;i++)samples[i]=(Math.random()*2-1)*Math.exp(-i/samples.length*5);
 const n=c.createBufferSource(),filter=c.createBiquadFilter(),ng=c.createGain();
 n.buffer=noise;filter.type=metal?'highpass':'lowpass';filter.frequency.value=metal?1500:420;ng.gain.value=metal?.55:1;
 n.connect(filter);filter.connect(ng);ng.connect(gain);n.start();
 for(const [hz,ratio] of metal?[[1300,1],[2290,.47],[3630,.16]]:[[130,1],[63,.6]]){
  const o=c.createOscillator(),v=c.createGain();o.type=metal?'sine':'triangle';
  o.frequency.setValueAtTime(hz,t);o.frequency.exponentialRampToValueAtTime(hz*(metal?.92:.40),t+.14);
  v.gain.value=ratio;o.connect(v);v.connect(gain);o.start();o.stop(t+.25);
 }
}
function burst(point,strength,metal){
 const n=metal?32:18;
 for(let i=0;i<n;i++){
  const o=shape(new T.BoxGeometry(.012,.012,.13+strength*.06),metal?(i%3?0xffd28c:0xfff9dc):0xc7eaff,...point);
  o.v=new V(Math.random()-.5,Math.random()-.33,Math.random()-.5).normalize().multiplyScalar(.035+Math.random()*.14*strength);
  o.lookAt(o.position.clone().add(o.v));o.life=10+Math.round(Math.random()*7);sparks.push(o);
 }
 const ring=shape(new T.RingGeometry(.88,1,48),metal?0xffdbaa:0xc4e7ff,...point);
 ring.scale.setScalar(.06);ring.material.transparent=true;ring.material.depthWrite=false;ring.ring=true;ring.life=11;sparks.push(ring);
 lastImpact=performance.now()/1000;impactStrength=strength;impactSound(strength,metal);
}
function feedback(e){
 if(!e.point){if(!e.from)notify(e.type,22);return}
 const end=game.over;
 notify(end?(game.p.every(f=>f.hp===0)?'平局':rigs[e.from].label+' 胜'):e.type+(e.damage?'  −'+e.damage:''),end?0:22);
 const metal=/交锋|格挡|弹反|接刃|夺剑|护体/.test(e.type);
 const strength=e.type==='夺剑'?1.4:e.damage>=18?1.35:e.damage>=9?1:.66;
 shake=strength*.1;burst(e.point,metal?Math.max(.9,strength):strength,metal);
 if(e.type==='夺剑')notify('夺剑成功 · 双剑架势',40);
}
function decayEffects(){
 for(const list of [sparks,trails])for(let i=list.length-1;i>=0;i--){
  const o=list[i];
  if(o.v){o.position.add(o.v);o.v.y-=.009}
  else if(o.ring){o.quaternion.copy(camera.quaternion);o.scale.multiplyScalar(1.27);o.material.opacity=o.life/18}
  else o.material.opacity=o.life*.065;
  if(!--o.life){world.remove(o);o.geometry.dispose();o.material.dispose();list.splice(i,1)}
 }
 shake*=.76;
}
function drawReel(resetRig=false){
 reelPoses=sampleReplay(library,reel,reelFrame);
 for(let i=0;i<rigs.length;i++){
  const pose=reelPoses[i];rigs[i].group.visible=!!pose;
  if(!pose){rigs[i].sword.visible=false;shadows[i].visible=false;continue}
  $('w'+i).textContent=pose.weapon?'单剑':'空手';rigs[i].replay(pose,resetRig);shadows[i].visible=true;shadows[i].position.x=pose.p.Hips[0];shadows[i].position.z=pose.p.Hips[2];
 }
}
function startReel(index){
 if(!library?.clips.length){notify('动作库尚未生成');return}
 reset();unlockSound();reelIndex=(index+library.clips.length)%library.clips.length;reel=library.clips[reelIndex];$('libraryClip').value=String(reelIndex);reelFrame=0;reelHold=0;
 running=true;demo=true;drawReel(true);
 $('status').textContent='动作库演练';$('libraryDemo').textContent='下一段';$('hint').textContent=reel.title+' · 预编排双人动作';
 notify(reel.title,25);
}
function updateReel(){
 if(reelHold>0){reelHold--;decayEffects();return}
 const old=reelFrame,prevPoses=reelPoses;reelFrame+=library.fps/60;
 if(reelFrame>=reel.frames+12){startReel(reelIndex+1);return}
 drawReel();
 for(let i=0;i<reelPoses.length;i++){
  const a=prevPoses[i]?.weapon,b=reelPoses[i].weapon;if(!a||!b)continue;
  if(new V(...a[1]).distanceTo(new V(...b[1]))<.028)continue;
  const g=new T.BufferGeometry().setFromPoints([a[0],a[1],b[1],b[0]].map(p=>new V(...p)));
  g.setIndex([0,1,2,0,2,3]);const o=shape(g,i?0xffc073:0x91faff,0,0,0);
  o.material.transparent=true;o.material.depthWrite=false;o.life=8;trails.push(o);
 }
 for(const [frame,label] of reel.events){
  if(frame<=old||frame>reelFrame)continue;
  notify(label,20);
  if(!contactCue(label))continue;
  const [a,b]=reelPoses;
  const metal=/刃|剑|角力/.test(label)&&a.weapon&&b?.weapon;
  let point=b?b.p.Chest.slice():a.p.Hips.slice();
  if(metal){
   const h=closest(a.weapon,b.weapon);
   // Catalog beat labels guide timing; spark only if the blade axes actually approach.
   if(h.distance>.18)continue;
   point=h.point;
  }else if(/落地|着地/.test(label)){point=a.p.LeftFoot.slice()}
  burst(point,metal?1.12:1.28,!!metal);reelHold=4;
 }
 if(msg&&!--msg)notify('',0);
 decayEffects();
}
function update(){
 if(reel){updateReel();return}
 const [a,b]=game.p;
 if(exercise>=0){
  if(step>=drills[exercise][2]){reset(true,singleExercise?exercise:(exercise+1)%drills.length,singleExercise);return}
  drillInput(game,exercise,step);
 }else if(footwork){
  if(step>=FOOTWORK_TICKS||game.over){reset(true,-1,false,true);return}
  footworkInput(game,step);
 }else if(demo){
  if(sequence[step])game.input(0,sequence[step]);
  if(step===186)game.input(1,'heavy');
  b.move=step>161&&step<186&&b.x-a.x>1.35?-1:0;b.moveZ=0;a.guard=step>=210&&step<225;
 }else{
  a.move=Number(held.has('d'))-Number(held.has('a'));a.moveZ=Number(held.has('s'))-Number(held.has('w'));a.guard=held.has('i');
  opponent(game,$('mode').value);
 }
 step++;
 if(msg&&!--msg)notify('',0);
 const heldFrame=!!game.freeze;
 game.tick();syncWeapons(rigs,game.p);if(!heldFrame)fade();
 for(const e of game.events)feedback(e);
 for(const [i,f] of game.p.entries()){
  const rig=rigs[i];shadows[i].position.x=rig.group.position.x;shadows[i].position.z=rig.group.position.z;
  effects(f,i);
  if(!heldFrame&&f.state==='echo'&&[7,11,22,26,37,41].includes(f.t))snapshot(rig);
  // Both blades leave their own swept ribbons, using the corresponding weapon identity.
  const arcs=[];
  if(!heldFrame&&(cutting(f)||['slash','back','heavy','thrust','draw','twin','twinHeavy'].includes(f.state))){
   if(f.weapons[0]!==null)arcs.push([f.previous,f.blade,f.weapons[0]]);
   if(f.weapons[1]!==null&&['twin','twinHeavy'].includes(f.state))arcs.push([f.previousLeft,f.leftBlade,f.weapons[1]]);
  }
  for(const [old,now,id] of arcs){
   if(!old||!now||new V(...old[1]).distanceTo(new V(...now[1]))<.022)continue;
   const g=new T.BufferGeometry().setFromPoints([old[0],old[1],now[1],now[0]].map(p=>new V(...p)));
   g.setIndex([0,1,2,0,2,3]);
   const o=shape(g,id?0xffc073:0x91faff,0,0,0);o.material.transparent=true;o.material.depthWrite=false;o.life=8;trails.push(o);
  }
  rig.light.intensity=f.flash*.24;rig.light.position.set(f.x,1.2,depth(f)+.5);
 }
 decayEffects();
 if(game.over&&game.p.some(f=>f.t>=45&&f.state==='ko'))running=false;
 hud();
}
let last=0,look=new V(0,1,0),baseCam=new V(.16,1.55,5),baseFov=29;
function render(now){
 const dt=Math.min(.12,Math.max(0,(now-last)/1000));last=now;
 const cine=$('cinema').checked;
 const getShot=()=>reel?replayShot(reelPoses,reel,reelFrame,camera.aspect,cine):cinema(game.p,camera.aspect,cine);
 const pace=ready&&demo&&cine&&!free?getShot().rate:1;
 timer+=dt*pace;
 while(timer>=1/60){if(running)update();timer-=1/60}
 if(ready){
  if(free){
   walkView(free,freeKeys,dt);camera.position.fromArray(viewPosition(free));look.fromArray(free.target);
   camera.fov=38;camera.updateProjectionMatrix();camera.lookAt(look);$('hitflash').style.opacity='0';
  }else{
   const shot=getShot(),smooth=1-Math.exp(-dt*13);
   baseCam.lerp(new V(...shot.position),smooth);look.lerp(new V(...shot.target),smooth);
   baseFov=T.MathUtils.lerp(baseFov,shot.fov||29,smooth);
   const kick=impactKick(performance.now()/1000-lastImpact,impactStrength);
   const offset=baseCam.clone().sub(look).normalize();
   camera.position.copy(baseCam).addScaledVector(offset,cine?-kick.push:0);
   camera.position.y+=kick.shake;camera.position.x+=kick.shake*.65;
   camera.fov=baseFov;camera.updateProjectionMatrix();camera.lookAt(look);
   if(cine)camera.rotateZ(kick.roll);
   $('hitflash').style.opacity=String(kick.flash);
  }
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
 try{
  library=$('libraryTracks')?JSON.parse($('libraryTracks').textContent):await fetch('/assets/replay.json').then(r=>{if(!r.ok)throw Error('missing library');return r.json()});
  $('libraryDemo').disabled=!library?.clips?.length;
  $('libraryClip').disabled=$('libraryDemo').disabled;
  $('libraryClip').replaceChildren(...library.clips.map((c,i)=>new Option(c.title,String(i))));
 }catch{$('libraryDemo').disabled=true;$('libraryDemo').title='请生成武侠库 replay.json'}
 const loader=new GLTFLoader();
 for(const [name,label] of [['hero','云清霜'],['rival','谢无尘']]){
  let r,display=label;
  try{r=fighter((await loader.loadAsync('/assets/'+name+'.glb')).scene,name==='hero'?0xd5c58d:0xb98552)}
  catch(error){
   console.warn(error);
   r=fighter(practice(name==='hero'?0x74ddce:0xf19163),name==='hero'?0xd5c58d:0xb98552);
   display=name==='hero'?'青方人偶':'赤方人偶';
  }
  r.label=display;r.light=new T.PointLight(0xffa05b,0,2);
  world.add(r.group,r.sword,r.light);rigs.push(r);
 }
 camera.position.set(.16,1.55,5);ready=true;reset(true,-1,false,true);renderer.setAnimationLoop(render);
}
load().catch(e=>{notify('角色未载入');$('hint').textContent='请使用含战斗绑定模型的本地包 · '+e.message})
