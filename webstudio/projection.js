// Refine projected directions without inferring depth from image coordinates.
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
function bend(top,mid,end,first,second){
  const a=position(top),k=position(mid),b=position(end);
  const axis=b.clone().sub(a).normalize();
  const initial=k.clone().sub(a);
  if(!first||!second||axis.lengthSq()<.5||initial.clone().cross(axis).length()<.015)return;
  const foot=orientation(end);
  const v=new V(),w=new V();
  let best=Infinity,turn=0;
  for(let i=-22;i<=22;i++){
    const angle=i/rad;
    v.copy(initial).applyAxisAngle(axis,angle);
    w.copy(b).sub(a).sub(v);
    if(!valid(v)||!valid(w))continue;
    const cost=dotAngle(v,first)**2+dotAngle(w,second)**2+.09*angle**2;
    if(cost<best){best=cost;turn=angle}
  }
  const q=new Q().setFromAxisAngle(axis,turn);
  top.quaternion.copy(orientation(top.parent).invert().multiply(q).multiply(orientation(top)));
  end.quaternion.copy(orientation(end.parent).invert().multiply(foot));
}

export function projection(take,aspect,enabled,pinned){
  const frames=take.times.map((time,i)=>[0,1].map(side=>
    chains.map(([, ,index])=>screen(take.points[i],index+side,aspect))));
  const errors=[];
  let cursor=0;
  function solve(map,i){
    const time=i/take.report.fps,ts=take.times;
    while(cursor+1<ts.length&&ts[cursor+1]<=time+1e-7)cursor++;
    const j=Math.min(ts.length-1,cursor+1),gap=ts[j]-ts[cursor];
    const u=gap?clamp((time-ts[cursor])/gap,0,1):0;
    for(const [s,side] of ['Left','Right'].entries()){
      const directions=frames[cursor][s].map((a,k)=>{
        const b=frames[j][s][k];
        if(!a||!b||gap>.26||Math.abs(dotAngle(a,b))>2.3)return null;
        return a.clone().lerp(b,u);
      });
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
    return {count:errors.length,median:errors[Math.floor(errors.length*.5)].error,
      p90:errors[Math.floor(errors.length*.9)].error,worst:errors.at(-1)};
  }
  return {solve,report};
}
