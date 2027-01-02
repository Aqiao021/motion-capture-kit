import assert from 'node:assert/strict';
import {Duel,drills,drillInput} from '../webstudio/combat.mjs';
import {sweep,altitude,arts} from '../webstudio/techniques.mjs';

const blade=(x,z=0)=>[[x,0,z],[x,1,z]];
const target=[[-.2,.5,0],[.2,.5,0]];
const fast=sweep(blade(-2),blade(2),target,target,.05);
assert.ok(Math.abs(fast.time-.4375)<.0001);
assert.equal(sweep(blade(-2,.1),blade(2,.1),target,target,.05),null);
const crossing=sweep(blade(-2),blade(2),blade(2),blade(-2),.04);
assert.ok(Math.abs(crossing.time-.495)<.0001);

const damage={myriad:24,echo:27,catch:54,draw:18,ward:0};
assert.equal(drills.length,5);
for(const [i,[id,gap,duration]] of drills.entries()){
 const g=new Duel(),[a,b]=g.p;
 a.x=-gap/2;b.x=gap/2;
 let peak=0;
 for(let t=0;t<duration;t++){
  drillInput(g,i,t);g.tick();
  if(t===9)assert.equal(a.cool[id],arts[id].cool);
  peak=Math.max(peak,altitude(a));
 }
 assert.equal(a.hp,100,id);
 assert.equal(b.hp,100-damage[id],id);
 assert.equal(peak,0);
 if(id==='catch'){assert.deepEqual(a.weapons,[0,1]);assert.deepEqual(b.weapons,[null,null])}
}
const g=new Duel();
g.input(0,'myriad');g.input(1,'light');
g.p[0].x=-.78;g.p[1].x=.78;
for(let i=0;i<100;i++)g.tick();
assert.equal(g.p[0].hp,91);
assert.equal(g.p[1].hp,100);
assert.ok(arts.ride,'traversal asset remains reusable');
const transport=new Duel();transport.input(0,'ride');for(let i=0;i<90;i++){transport.tick();assert.notEqual(transport.p[0].state,'ride')}assert.equal(transport.p[1].hp,100);
console.log('Five live drills, interruption and swept contacts passed');
