"""Preserve limb direction during axial flips. Report kinematic timing, not force."""
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.signal import find_peaks


def resolve_roll(rot,axis,fps):
    """Parallel transport the bone frame across the antipodal swing singularity."""
    axis = np.array(axis,dtype=float,copy=True)
    axis /= np.linalg.norm(axis)
    directions = rot.apply(axis)
    direct = rot.as_quat()
    near = (directions@axis)<-.77
    if not near.any():
        return rot
    output = direct.copy()
    weight = 0.
    for i in range(1,len(output)):
        if near[i] or near[i-1]:
            weight = 1.
        elif weight:
            weight = max(0.,weight-1/(.22*fps))
        if weight<=0:
            continue
        u,v = directions[i-1:i+1]
        q = np.r_[np.cross(u,v),1+u@v]
        if q[3]<1e-7:
            continue
        carried = R.from_quat(q)*R.from_quat(output[i-1])
        # Relative rotation fixes the same axis, so only twist changes.
        twist = (rot[i].inv()*carried).as_rotvec()
        output[i] = (rot[i]*R.from_rotvec(twist*weight)).as_quat()
    return R.from_quat(output)


def flex_limit(rot,degree):
    vec = rot.as_rotvec()
    n = np.linalg.norm(vec,axis=1)
    return R.from_rotvec(vec*np.minimum(1,np.radians(degree)/np.maximum(n,1e-7))[:,None])


def motion_events(joints,fps):
    """Record each speed peak and its surrounding acceleration/braking interval."""
    events = []
    for bone in ("LeftHand","RightHand","LeftFoot","RightFoot"):
        p = joints[bone]-joints["Hips"]
        speed = np.linalg.norm(np.gradient(p,axis=0)*fps,axis=1)
        peaks,_ = find_peaks(speed,height=1.25,prominence=.65,distance=max(1,round(.15*fps)))
        for i in peaks:
            start = end = int(i)
            while start>0 and speed[start]>.35*speed[i] and speed[start-1]<=speed[start]:
                start -= 1
            while end+1<len(speed) and speed[end]>.35*speed[i] and speed[end+1]<=speed[end]:
                end += 1
            # Project measured segment velocities onto the endpoint direction.
            # The signed components add to the relative speed, even on a recoil.
            side = bone[:4] if bone.startswith("Left") else "Right"
            chain = ("Arm","ForeArm","Hand") if bone.endswith("Hand") else ("UpLeg","Leg","Foot")
            nodes = ["Hips"]+[side+part for part in chain]
            direction = (p[i+1]-p[i-1])*(fps*.5/speed[i])
            components = {}
            for a,b in zip(nodes,nodes[1:]):
                v = ((joints[b][i+1]-joints[b][i-1])-(joints[a][i+1]-joints[a][i-1]))*(fps*.5)
                components[b] = round(float(direction@v),3)
            events.append(dict(joint=bone,start=start+1,peak=int(i)+1,end=end+1,
                               time_s=round(float(i)/fps,5),speed_m_s=round(float(speed[i]),3),
                               projected_m_s=components))
    return sorted(events,key=lambda e:e["peak"])
