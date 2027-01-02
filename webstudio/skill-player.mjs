// Engine-independent, one instance per playback. Times in seconds, positions in metres.
export function skillPlayer(manifest,id,skill,tracks) {
  const clip=manifest.clips.find(c=>c.id===id);
  if(!clip||!clip.skill||skill.version!==1)throw Error('Unknown skill or schema');
  const fps=manifest.fps, last=clip.frames-1;
  for(const {role} of clip.actors){
    if(tracks[role]?.root?.length!==clip.frames||tracks[role]?.rotation?.length!==clip.frames)
      throw Error('Missing motion for '+role);
  }
  const marks=clip.events.map(([frame,label])=>({frame,type:'cue',label}));
  for(const {first,last,kind} of skill.windows){
    marks.push({frame:first,type:'begin',kind},{frame:last+1,type:'end',kind});
  }
  marks.push({frame:skill.cancelFrom,type:'cancelable'});
  marks.sort((a,b)=>a.frame-b.frame);
  let previous=-1;
  function sample(seconds,seek=false){
    if(!Number.isFinite(seconds))throw Error('Invalid playback time');
    const tick=Math.min(last,Math.max(0,seconds*fps));
    const i=Math.floor(tick+1e-8),j=Math.min(i+1,last),u=Math.max(0,tick-i);
    const mix=(a,b)=>a.map((v,k)=>v+(b[k]-v)*u);
    const quat=(a,b)=>{
      const sign=a.reduce((n,x,k)=>n+x*b[k],0)<0?-1:1;
      const q=mix(a,b.map(x=>sign*x)),length=Math.hypot(...q);
      return q.map(x=>x/length);
    };
    const axis=a=>a&&a[i].map((p,k)=>mix(p,a[j][k]));
    const actors={};
    for(const {role} of clip.actors){
      const a=tracks[role];
      actors[role]={root:mix(a.root[i],a.root[j]),
        rotation:a.rotation[i].map((q,k)=>quat(q,a.rotation[j][k])),weapon:axis(a.weapon)};
    }
    const events=seek||i<previous?[]:marks.filter(e=>e.frame>previous&&e.frame<=i);
    previous=i;
    const live=x=>i>=x.first&&i<=x.last;
    const blades=skill.blades.flatMap((b,index)=>live(b)?[{index,points:axis(b.points)}]:[]);
    const shield=skill.shield;
    return {frame:i,actors,events,blades,active:skill.windows.filter(live),
      cancelable:i>=skill.cancelFrom,finished:tick>=last,
      contact:skill.contact&&live(skill.contact)?skill.contact:null,
      sheath:axis(skill.sheath),mount:skill.mount,
      echoes:(skill.echoes||[]).filter(e=>e.frame+2<=i&&i<=e.until),
      shield:shield&&{center:mix(shield.center[i],shield.center[j]),
        radius:shield.radius[i]*(1-u)+shield.radius[j]*u}};
  }
  return {sample,reset(){previous=-1},duration:last/fps};
}
