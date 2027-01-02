import assert from 'node:assert/strict';
import {Duel,footworkInput,FOOTWORK_TICKS,opponent,drills,drillInput} from '../webstudio/combat.mjs';
import {gapBetween,heading,angleDelta,cinema,volley} from '../webstudio/techniques.mjs';
const eps=1e-6;
const center=(g,gap=1.56,angle=0)=>{
 const [a,b]=g.p;
 a.x=-gap/2*Math.cos(angle);a.z=-gap/2*Math.sin(angle);a.yaw=Math.PI/2-angle;
 b.x=gap/2*Math.cos(angle);b.z=gap/2*Math.sin(angle);b.yaw=-Math.PI/2-angle;
};
const walk=(g,x,z,t=20)=>{Object.assign(g.p[0],{move:x,moveZ:z});for(let i=0;i<t;i++)g.tick()};
{
 const g=new Duel();g.p[1].x=3;
 const a=g.p[0],x=a.x,z=a.z;
 walk(g,0,-1);assert(a.z<z-.9);walk(g,0,1);assert(Math.abs(a.z-z)<eps);
 walk(g,-1,0);assert(a.x<x-.9);walk(g,1,0);assert(Math.abs(a.x-x)<eps);
 const before=[a.x,a.z];walk(g,1,-1,10);
 assert(Math.abs(Math.hypot(a.x-before[0],a.z-before[1])-.47)<eps);
 walk(g,0,0,1);assert.equal(a.state,'idle');
}
{
 const g=new Duel(),[a,b]=g.p;center(g,2.35);
 const ranges=[[],[]],strikes=[],turns=[0,0];let last=g.p.map(f=>f.yaw),min=Infinity;
 for(let t=0;t<FOOTWORK_TICKS;t++){
  footworkInput(g,t);g.tick();min=Math.min(min,gapBetween(a,b));
  g.p.forEach((f,i)=>{ranges[i].push([f.x,f.z]);turns[i]+=Math.abs(angleDelta(last[i],f.yaw));last[i]=f.yaw});
  strikes.push(...g.events.filter(e=>e.damage));
  const shot=cinema(g.p,1.7);
  assert(shot.position.every(Number.isFinite));assert(shot.target.every(Number.isFinite));
 }
 for(const path of ranges)for(const axis of [0,1])assert(Math.max(...path.map(p=>p[axis]))-Math.min(...path.map(p=>p[axis]))>1.5);
 assert(ranges[0].some((p,i)=>p[0]>ranges[1][i][0]+.5),'can pass to opposite side');
 assert(min>=.849999);assert(turns.every(v=>v>Math.PI*2));
 assert(strikes.some(e=>e.from===0)&&strikes.some(e=>e.from===1),'both actors actually hit from changing angles');
 console.log('Orbit demo hits:',strikes.map(e=>[e.from,e.damage]),'rotation radians',turns.map(x=>x.toFixed(2)));
}
for(const angle of [0,Math.PI/4,Math.PI/2,Math.PI,Math.PI*1.5]){
 // Rotate whole test around Y. Damage and weapon ownership must not depend on world X.
 const g=new Duel();center(g,1.56,angle);g.input(0,'light');let hits=0;
 for(let t=0;t<55;t++){g.tick();hits+=g.events.filter(e=>e.damage).length}
 assert.equal(hits,1,'rotated attack '+angle);assert.equal(g.p[1].hp,91);
 const h=new Duel();center(h,1.56,angle);h.input(0,'catch');h.input(1,'light');
 for(let t=0;t<65;t++)h.tick();
 assert.deepEqual(h.p.map(f=>f.weapons),[[0,1],[null,null]],'rotated disarm '+angle);
}
{
 const g=new Duel(),[a,b]=g.p;center(g,1.56);
 g.input(0,'heavy');b.moveZ=1;let hit=0;
 for(let t=0;t<45;t++){g.tick();hit+=g.events.filter(e=>e.damage).length}
 assert.equal(hit,0,'moving laterally makes an untracked attack miss');
 assert.equal(b.hp,100);
}
{
 const g=new Duel(),[a,b]=g.p;center(g,2.6,Math.PI/2);
 a.move=1;g.input(0,'evade');for(let i=0;i<26;i++)g.tick();
 assert(a.x>.7,'directional dodge moves the character');
 for(let i=0;i<180;i++){a.move=-1;a.moveZ=1;opponent(g,'still');g.tick();assert(gapBetween(a,b)>=.849999)}
 assert(a.x>=-3.6&&a.z<=3.6);
}
for(const angle of [Math.PI/2,Math.PI,Math.PI*1.5]){
 const g=new Duel();center(g,3.1,angle);
 g.input(0,'myriad');for(let t=0;t<110;t++)g.tick();assert.equal(g.p[1].hp,76);
 const h=new Duel();center(h,3.1,angle);h.input(0,'ward');h.input(1,'myriad');
 let blocks=0;for(let t=0;t<110;t++){h.tick();blocks+=h.events.filter(e=>e.type==='护体').length}
 assert.equal(blocks,4);assert.equal(h.p[0].hp,100);
}
console.log('Four-way/diagonal movement, side swaps, arena boundaries, oblique swings, disarms, directional dodges and misses passed.');
