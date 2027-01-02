import fs from 'node:fs';
import {registerHooks} from 'node:module';
registerHooks({resolve(id,ctx,next){
 if(id==='three')return {shortCircuit:true,url:new URL('../webstudio/assets/three/build/three.module.min.js',import.meta.url).href};
 return next(id,ctx);
}});
globalThis.self=globalThis;
globalThis.ProgressEvent=class{};
globalThis.createImageBitmap=async()=>({width:1,height:1,close(){}});
const {GLTFLoader}=await import('../webstudio/assets/three/examples/jsm/loaders/GLTFLoader.js');
const {fighter}=await import('../webstudio/fighter.js');
const {Duel,drills,drillInput}=await import('../webstudio/combat.mjs');
const rigs=[];
for(const k of ['hero','rival']){
 const buffer=fs.readFileSync('webstudio/assets/'+k+'.glb');
 const model=(await new GLTFLoader().parseAsync(buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength),'')).scene;
 const rig=fighter(model);
 rigs.push(rig);
}


const {sampleReplay,replayShot,impactKick}=await import('../webstudio/replay.mjs');
const {closest}=await import('../webstudio/techniques.mjs');
const data=JSON.parse(fs.readFileSync('webstudio/assets/replay.json','utf8'));
const d=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
let total=0;
for(const clip of data.clips){
 let far=0,feet=0,hand=0,last=null,minBlade=Infinity;
 for(let t=0;t<clip.frames;t+=.5){
  const poses=sampleReplay(data,clip,t),shot=replayShot(poses,clip,t,1.6);
  if(!shot.position.every(Number.isFinite)||!shot.target.every(Number.isFinite)||shot.rate<.38||shot.rate>1)throw Error(clip.id+' camera');
  if(last)far=Math.max(far,d(last.position,shot.position));
  last=shot;
  for(let i=0;i<poses.length;i++){
   let rig=rigs[i],p=poses[i];rig.replay(p,t===0);
   for(const b of Object.values(rig.bones)){
    b.updateWorldMatrix(true,false);
    if(!b.matrixWorld.elements.every(Number.isFinite))throw Error(clip.id+' joint');
   }
   for(const side of ['Left','Right']){
    const b=rig.bones[side+'Foot'];feet=Math.max(feet,d(b.matrixWorld.elements.slice(12,15),p.p[side+'Foot']));
   }
   if(p.weapon){
    const h=rig.bones.RightHand.matrixWorld.elements.slice(12,15);
    if(d(p.p.RightHand,p.weapon[0])<.22)hand=Math.max(hand,d(h,p.weapon[0]));
   }
  }
  if(poses.every(p=>p.weapon))minBlade=Math.min(minBlade,closest(...poses.map(p=>p.weapon)).distance);
  total++;
 }
 console.log(clip.id,'camera max step',far.toFixed(3),'ankle err',feet.toFixed(3),'grip err',hand.toFixed(3),'closest blade',minBlade.toFixed(3));
 if(far>1.2||feet>.005||hand>.005)throw Error(clip.id+' retarget tolerances');
}
if(total<1000||impactKick(0,1).push<.5||impactKick(1,1).push>.001)throw Error('impact envelope');
console.log(total,'half-frame replay samples');
