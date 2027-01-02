import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {Duel,opponent,phase} from './combat.mjs';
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
let game,running=false,demo=false,timer=0,shake=0,msg=0,step=0,ready=false;
const held=new Set(),buttons=new Map();
const pad=[['a','A','后退'],['d','D','前进'],['j','J','轻击','light'],['k','K','重击','heavy'],
 ['q','Q','瞬斩','draw'],['i','I','格挡'],[' ','空格','侧闪','evade'],['p','P','暂停']];
const sequence={15:'light',28:'light',48:'heavy',105:'draw',131:'light',156:'evade',245:'draw',269:'heavy'};
function notify(text,frames=30){$('message').textContent=text;msg=frames}
function clearKeys(){held.clear();for(const b of buttons.values())b.classList.remove('on')}
function pause(){
 $('status').textContent='暂停';running=false;clearKeys();notify('已暂停 · 按 P 继续',0);
}
function reset(show=false){
 if(!ready)return;
 clearKeys();game=new Duel();step=0;timer=0;shake=0;demo=show;running=show;
 for(const fx of [...trails,...sparks]){world.remove(fx);fx.geometry.dispose();fx.material.dispose()}
 trails.length=sparks.length=0;
 game.p[0].x=-.78;game.p[1].x=.78;
 game.pose=f=>rigs[game.p.indexOf(f)].pose(f);
 for(const [j,f] of game.p.entries()){
  f.blade=game.pose(f);
  $('n'+j).textContent=rigs[j].label;
 }
 $('demo').textContent=demo?'退出演示':'招式演示';
 notify(show?'横斩 · 回锋 · 破势':'按 J 起手',show?14:0);hud();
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
 $('buttons').append(b);buttons.set(k,b);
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
function hud(){
 for(const [i,f] of game.p.entries()){
  $('hp'+i).style.width=f.hp+'%';$('qi'+i).style.width=f.qi+'%';
  $('s'+i).textContent=phase(f)+'  '+f.hp;
 }
 const a=game.p[0];
 $('status').textContent=demo?'招式演示':a.combo>1?a.combo+' 连击':running?'对练中':'待命';
 $('hint').textContent=game.over?'按 R 再战':demo?'按任一招式键接管并重新开局':
   (a.confirm?'命中 · 可衔接下一招':'间距 '+(game.p[1].x-a.x).toFixed(2)+' m')+'　|　'+
   (a.cd?'瞬斩 '+(a.cd/60).toFixed(1)+' s':'瞬斩就绪')+'　|　'+(a.queue.length?'已预输入 '+a.queue.length+' 招':'体力 '+Math.floor(a.qi));
}
function feedback(e){
 const end=game.over;
 notify(end?rigs[e.from].label+' 胜':e.type+(e.damage?'  −'+e.damage:''),end?0:22);
 shake=e.damage>=18?.095:.041;
 for(let i=0;i<14;i++){
  const o=shape(new T.BoxGeometry(.013,.013,.11),i%2?0xffce77:0xfffbea,...e.point);
  o.v=new V(Math.random()-.5,Math.random()-.32,Math.random()-.5).normalize().multiplyScalar(.04+Math.random()*.075);
  o.lookAt(o.position.clone().add(o.v));o.life=12;sparks.push(o);
 }
}
function update(){
 const [a,b]=game.p;
 if(demo){
  if(sequence[step])game.input(0,sequence[step]);
  if(step===186)game.input(1,'heavy');
  b.move=step>161&&step<186&&b.x-a.x>1.35?-1:0;a.guard=step>=210&&step<225;
 }else{
  a.move=Number(held.has('d'))-Number(held.has('a'));a.guard=held.has('i');
  opponent(game,$('mode').value);
 }
 step++;
 if(msg&&!--msg)notify('',0);
 game.tick();
 for(const e of game.events)feedback(e);
 for(const [i,f] of game.p.entries()){
  const rig=rigs[i];shadows[i].position.x=f.x;
  if(f.previous&&f.blade&&!game.freeze&&['slash','back','heavy','thrust','draw'].includes(f.state)){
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
let last=0;
function render(now){
 timer+=Math.min(.12,(now-last)/1000);last=now;
 while(timer>=1/60){if(running)update();timer-=1/60}
 if(ready){
  const [a,b]=game.p,x=(a.x+b.x)/2;
  camera.position.set(x+.16,1.32+(Math.random()-.5)*shake,Math.max(4.7,(b.x-a.x+2.42)*2/camera.aspect));
  camera.lookAt(x,.92,0);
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
 ready=true;reset();renderer.setAnimationLoop(render);
}
load().catch(e=>{notify('角色未载入');$('hint').textContent='请使用含战斗绑定模型的本地包 · '+e.message})
