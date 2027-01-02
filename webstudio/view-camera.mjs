// Independent free camera for inspecting live and catalog animations.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
export const viewKeys=new Set(['w','a','s','d','q','e','arrowup','arrowdown','arrowleft','arrowright','shift']);
export function makeView(position,target){
 const d=position.map((v,i)=>v-target[i]),dist=Math.max(.4,Math.hypot(...d));
 return {target:target.slice(),yaw:Math.atan2(d[0],d[2]),pitch:Math.asin(clamp(d[1]/dist,-1,1)),dist};
}
export function viewPosition(v){
 const r=v.dist*Math.cos(v.pitch);
 return [v.target[0]+r*Math.sin(v.yaw),v.target[1]+v.dist*Math.sin(v.pitch),v.target[2]+r*Math.cos(v.yaw)];
}
export function rotateView(v,dx,dy){
 v.yaw-=dx*.006;v.pitch=clamp(v.pitch+dy*.006,-1.35,1.45);
}
export function panView(v,dx,dy){
 const s=v.dist*.0018,x=Math.cos(v.yaw),z=-Math.sin(v.yaw);
 v.target[0]-=dx*s*x;v.target[2]-=dx*s*z;v.target[1]+=dy*s;
}
export function zoomView(v,delta){
 v.dist=clamp(v.dist*Math.exp(delta*.0011),.65,32);
}
export function walkView(v,keys,dt){
 const forward=Number(keys.has('w')||keys.has('arrowup'))-Number(keys.has('s')||keys.has('arrowdown'));
 const right=Number(keys.has('d')||keys.has('arrowright'))-Number(keys.has('a')||keys.has('arrowleft'));
 const up=Number(keys.has('e'))-Number(keys.has('q'));
 const speed=(keys.has('shift')?5:2.1)*dt/Math.max(1,Math.hypot(forward,right,up));
 v.target[0]+=speed*(-Math.sin(v.yaw)*forward+Math.cos(v.yaw)*right);
 v.target[2]+=speed*(-Math.cos(v.yaw)*forward-Math.sin(v.yaw)*right);
 v.target[1]+=speed*up;
}
