// Run from the unpacked catalog with node verify-skills.mjs.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {skillPlayer} from './skill-player.mjs';
const read=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),'utf8'));
const manifest=read('manifest.json');
const skills=manifest.clips.filter(c=>c.skill);
assert.equal(skills.length,6);
for(const clip of skills){
  const tracks=Object.fromEntries(clip.actors.map(a=>[a.role,read(a.track)]));
  const skill=read(clip.skill),player=skillPlayer(manifest,clip.id,skill,tracks);
  const seen=[];
  for(let f=0;f<clip.frames;f+=11){
    const data=player.sample((f+.5)/manifest.fps);
    seen.push(...data.events);
    for(const a of Object.values(data.actors))
      for(const q of a.rotation)assert(Math.abs(Math.hypot(...q)-1)<1e-6);
  }
  seen.push(...player.sample(player.duration).events);
  assert.equal(seen.filter(e=>e.type==='cue').length,clip.events.length);
  for(const kind of ['begin','end'])assert.equal(seen.filter(e=>e.type===kind).length,skill.windows.length);
  assert.equal(seen.filter(e=>e.type==='cancelable').length,1);
  player.reset();
  assert.equal(player.sample(player.duration,true).events.length,0);
  const at=f=>player.sample(f/manifest.fps,true);
  if(clip.id==='myriad')assert.equal(at(48).blades.length,24);
  if(clip.id==='catch'){assert(at(26).contact);assert(!at(51).contact)}
  if(clip.id==='ward')assert.equal(at(42).shield.radius,1.04);
  if(clip.id==='ride')assert(at(35).mount);
  if(clip.id==='echo')assert.equal(at(29).echoes.length,2);
  if(clip.id==='draw')assert(at(21).sheath);
  console.log(clip.id,seen.length,'events verified');
}
