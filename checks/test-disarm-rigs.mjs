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
const {fighter,syncWeapons}=await import('../webstudio/fighter.js');
const {Duel,drills,drillInput}=await import('../webstudio/combat.mjs');
const rigs=[];
for(const k of ['hero','rival']){
 const buffer=fs.readFileSync('webstudio/assets/'+k+'.glb');
 const model=(await new GLTFLoader().parseAsync(buffer.buffer.slice(buffer.byteOffset,buffer.byteOffset+buffer.byteLength),'')).scene;
 const rig=fighter(model);
 rigs.push(rig);
}


const {weaponCount,canUse}=await import('../webstudio/combat.mjs');
const {closest,edge}=await import('../webstudio/techniques.mjs');
const assert=(await import('node:assert/strict')).default;
const d=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
function setup(gap=1.56){
 const g=new Duel();g.p[0].x=-gap/2;g.p[1].x=gap/2;
 g.pose=f=>rigs[g.p.indexOf(f)].pose(f);
 return g;
}
for(const captor of [0,1]){
 const g=setup(),a=g.p[captor],b=g.p[1-captor];
 const victimWeapon=b.weapons[0],mesh=rigs[victimWeapon].sword;
 let startX,depth=0,advance=0,swing=0;
 let prevPos,prevCount=1,ownershipChanged=0,grip=0,wrist=0,transferDelta=0,distances=[],events=[],priorFeet=new Map(),drift=0,releaseStep=0,lastWrist;
 for(let t=0;t<200;t++){
  if(t===0){g.input(captor,'catch');g.input(1-captor,'light')}
  if(a.weapons[1]!==null&&a.state==='idle'&&!a.demoCuts){g.input(captor,'light');a.demoCuts=1}
  g.tick();syncWeapons(rigs,g.p);events.push(...g.events);
  for(const f of g.p)for(const [i,foot] of (f.feet||[]).entries()){
   const key=f.dir+':'+i,last=priorFeet.get(key);
   if(foot.planted&&last?.planted)drift=Math.max(drift,d(foot.solved,last.solved));
   priorFeet.set(key,foot);
  }
  const count=weaponCount(a);
  assert.equal(g.p.flatMap(f=>f.weapons).filter(x=>x!==null).length,2);
  assert.equal(new Set(g.p.flatMap(f=>f.weapons).filter(x=>x!==null)).size,2);
  assert(rigs.every(r=>r.sword.visible),'no disappearing sword');
  if(a.grapple&&a.grapple.t>=1&&a.state==='bind'){
   startX??=a.x;
   depth=Math.max(depth,Math.abs(a.depth));advance=Math.max(advance,Math.abs(a.x-startX));
   swing+=a.feet.filter(f=>!f.planted).length;
   const h=rigs[captor].bones.LeftHand;h.updateWorldMatrix(true,false);
   grip=Math.max(grip,d(h.matrixWorld.elements.slice(12,15),a.grapple.grip));
  }
  if(a.grapple&&!a.grapple.transferred&&a.grapple.t>=1){
   const joint=rigs[1-captor].bones.RightHand;joint.updateWorldMatrix(true,false);
   wrist=Math.max(wrist,d(joint.matrixWorld.elements.slice(12,15),a.grapple.axis[0]));
  }
  const joint=rigs[1-captor].bones.RightHand;joint.updateWorldMatrix(true,false);
  const wristPoint=joint.matrixWorld.elements.slice(12,15);
  if(count===2&&prevCount!==2){releaseStep=d(wristPoint,lastWrist);ownershipChanged++;transferDelta=d(mesh.position.toArray(),prevPos);assert.equal(mesh.userData.slot,1);assert.equal(mesh.userData.owner,a.dir)}
  if(count===2&&a.blade&&a.leftBlade){distances.push(closest(edge(a.blade),edge(a.leftBlade)).distance)}
  prevPos=mesh.position.toArray();prevCount=count;lastWrist=wristPoint;
 }
 console.log('captor',captor,'events',events.map(e=>e.type),'hp',b.hp,'grip max',grip,'victim wrist max',wrist,'transfer step',transferDelta,'release wrist step',releaseStep,'blade clearance min',Math.min(...distances),'planted drift',drift);
 assert.equal(ownershipChanged,1);assert.equal(weaponCount(b),0);assert.equal(a.weapons[1],victimWeapon);
 assert(events.some(e=>e.type==='右剑命中'));assert(events.some(e=>e.type==='左剑命中'));
 console.log('capture step: lateral',depth,'advance',advance,'swing frames',swing);
 assert(depth>.14&&advance>.09&&swing>4,'disarm must move the body and take a step');
 assert(grip<.025);assert(wrist<.025);assert(transferDelta<.09);assert(releaseStep<.06);assert(drift<.001);
 // Disarmed enemy may still use palms, but cannot issue sword attacks or spawn a sword.
 assert(!canUse(b,'draw'));assert(!canUse(b,'catch'));
 g.input(1-captor,'draw');g.tick();assert(g.events.some(e=>e.type==='需要手持剑'));
 g.input(1-captor,'light');g.tick();assert.equal(b.state,'palm');
}
const g=setup(4);g.input(0,'catch');g.input(1,'light');for(let t=0;t<80;t++)g.tick();
assert.deepEqual(g.p.map(f=>f.weapons),[[0,null],[1,null]]);
{
 const g=setup(1.14),[a,b]=g.p;a.weapons=[0,1];b.weapons=[null,null];
 g.input(1,'light');const events=[];
 for(let i=0;i<60;i++){g.tick();syncWeapons(rigs,g.p);events.push(...g.events)}
 assert(events.some(e=>e.damage===6),'real-rig palm strike');
 assert.equal(b.weapons[0],null);
}
const fresh=new Duel();for(const f of fresh.p)f.blade=fresh.pose?fresh.pose(f):rigs[fresh.p.indexOf(f)].pose(f);
syncWeapons(rigs,fresh.p);assert(rigs.every((r,i)=>r.sword.userData.slot===0&&r.sword.userData.owner===fresh.p[i].dir));
console.log('Two real-rig disarm paths, unique mesh ownership, both blades and whiff/reset passed.');
