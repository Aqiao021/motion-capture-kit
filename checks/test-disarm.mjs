import assert from 'node:assert/strict';
import {Duel,drills,drillInput,weaponCount,canUse,opponent} from '../webstudio/combat.mjs';
const start=(gap=1.56)=>{
 const g=new Duel();g.p[0].x=-gap/2;g.p[1].x=gap/2;return g;
};
const run=(g,n,cue=()=>{})=>{
 const e=[];for(let i=0;i<n;i++){cue(i);g.tick();e.push(...g.events);
  const ids=g.p.flatMap(f=>f.weapons).filter(x=>x!==null);
  assert.deepEqual(ids.sort(),[0,1]); // no sword may be duplicated or deleted
 }return e;
};
{
 const g=start(),[a,b]=g.p;
 const i=drills.findIndex(d=>d[0]==='catch');
 const events=run(g,drills[i][2],t=>drillInput(g,i,t));
 assert.deepEqual(events.map(e=>e.type),['接刃','夺剑','右剑命中','左剑命中','右剑命中','左剑命中']);
 assert.deepEqual(events.map(e=>e.damage),[0,0,11,11,16,16]);
 assert.deepEqual(a.weapons,[0,1]);assert.deepEqual(b.weapons,[null,null]);
 assert.equal(b.hp,46);assert.equal(a.hp,100);
 assert(!canUse(b,'draw'));assert(!canUse(b,'myriad'));assert(canUse(b,'ward'));
 const attempt=run(g,120,t=>{if(t===0)g.input(1,'draw');if(t===15)g.input(0,'catch')});
 assert(attempt.some(e=>e.type==='需要手持剑'));assert(attempt.some(e=>e.type==='无空闲手夺剑'));
 // Get close enough for the disarmed palm strike to connect.
 a.x=-.57;b.x=.57;
 const palm=run(g,50,t=>{if(t===0)g.input(1,'light')});
 assert(palm.some(e=>e.damage===6));assert.equal(weaponCount(b),0);
}
{
 const g=start(4),e=run(g,70,t=>{if(t===0){g.input(0,'catch');g.input(1,'light')}});
 assert(!e.some(x=>x.type==='接刃'||x.type==='夺剑'));
 assert.deepEqual(g.p.map(f=>f.weapons),[[0,null],[1,null]]);
}
{
 const g=start(),e=run(g,45,t=>{if(t===0){g.input(0,'catch');g.input(1,'light')}});
 assert.deepEqual(e.map(x=>x.type),['接刃','夺剑']);
 const [a,b]=g.p;
 assert.equal(weaponCount(a),2);assert.equal(weaponCount(b),0);
 // The first 21 shared-grip ticks do not change owner, even through hit stop.
 const g2=start();let saw=false;
 run(g2,60,t=>{
  if(t===0){g2.input(0,'catch');g2.input(1,'light')}
  if(g2.grapple&&g2.grapple.t<22){saw=true;assert.deepEqual(g2.p.map(f=>f.weapons),[[0,null],[1,null]])}
 });assert(saw);
}
{
 const g=start(1.15);g.p[1].weapons=[null,null];g.p[0].weapons=[0,1];
 const e=run(g,220,()=>opponent(g,'duel'));
 assert(e.some(x=>x.damage===6||x.damage===12));assert.equal(weaponCount(g.p[1]),0);
}
console.log('Disarm ownership, independent dual hits, empty-hand combat, misses and repeat prevention passed');
