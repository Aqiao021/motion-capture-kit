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

const run=(cmd,other,d=1.56)=>{
 const g=new Duel();g.p[0].x=-d/2;g.p[1].x=d/2;
 g.pose=f=>rigs[g.p.indexOf(f)].pose(f);
 const a=g.p[0],b=g.p[1],events=[];
 let last=[],drift=0,miss=0,steps=0;
 for(let i=0;i<130;i++){
  if(i===0){g.input(0,cmd);g.input(1,other)}
  b.guard=other==='guard';
  if(cmd==='walk')a.move=i<35?1:i<90?-1:0;
  g.tick();events.push(...g.events.map(e=>[i,e.type,e.damage]));
  for(const [k,foot] of a.feet.entries()){
   const dist=(x,y)=>Math.hypot(...x.map((n,j)=>n-y[j]));
   if(foot.planted&&last[k]?.planted){drift=Math.max(drift,dist(foot.solved,last[k].solved));steps++}
   if(foot.planted)miss=Math.max(miss,dist(foot.point,foot.solved));
  }
  last=a.feet;
 }
 if(!steps||!(drift<.001&&miss<.001))throw Error(cmd+' support drift or IK error');
 console.log(cmd,other,JSON.stringify(events),'planted',steps,'drift',Math.round(1000*drift),'error mm',Math.round(miss*1000));
};
for(const key of ['light','heavy','draw','echo','myriad','ride'])run(key,'idle');
for(const key of ['guard','catch','ward','light'])run('light',key);
run('myriad','ward',3);run('walk','idle',4);

const expected=[['命中','命中','命中','命中'],['命中'],['命中','命中','命中'],['接刃','夺剑','右剑命中','左剑命中','右剑命中','左剑命中'],['命中'],Array(4).fill('护体')];
for(const [i,[skill,gap,total]] of drills.entries()){
 const g=new Duel(),hits=[];
 g.p[0].x=-gap/2;g.p[1].x=gap/2;
 g.pose=f=>rigs[g.p.indexOf(f)].pose(f);
 for(let t=0;t<total;t++){
  drillInput(g,i,t);g.tick();
  hits.push(...g.events.map(e=>e.type));
 }
 console.log(skill,hits);
 if(hits.join()!=expected[i].join())throw Error(skill);
}
