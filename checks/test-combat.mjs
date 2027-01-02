import assert from 'node:assert/strict';
import {Duel,opponent} from '../webstudio/combat.mjs';
const setup=(d=1.5)=>{
 const g=new Duel();g.p[0].x=-d/2;g.p[1].x=d/2;return g;
};
function play(g,n,schedule={}){
 const events=[];
 for(let i=0;i<n;i++){
  if(schedule[i])schedule[i](g);
  g.tick();events.push(...g.events);
 }
 return events;
}
const hit=(k,i=0)=>g=>g.input(i,k);
{
 const g=setup();const list=play(g,65,{0:hit('light'),12:hit('light'),29:hit('light')});
 assert.deepEqual(list.map(e=>e.damage),[9,10,13]);
 assert.equal(g.p[0].combo,3);
}
{
 const g=setup();assert.deepEqual(play(g,60,{0:hit('light'),12:hit('heavy')}).map(e=>e.damage),[9,22]);
}
{
 const g=setup(4);assert.equal(play(g,65,{0:hit('light'),9:hit('light')}).length,0);
 assert.equal(g.p[0].state,'idle');assert.equal(g.p[1].hp,100);
}
{
 const g=setup();g.input(1,'heavy');const list=play(g,45,{1:hit('light')});
 assert.equal(list[0].type,'打断');assert.equal(g.p[0].hp,100);
}
{
 const g=setup();g.input(1,'light');const events=play(g,25,{0:hit('light')});
 // Mirrored lateral cuts land on opposite flanks before the blades meet.
 assert.deepEqual(events.map(e=>e.type),['互击','互击']);assert.equal(g.p[0].hp+g.p[1].hp,182);
}
{
 const g=setup();g.p[1].guard=true;
 assert.equal(play(g,30,{0:hit('light')})[0].type,'格挡');
 assert.equal(g.p[1].hp,100);
}
{
 const g=setup();g.p[1].qi=10;g.p[1].guard=true;
 assert.equal(play(g,30,{0:hit('light')})[0].type,'破防');
}
{
 const g=setup();const events=play(g,24,{0:hit('light'),9:g=>g.p[1].guard=true});
 assert.equal(events[0].type,'弹反');assert.equal(g.p[0].state,'recoil');
}
{
 const g=setup();assert.equal(play(g,28,{0:hit('light'),6:hit('evade',1)}).length,0);
}
{
 const g=setup();play(g,9,{0:hit('heavy'),7:hit('evade')});
 assert.equal(g.p[0].state,'evade');
}
{
 const g=setup();g.p[1].hp=5;play(g,90,{0:hit('light')});
 assert(g.over);assert.equal(g.p[1].state,'ko');assert.equal(g.p[0].state,'idle');
}
{
 const g=setup();
 for(let i=0;i<2400&&!g.over;i++){opponent(g,'duel');g.tick()}
 assert(g.over);assert.equal(g.p[0].hp,0);
}
{
 const g=setup(2);
 g.pose=f=>[[f.x,1.1,0],[f.x+f.dir*1.15,1.3,0]];
 const events=play(g,25,{0:hit('light'),1:hit('light',1)});
 assert.equal(events[0].type,'交锋');assert.equal(g.p[0].hp+g.p[1].hp,200);
}
console.log('13 combat scenarios passed');
