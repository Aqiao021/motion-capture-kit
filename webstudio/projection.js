// Refine projected directions without inferring depth from image coordinates.
import {refine} from './drape.js';
import {Vector3 as V,Quaternion as Q} from 'three';

const position=b=>b.getWorldPosition(new V());
const orientation=b=>b.getWorldQuaternion(new Q());
const zAxis=new V(0,0,1);
const dotAngle=(a,b)=>Math.atan2(a.x*b.y-a.y*b.x,a.x*b.x+a.y*b.y);
const chains=[
  ['Arm','ForeArm',11,'上臂'],['ForeArm','Hand',13,'前臂'],
  ['UpLeg','Leg',23,'大腿'],['Leg','Foot',25,'小腿']
];
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const sideName=['左','右'];
const rad=180/Math.PI;

function screen(p,index,aspect){
  const a=p?.[index],b=p?.[index+2];
  if(!a||!b||[...a,...b].some(x=>!Number.isFinite(x)||x<0||x>1))return null;
  const d=new V((b[0]-a[0])*aspect,a[1]-b[1],0);
  return d.length()>.015?d:null;
}
function valid(d){
  return Math.hypot(d.x,d.y)>.16*d.length();
}
function apply(b,delta,base){
  const q=new Q().setFromAxisAngle(zAxis,delta).multiply(base);
  b.quaternion.copy(orientation(b.parent).invert().multiply(q));
}

// The admissible knee positions form a circle about hip-to-ankle.
// Search it locally; the ankle stays fixed and the knee cannot flip.
function bend(top,mid,end,first,second,limit=22,penalty=.09){
  const a=position(top),k=position(mid),b=position(end);
  const axis=b.clone().sub(a).normalize();
  const initial=k.clone().sub(a);
  if(!first||!second||axis.lengthSq()<.5||initial.clone().cross(axis).length()<.015)return;
  const foot=orientation(end);
  const v=new V(),w=new V();
  let best=Infinity,turn=0;
  for(let i=-limit;i<=limit;i++){
    const angle=i/rad;
    v.copy(initial).applyAxisAngle(axis,angle);
    w.copy(b).sub(a).sub(v);
    if(!valid(v)||!valid(w))continue;
    const cost=dotAngle(v,first)**2+dotAngle(w,second)**2+penalty*angle**2;
    if(cost<best){best=cost;turn=angle}
  }
  const q=new Q().setFromAxisAngle(axis,turn);
  top.quaternion.copy(orientation(top.parent).invert().multiply(q).multiply(orientation(top)));
  end.quaternion.copy(orientation(end.parent).invert().multiply(foot));
}

// Only bridge short occlusions between compatible observations. Never
// use synthesized samples to infer hand contact or score the result.
export function bridge(ts,raw){
  const out=raw.map(row=>row.map(side=>side.slice()));
  for(let s=0;s<2;s++)for(let k=0;k<chains.length;k++){
    let a=-1;
    for(let b=0;b<ts.length;b++){
      const right=raw[b][s][k];
      if(!right)continue;
      if(a>=0&&b>a+1&&ts[b]-ts[a]<=.18){
        const left=raw[a][s][k];
        if(Math.abs(dotAngle(left,right))<1.1){
          for(let j=a+1;j<b;j++)out[j][s][k]=left.clone().lerp(right,(ts[j]-ts[a])/(ts[b]-ts[a]));
        }
      }
      a=b;
    }
  }
  return out;
}

function proximity(points,aspect){
  const gap=i=>{
    const pair=points.slice(i,i+2);
    if(pair.length!==2||pair.flat().some(x=>!Number.isFinite(x)||x<0||x>1))return Infinity;
    return Math.hypot((pair[0][0]-pair[1][0])*aspect,pair[0][1]-pair[1][1]);
  };
  const width=gap(11);
  if(!Number.isFinite(width)||width<.045)return 0;
  const t=clamp(Math.min((.77-gap(15)/width)/.31,(.48-gap(19)/width)/.25),0,1);
  return t*t*(3-2*t);
}

export function projection(take,aspect,enabled,pinned,join=false){
  const frames=take.times.map((time,i)=>[0,1].map(side=>
    chains.map(([, ,index])=>screen(take.points[i],index+side,aspect))));
  const targets=bridge(take.times,frames);
  const scores=take.points.map(p=>proximity(p,aspect));
  const weights=scores.map((v,i)=>v*Math.min(1,3*Math.max(
    take.times[i]-take.times[i-1]<=.26?scores[i-1]:0,
    take.times[i+1]-take.times[i]<=.26?scores[i+1]:0)));
  const errors=[],state={};
  let joined=0;
  let cursor=0;
  function solve(map,i){
    const time=i/take.report.fps,ts=take.times;
    while(cursor+1<ts.length&&ts[cursor+1]<=time+1e-7)cursor++;
    const j=Math.min(ts.length-1,cursor+1),gap=ts[j]-ts[cursor];
    const u=gap?clamp((time-ts[cursor])/gap,0,1):0;
    const aims=[];
    for(const [s,side] of ['Left','Right'].entries()){
      const directions=targets[cursor][s].map((a,k)=>{
        const b=targets[j][s][k];
        if(!a||!b||gap>.26||Math.abs(dotAngle(a,b))>2.3)return null;
        return a.clone().lerp(b,u);
      });
      aims.push(directions);
      if(enabled){
        for(const start of pinned?[0]:[0,2]){
          const pair=chains.slice(start,start+2).map(([from,to],n)=>{
            const bone=map[side+from],v=position(map[side+to]).sub(position(bone));
            const desired=directions[start+n];
            const amount=desired&&valid(v)?clamp(dotAngle(v,desired),-.46,.46)*.91:0;
            return {bone,amount,q:orientation(bone)};
          });
          for(const {bone,amount,q} of pair)apply(bone,amount,q);
        }
        if(pinned)bend(map[side+'UpLeg'],map[side+'Leg'],map[side+'Foot'],directions[2],directions[3]);
      }
    }
    const blend=gap<=.26?weights[cursor]*(1-u)+weights[j]*u:0;
    if(join&&blend>0){
      const l=position(map.LeftHand),r=position(map.RightHand);
      const width=position(map.LeftArm).distanceTo(position(map.RightArm));
      const distance=l.distanceTo(r);
      // Avoid collapsing wrists when the hands only overlap in projection.
      if(distance>.29*width&&distance<1.35*width&&Math.abs(l.z-r.z)<width*.8){
        const w=blend*Math.min(.5*(1-.29*width/distance),.34*width/distance);
        refine(map,'Left',state,l.clone().lerp(r,w));
        refine(map,'Right',state,r.clone().lerp(l,w));
        if(enabled)for(const [s,side] of ['Left','Right'].entries()){
          bend(map[side+'Arm'],map[side+'ForeArm'],map[side+'Hand'],aims[s][0],aims[s][1],Math.round(24*blend),.018);
        }
        joined++;
      }
    }
    for(const [s,side] of ['Left','Right'].entries()){
      // Compare at the original decoded timestamps only, not at synthetic frames.
      for(const index of new Set([cursor,j])){
        if(Math.round(ts[index]*take.report.fps)!==i)continue;
        for(const [k,[from,to,,name]] of chains.entries()){
          const reference=frames[index][s][k];
          const v=position(map[side+to]).sub(position(map[side+from]));
          if(reference&&valid(v))errors.push({time:ts[index],joint:sideName[s]+name,error:Math.abs(dotAngle(v,reference))*rad});
        }
      }
    }
  }
  function report(){
    if(!errors.length)return null;
    errors.sort((a,b)=>a.error-b.error);
    return {joined,count:errors.length,median:errors[Math.floor(errors.length*.5)].error,
      p90:errors[Math.floor(errors.length*.9)].error,worst:errors.at(-1)};
  }
  return {solve,report};
}
