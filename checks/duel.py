"""Choreographed, synchronized two-person sparring. +Z forward for each actor."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fingers import EXTENDED
from grip import fist
from exchange import simulate
from skeleton import swing, write_bvh, forward

FPS = 30
N = 169
T = np.arange(N)
KEYS = list(EXTENDED)
# Zero-based attempts. 0 and 1 identify the attacker. A guard stops the jab.
CUES = [(23,0,'Left',True),(37,0,'Right',False),(76,1,'Right',False),
        (111,0,'Left',False),(124,0,'Right',False)]
DISTANCE = 1.205
# Per-strike root travel corrections for the pleated rig, in source metres.
REACH = [.012,-.060,-.019,-.018,.016]


def ramp(start,end):
    x = np.clip((T-start)/(end-start),0,1)
    return x*x*(3-2*x)


def window(f,load,hold,recover):
    return ramp(f-load,f)-ramp(f+hold,f+hold+recover)


def response(events, actor):
    return np.asarray(simulate(events,N,FPS))[:,actor]


def pose(actor,events,adjust=None):
    q = {}
    def turn(y,x,z):
        return R.from_euler('YXZ',np.column_stack(np.broadcast_arrays(y,x,z)),degrees=True)
    push = response(events,actor)
    steps = [(24, .19),(80,-.19),(108,.19),(122,.16)] if actor==0 else [
        (40,-.19),(72,.19),(115,-.115),(129,-.16)]
    base = np.zeros(N)
    for f,dist in steps:
        base += dist*ramp(f-4,f+10)
    z = base-push*.46
    x = .027*np.sin(T*.173)
    h = .838+.009*np.cos(T*.24)-.29*push
    yaw = -8+4*np.cos(T*.16)
    twist = -18+6*np.cos(T*.16)
    lean = 7-163*push
    roll = 2*np.sin(T*.18)
    fire = dict(Left=np.zeros(N),Right=np.zeros(N))
    block = np.zeros(N)
    opened = np.zeros(N)
    for i,(f,a,side,guard) in enumerate(CUES):
        sign = 1 if side=='Left' else -1
        if actor==a:
            load = window(f-7,6,0,6)
            drive = window(f-1,8,2,8)
            punch = window(f,5,0,6)
            fire[side] += punch
            yaw += sign*(9*load-14*drive)
            twist += sign*(16*load-(30 if f==124 else 34)*window(f,7,1,8))
            lean += 6*drive+3*load
            roll += sign*(4*drive-3*load)
            x += sign*.039*drive
            h -= .049*load+.024*drive
            z += (.142 if guard else .165)*drive-.035*load
            if adjust is not None:
                z += adjust[i]*window(f,6,1,6)
        elif guard:
            block += window(f-1,7,1,6)
        else:
            opened += window(f,9,2,8)
            roll -= sign*window(f+5,5,0,10)*11
            twist += sign*window(f+5,5,1,10)*22
    root = np.column_stack((x,h,z))
    hip = turn(yaw,.15*lean,.18*roll)
    mid = turn(.56*yaw+.44*twist,.55*lean,.51*roll)
    torso = turn(twist,lean,roll)
    neck = turn(.42*twist,.64*lean,.48*roll)
    q['Hips'],q['Spine'],q['Chest'] = hip,hip.inv()*mid,mid.inv()*torso
    q['Neck'] = torso.inv()*neck
    q['Head'] = neck.inv()*turn(.08*twist,5+.30*lean-69*np.r_[0,0,push[:-2]],.16*roll)
    contacts = []
    for side,s in [('Left',1),('Right',-1)]:
        punch = fire[side]
        shield = block if s<0 else block*0
        reach = np.clip(punch+shield,0,1)
        sh = turn(-s*reach*12,0,s*reach*6)
        q[side+'Shoulder'] = sh
        def mix(rest,attack,defend):
            v = np.tile(np.array(rest,dtype=float),(N,1))
            v[:,0] += .35*opened
            v[:,2] -= .12*opened
            v += (attack-v)*punch[:,None]
            v += (defend-v)*shield[:,None]
            v[:,0] *= s
            return v
        upper = mix([.47,-.78,.53],[.02,-.13,1.],[.04,-.76,.68])
        lower = mix([-.32,.72,.77],[-.14,-.045,1.],[-.64,.86,.60])
        axis = [s,0,0]
        arm = swing(axis,(torso*sh).inv().apply(upper))
        q[side+'Arm'] = arm
        q[side+'ForeArm'] = swing(axis,(torso*sh*arm).inv().apply(lower))
        q[side+'Hand'] = R.from_euler('X',(-s*reach*14)[:,None],degrees=True)
        q.update(fist(side,.86+.14*np.maximum(reach,np.roll(reach,-2))))

        ankle = np.tile([s*.145,.06,s*.133],(N,1))
        start = 0
        for f,dist in steps:
            early = (s*dist>0)
            first = f+(-6 if dist>0 else -2)+(0 if early else 7)
            last = first+7
            if first>start:
                contacts.append(dict(side=side,first=start+1,last=first+1))
            step = ramp(first,last)
            ankle[:,2] += dist*step
            ankle[:,1] += .072*np.sin(np.pi*step)
            start = last
        contacts.append(dict(side=side,first=start+1,last=N))
        ray = ankle-root-hip.apply([s*.095,0,0])
        distance = np.linalg.norm(ray,axis=1,keepdims=True)
        direction = ray/distance
        bend = np.column_stack((T*0,direction[:,2],-direction[:,1]))
        bend /= np.linalg.norm(bend,axis=1,keepdims=True)
        half = np.minimum(distance*.5,.4298)
        offset = bend*np.sqrt(.43**2-half**2)
        down = [0,-1,0]
        thigh = swing(down,hip.inv().apply(direction*half+offset))
        shin = swing(down,thigh.inv().apply(hip.inv().apply(direction*half-offset)))
        q[side+'UpLeg'],q[side+'Leg'] = thigh,shin
        q[side+'Foot'] = (hip*thigh*shin).inv()
        q[side+'ToeBase'] = R.identity(N)
    return root,q,contacts


def plan(adjust=REACH):
    source = [pose(i,[],adjust) for i in range(2)]
    tracks = [forward(root,q,EXTENDED) for root,q,_ in source]
    events = []
    for f,a,side,guard in CUES:
        glove = tracks[a][side+'HandMiddle1']
        closing = np.diff(glove[f-4:f+1,2])*FPS
        speed = float(np.clip(closing.max(),0,6))
        events.append(dict(frame=f+1,attacker=a,side=side,guard=guard,speed=round(speed,4)))
    return events,[pose(i,events,adjust) for i in range(2)]


if __name__=='__main__':
    folder = Path(sys.argv[1])
    adjust = json.loads(sys.argv[2]) if len(sys.argv)>2 else REACH
    events,pair = plan(adjust)
    folder.mkdir(parents=True,exist_ok=False)
    for name,(root,q,contacts) in zip('AB',pair):
        dest = folder/name
        dest.mkdir()
        angles = np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in KEYS],axis=1)
        write_bvh(dest/'motion.bvh',root,angles,FPS,EXTENDED)
        settings = dict(dynamic=True,combat=True,foot_lock=True,contacts=contacts)
        (dest/'quality.json').write_text(json.dumps(settings,indent=2))
    (folder/'duel.json').write_text(json.dumps(dict(attempts=events,spacing=DISTANCE),indent=2))
