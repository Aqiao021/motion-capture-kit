"""Two-round tug and counter. Source frame numbers are zero-based, SI units."""
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks.stunt import pose, hinge, FPS
from fingers import EXTENDED
from grip import fist
from reaction import Recoil
from skeleton import forward, swing, write_bvh

T = np.arange(282)
SIDES = [('Left',1),('Right',-1)]


def ease(x):
    u = np.clip(x,0,1)
    return u*u*(3-2*u)


def mix(a,b,w):
    return a*(1-w[:,None])+b*w[:,None]


def blend(a,b,w):
    return a*R.from_rotvec((a.inv()*b).as_rotvec()*w[:,None])


def base_track(actor):
    first,a,_ = pose('sweep',actor)
    second,b,_ = pose('sweep',not actor)
    u = ease(np.arange(1,23)/23)
    mid = mix(first[-1:],second[:1],u)
    mid[:,1] -= .065*np.sin(np.pi*u)
    root = np.vstack([first,mid,second])
    q = {k:R.concatenate([a[k],blend(a[k][-1],b[k][0],u),b[k]]) for k in a}
    feet = {side:q['Hips']*q[side+'UpLeg']*q[side+'Leg']*q[side+'Foot'] for side,s in SIDES}
    original = forward(root,q,EXTENDED)
    # Angular velocity impulses propagate from the pelvis through the torso.
    for j,k in enumerate(('Hips','Spine','Chest','Neck')):
        spring = Recoil(16+2*j)
        pulses = {}
        for start,defending in [(0,actor),(152,not actor)]:
            pulses[start+22+j] = (1.1,-1.3,1.)
            pulses[start+43+j] = (-1.6 if defending else 1.4,1.7,-.9)
            if defending:
                pulses[start+60+j] = (0.,-.9,0.)
        q[k] = R.concatenate([spring.step(r,1/FPS,pulses.get(i,(0,0,0)),.44)
                              for i,r in enumerate(q[k])])
    return root,q,original,feet


def stage():
    # A common transverse staff. The second exchange reverses travel and ownership.
    tracks = [base_track(i) for i in (0,1)]
    points = [forward(r,q,EXTENDED) for r,q,_,_ in tracks]
    staff = np.zeros((len(T),3))
    for start,attacker in [(0,0),(152,1)]:
        sl = slice(start,start+130)
        def pair(i):
            return (points[i]['LeftHand'][sl]+points[i]['RightHand'][sl])/2
        a,b = pair(attacker),pair(1-attacker)
        a[:,2] += .054
        b[:,2] = -b[:,2]-.054
        t = np.arange(130)
        w = .5*(ease((t-10)/9)+ease((t-38)/9))
        grip = mix(b,a,w)
        grip[:,1] -= .030
        grip[:,2] *= (-1)**attacker
        staff[sl] = grip
    staff[130:152] = mix(staff[129:130],staff[152:153],ease((T[130:152]-129)/23))
    staff[130:152,1] -= .12*np.sin(np.pi*(T[130:152]-129)/23)**2
    staff[:,0] = 0
    return tracks,staff


def solve(actor,root,q,original,feet,staff):
    n = len(root)
    t = T-152*actor
    f = T-152*(1-actor)
    bind = ease((t-9)/10)*(1-ease((f-45)/10)) if not actor else np.maximum(
        1-ease((f-45)/10),ease((t-9)/10))
    close = np.maximum(1-ease((f-42)/5),ease((t-16)/6)) if actor else ease((t-16)/6)*(1-ease((f-42)/5))
    down = ease((f-52)/10)-ease((f-89)/16)
    p = forward(root,q,EXTENDED)
    hip = q['Hips']
    chest = hip*q['Spine']*q['Chest']
    for side,s in SIDES:
        top = root+hip.apply([s*.095,0,0])
        ankle = original[side+'Foot'].copy()
        step = np.clip((T-129-(0 if s==1 else 11))/11,0,1)
        ankle[130:152] = mix(ankle[129:130],ankle[152:153],ease(step[130:152]))
        ankle[130:152,1] += .115*np.sin(np.pi*step[130:152])**2
        start = 152*actor
        sweep = ease((T-start-34)/9)-ease((T-start-55)/10)
        if s<0:
            ankle[:,0] -= .012*sweep
        pole = np.column_stack((0*T+s*.11-(.80*sweep if s<0 else 0),ankle[:,2]-top[:,2],top[:,1]-ankle[:,1]))
        knee,end = hinge(top,ankle,pole,.43,.43)
        foot = feet[side]
        q[side+'UpLeg'] = swing([0,-1,0],hip.inv().apply(knee-top))
        thigh = hip*q[side+'UpLeg']
        q[side+'Leg'] = swing([0,-1,0],thigh.inv().apply(end-knee))
        foot[130:152] = R.identity(22)
        q[side+'Foot'] = (thigh*q[side+'Leg']).inv()*foot

        shoulder = p[side+'Arm']
        target = staff*[1,1,(-1)**actor]+[s*(.102 if actor else .275),.030,-.054]
        hand = mix(p[side+'Hand'],target,bind)
        hand[:,1] += .11*np.sin(bind*np.pi)
        hand[:,2] -= .065*np.sin(bind*np.pi)
        hand[:,0] += s*.194*(ease((f-87)/12)-ease((f-105)/11))
        hand[:,1] -= .038*down+.012*(ease((f-64)/3)-ease((f-86)/4))
        hand[:,0] += s*.115*(ease((f-51)/6)-ease((f-62)/4))
        pole = np.column_stack((s*(.68+.5*down),-1+2*down,-.55+down-.83*bind))
        elbow,wrist = hinge(shoulder,hand,pole,.29,.25)
        axis = [s,0,0]
        q[side+'Arm'] = swing(axis,chest.inv().apply(elbow-shoulder))
        upper = chest*q[side+'Arm']
        q[side+'ForeArm'] = swing(axis,upper.inv().apply(wrist-elbow))
        fore = upper*q[side+'ForeArm']
        grip = R.from_euler('Y',-s*90,degrees=True)
        palm = R.from_euler('Y',-s*12,degrees=True)
        absolute = blend(blend(fore,grip,bind),palm,down)
        q[side+'Hand'] = fore.inv()*absolute
        pressure = .12+.75*(1-ease((t-3)/8))*(1-ease((f-46)/9))
        pressure = np.maximum(pressure*(1-bind),close*.75)
        pressure *= 1-down
        fingers = fist(side,pressure)
        for key,rotation in fist(side,pressure*.82).items():
            if 'Pinky' in key:
                fingers[key] = rotation
        # Oppose the thumb behind the shaft, folding its tip below the grip.
        prev = R.identity(n)
        for j,(x,y,z) in enumerate([(-.14,-.86,.48),(.28,-.94,.12),(.51,-.86,-.10)],1):
            aim = swing(axis,np.tile([s*x,y,z],(n,1)))
            k = side+'HandThumb'+str(j)
            fingers[k] = blend(fingers[k],prev.inv()*aim,bind)
            prev = aim
        q.update(fingers)
    if actor:
        root[:,[0,2]] *= -1
        q['Hips'] = R.from_euler('Y',180,degrees=True)*q['Hips']
    return root,q

def stream(anchor,sign,length,count,centers,radii,wind,turn=None):
    """Verlet integration with length, outside-plane and floor constraints."""
    nodes = anchor[0]+np.arange(count+1)[:,None]*[sign*.55*length,-.82*length,np.sign(wind[2])*.15*length]
    old = nodes.copy()
    frames = []
    for tick in range(-18,len(anchor)):
        i = max(0,tick)
        a = anchor[i]
        for sub in range(4):
            pin = a if not i else anchor[i-1]+(a-anchor[i-1])*(sub+1)/4
            prev = nodes.copy()
            nodes += .916*(nodes-old)+wind/(4*FPS)**2
            old = prev
            nodes[0] = pin
            for j in range(1,count+1):
                v = nodes[j]-nodes[j-1]
                if j>1:
                    v = .58*v+.42*(nodes[j-1]-nodes[j-2])
                if turn is None:
                    v[0] = sign*max(v[0]*sign,(pin[0]-nodes[j-1,0])*sign)
                else:
                    # The outside half-space rotates with the belt or the head.
                    outward = turn[i]
                    v += outward*max(0.,np.dot(pin-nodes[j-1]-v,outward))
                v[1] = max(v[1],.025-nodes[j-1,1])
                if nodes[j-1,1] < .025+length:
                    v[0] += sign*.014
                for _ in range(3):
                    v *= length/max(1e-9,np.linalg.norm(v))
                    delta = nodes[j-1]+v-centers[i]
                    depth = radii-np.linalg.norm(delta,axis=1)
                    idx = np.argmax(depth)
                    if depth[idx]<=0:
                        break
                    v += delta[idx]*(depth[idx]+.002)/max(.0001,radii[idx]-depth[idx])
                v = length*v/max(1e-9,np.linalg.norm(v))
                # Limit the angular velocity per substep before ground projection.
                prior = prev[j]-prev[j-1]
                prior *= length/max(np.linalg.norm(prior),1e-8)
                step = v-prior
                v = prior+step*min(1.,(.152 if turn is None else .225)*length/max(np.linalg.norm(step),1e-8))
                v *= length/np.linalg.norm(v)
                if nodes[j-1,1]+v[1]<.046:
                    v[1] = .046-nodes[j-1,1]
                    horizontal = np.hypot(v[0],v[2])
                    v[[0,2]] *= np.sqrt(max(0,length**2-v[1]**2))/max(1e-8,horizontal)
                nodes[j] = nodes[j-1]+v
        if tick>=0:
            frames.append(nodes.copy())
    return np.array(frames)


def accessories(root,q,actor,turning=False):
    rig = dict(EXTENDED)
    rig['Head'] = rig['Head'][:2]
    p = forward(root,q,EXTENDED)
    head = q['Hips']*q['Spine']*q['Chest']*q['Neck']*q['Head']
    for name,parent,rot,offset,step,count in [
        ('SashL','Hips',q['Hips'],(.168,.075,-.076),.055,6),
        ('SashR','Hips',q['Hips'],(-.168,.075,-.076),.055,6),
        ('Plume','Head',head,(.03,.15,-.105),.054,6)]:
        anchor = p[parent]+rot.apply(offset)
        sign = np.sign(offset[0])*(-1)**actor
        side = 'Left' if offset[0]>0 else 'Right'
        centers,radii = [],[]
        def capsule(a,b,r):
            for u in np.linspace(0,1,7):
                centers.append(p[a]*(1-u)+p[b]*u)
                radii.append(r)
        if name=='Plume':
            wind = np.array([0,-9.81,-5*(-1)**actor])
            capsule('Chest','Neck',.159)
            capsule('Neck','Head',.146)
            for limb,_ in SIDES:
                capsule(limb+'Arm',limb+'ForeArm',.128)
        else:
            wind = np.array([sign*1.7,-9.81,-2*(-1)**actor])
            capsule(side+'UpLeg',side+'Leg',.129)
            capsule(side+'Leg',side+'Foot',.133)
            capsule(side+'Arm',side+'ForeArm',.124)
            capsule(side+'ForeArm',side+'Hand',.124)
            capsule('Spine','Chest',.202)
        turn = None
        if turning:
            turn = rot.apply([0,0,-1] if name=='Plume' else [np.sign(offset[0]),0,0])
            radii = np.array(radii)+(.018 if name=='Plume' else .012)
        chain = stream(anchor,sign,step,count,np.stack(centers,1),np.array(radii),wind,turn)
        for j in range(count):
            key = name+str(j)
            rig[key] = (parent,offset)
            if j==count-1:
                rig[key] += ((0,-step,0),)
            direction = chain[:,j+1]-chain[:,j]
            # Transport the previous basis instead of resetting twist near +Y.
            d = direction/step
            cross = np.cross(d[:-1],d[1:])
            scalar = 1+np.sum(d[:-1]*d[1:],axis=1)
            turns = R.from_quat(np.column_stack((cross,scalar)))
            frames = [swing([0,-1,0],direction[:1])[0]]
            for turn in turns:
                frames.append(turn*frames[-1])
            orient = R.concatenate(frames)
            q[key] = rot.inv()*orient
            parent,rot,offset = key,orient,(0,-step,0)
    order = {}
    def visit(key):
        order[key] = rig[key]
        for child,data in rig.items():
            if data[0]==key:
                visit(child)
    visit('Hips')
    return order


def build(folder):
    folder.mkdir(parents=True,exist_ok=True)
    tracks,staff = stage()
    np.save(folder/'staff.npy',staff)
    for actor,track in enumerate(tracks):
        root,q = solve(actor,*track,staff)
        rig = accessories(root,q,actor)
        points = forward(root,q,rig)
        name = 'AB'[actor]
        np.savez(folder/(name+'.npz'),**points)
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Gimbal lock detected.*')
            angles = np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in rig],axis=1)
        write_bvh(folder/(name+'.bvh'),root,angles,FPS,rig)


if __name__=='__main__':
    build(Path(sys.argv[1]))
