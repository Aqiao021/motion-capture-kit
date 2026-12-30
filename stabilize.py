"""Conservative impulse rejection and contact-aware two-link leg IK."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation


def remove_spikes(points):
    p = points.copy()
    rejected = {}
    for j,parent in [(13,11),(14,12),(15,13),(16,14),(25,23),(26,24),(27,25),(28,26)]:
        v = p[:,j]
        lengths = np.linalg.norm(v-p[:,parent],axis=1)
        valid = lengths[np.isfinite(lengths)]
        if not len(valid):
            continue
        # Keep genuine reversals if the limb length is plausible.
        err = np.linalg.norm(v[1:-1]-(v[2:]+v[:-2])*.5,axis=1)
        abnormal = abs(lengths[1:-1]-np.median(valid)) > max(.105,.45*np.median(valid))
        ids = np.flatnonzero((err>.16)&abnormal)+1
        if len(ids):
            v[ids] = np.nan
            rejected[str(j)] = (ids+1).tolist()
    return p,rejected


def filter_motion(y, fps, smoothing, fast):
    if not smoothing:
        return y
    sigma = smoothing*fps*.04
    steady = gaussian_filter1d(y,sigma,axis=0,mode="nearest")
    if not fast:
        return steady
    velocity = np.linalg.norm(np.diff(y,axis=0),axis=1)*fps
    peak = np.maximum(np.r_[velocity,0],np.r_[0,velocity])
    weight = np.clip((peak-.35)/1.5,0,1)[:,None]
    sharp = gaussian_filter1d(y,min(sigma,.008*fps),axis=0,mode="nearest")
    return steady+(sharp-steady)*weight


def lock_feet(pos, local, fps):
    from skeleton import forward, swing, unit
    points = forward(pos,local)
    contacts = []
    for side in ("Left","Right"):
        thigh,calf,foot,toe = [side+k for k in ("UpLeg","Leg","Foot","ToeBase")]
        hip,knee,ankle,tip = [points[k] for k in (thigh,calf,foot,toe)]
        sm = gaussian_filter1d(tip,max(.5,fps*.025),axis=0,mode="nearest")
        speed = np.linalg.norm(np.gradient(sm,axis=0),axis=1)*fps
        planted = (tip[:,1]<.05)&(tip[:,1]>-.08)&(speed<.24)&(ankle[:,1]<.19)
        bounds = np.flatnonzero(np.diff(np.r_[False,planted,False].astype(int)))
        target = tip.copy()
        intervals = []
        for a,b in bounds.reshape(-1,2):
            if b-a < max(3,round(fps*.08)):
                continue
            anchor = np.median(tip[a:b],axis=0)
            anchor[1] = 0
            if np.max(np.linalg.norm(tip[a:b]-anchor,axis=1)) > .095:
                continue
            target[a:b] = anchor
            intervals.append((int(a),int(b)))
        if not intervals:
            continue
        # Keep foot orientation. Project the desired ankle into the reachable
        # sphere, then recover the knee on its existing bend plane.
        v = ankle+(target-tip)-hip
        axis = unit(v,[0,-1,0])
        length = np.linalg.norm(knee-hip,axis=1,keepdims=True)
        d = np.clip(np.linalg.norm(v,axis=1,keepdims=True),1e-5,2*length)
        pole = knee-hip
        ref = local["Hips"].apply([0,0,1])
        pole = unit(pole-axis*(pole*axis).sum(1,keepdims=True),
                    unit(ref-axis*(ref*axis).sum(1,keepdims=True),[1,0,0]))
        bend = axis*d*.5+pole*np.sqrt(np.maximum(0,length**2-(d*.5)**2))
        world_foot = local["Hips"]*local[thigh]*local[calf]*local[foot]
        upper = swing([0,-1,0],local["Hips"].inv().apply(bend))
        lower = swing([0,-1,0],(local["Hips"]*upper).inv().apply(axis*d-bend))
        # Ease the IK correction, not the performed motion. A hard boundary at
        # the first grounded frame can introduce a visible knee snap.
        blend = np.clip((.115-tip[:,1])/.065,0,1)[:,None]
        for name, rot in ((thigh,upper),(calf,lower)):
            delta = (local[name].inv()*rot).as_rotvec()
            delta[np.all(target==tip,axis=1)] = 0
            eased = gaussian_filter1d(delta,max(.5,.045*fps),axis=0,mode="nearest")
            local[name] = local[name]*Rotation.from_rotvec(eased*blend)
        local[foot] = (local["Hips"]*local[thigh]*local[calf]).inv()*world_foot
        after = forward(pos,local)[toe]
        for a,b in intervals:
            def spread(data):
                return round(float(np.linalg.norm(np.ptp(data[a:b,[0,2]],axis=0))*1000),2)
            contacts.append(dict(side=side, first=a+1,last=b, before_mm=spread(tip),
                                 after_mm=spread(after)))
    return contacts
