import assert from 'node:assert/strict';
import {volley,cinema,artPose} from '../webstudio/techniques.mjs';
const dist=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i]));
const f={x:-1.55,dir:1,state:'myriad',t:0};
const target={x:1.55,dir:-1,state:'idle',t:0};
for(let i=0;i<24;i++){
 let prev=volley(f,i),moving=0,launch=26+Math.floor(i/6)*7;
 for(let t=1;t<=launch+26;t++){
  const now=volley({...f,t},i);
  assert.ok(Math.abs(dist(...now)-.72)<1e-8);
  const speed=dist(prev[0],now[0]);
  assert.ok(speed<.42,'trajectory must be continuous');
  if(t<=launch&&speed>.002)moving++;
  prev=now;
 }
 assert.ok(moving>=launch-1,'hover must stay in motion');
}
let prev=cinema([f,target],1.7);
for(let t=1;t<=86;t++){
 const shot=cinema([{...f,t},target],1.7);
 assert.ok(dist(prev.position,shot.position)<.7,'camera motion must be continuous');
 assert.ok(shot.rate>=.59&&shot.rate<=1);
 assert.ok(shot.position[2]>0);
 prev=shot;
}
const normal=cinema([{...f,t:20},target],1.7,false);
assert.equal(normal.rate,1);
assert.equal(normal.position[0],0);
let old=artPose(f,{side:0});
for(let t=1;t<=86;t++){
 const p=artPose({...f,t},{side:0});
 assert.ok(Math.hypot(p.x-old.x,p.y-old.y,p.z-old.z)<.14,'hand path continuity');
 old=p;
}
console.log('24 continuous trajectories, camera cues and cast gesture passed');
