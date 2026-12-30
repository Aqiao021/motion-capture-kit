"""Associate hand detections with body wrists, then solve five 3-link chains."""
from itertools import permutations
import warnings
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d

from skeleton import RIG, BONES, basis, swing, unit

DIGITS = ("Thumb","Index","Middle","Ring","Pinky")
EXTENDED = {}
for name,data in RIG.items():
    if not name.endswith("Hand"):
        EXTENDED[name] = data
        continue
    EXTENDED[name] = data[:2]
    sign = 1 if name.startswith("Left") else -1
    for digit,x,z,size in zip(DIGITS,[.036,.084,.09,.083,.071],[.037,.029,.009,-.011,-.031],
                              [1,1,1.08,1,.81]):
        parent = name
        for j,length in enumerate([0,.035,.025],1):
            key = name+digit+str(j)
            offset = (sign*x,0,z) if j==1 else (sign*size*length,0,0)
            EXTENDED[key] = (parent,offset)
            if j==3:
                EXTENDED[key] += ((sign*.02*size,0,0),)
            parent = key


def pair(wrists, detected, radius):
    # The pose wrists, unlike selfie handedness labels, share the video frame.
    if not len(detected):
        return {}
    dist = np.linalg.norm(np.asarray(wrists)[:,None,:]-np.asarray(detected)[None,:,:],axis=2)
    choices = []
    for assignment in permutations(range(len(detected)+2),2):
        m = {i:j for i,j in enumerate(assignment) if j<len(detected) and dist[i,j]<radius}
        choices.append((-len(m),sum(dist[i,j] for i,j in m.items()),m))
    best = min(choices,key=lambda c:c[:2])
    # When wrists overlap, let the gap filler handle the uncertain frame.
    for count,cost,m in choices:
        if count==best[0] and m!=best[2] and cost-best[1]<radius*.09:
            return {}
    return best[2]


def associate(result, xy, width, height):
    hands = np.full((2,21,3),np.nan)
    wrists = [[h[0].x*width,h[0].y*height] for h in result.hand_landmarks]
    for i,j in pair(xy[15:17],wrists,.105*max(width,height)).items():
        hands[i] = [[k.x,-k.y,-k.z] for k in result.hand_world_landmarks[j]]
    return hands


def assign_cast(result,people,width,height):
    from scipy.optimize import linear_sum_assignment
    out = {k:np.full((2,21,3),np.nan) for k in people}
    detected = [[h[0].x*width,h[0].y*height] for h in result.hand_landmarks]
    if not detected:
        return out
    labels = [(k,i) for k in people for i in (0,1)]
    wrists = np.array([people[k][15+i] for k,i in labels])
    cost = np.linalg.norm(wrists[:,None]-np.asarray(detected)[None,:,:],axis=2)
    cost = np.nan_to_num(cost,nan=1e6)
    for row,col in zip(*linear_sum_assignment(cost)):
        actor,side = labels[row]
        alternatives = np.delete(cost[:,col],row)
        if cost[row,col]>.105*max(width,height) or alternatives.min()-cost[row,col]<.01*max(width,height):
            continue
        out[actor][side] = [[p.x,-p.y,-p.z] for p in result.hand_world_landmarks[col]]
    return out


def attach(t,hands,body,fps,combat=False):
    """Bridge short gaps; fade longer gaps towards the untracked rest hand."""
    from scipy.interpolate import interp1d
    n = len(body)
    grid = np.arange(n)/fps
    local = {k:R.from_euler("ZXY",body[:,i],degrees=True) for i,k in enumerate(BONES)}
    for key in EXTENDED:
        if key not in local:
            local[key] = R.identity(n)
    counts = {}
    for i,side in enumerate(("Left","Right")):
        valid = np.isfinite(hands[:,i]).all(axis=(1,2))
        counts[side] = int(valid.sum())
        if valid.sum()<2:
            continue
        ts = np.asarray(t)[valid]-t[0]
        pts = hands[valid,i]
        aligned = interp1d(ts,pts,axis=0,bounds_error=False,fill_value=(pts[0],pts[-1]))(grid)
        h = gaussian_filter1d(aligned,.015*fps,axis=0,mode="nearest")
        idx = ts.searchsorted(grid)
        distance = np.minimum(abs(ts[np.maximum(0,idx-1)]-grid),
                              abs(ts[np.minimum(len(ts)-1,idx)]-grid))
        weight = np.clip((.15-distance)/.09,0,1)[:,None]
        def blend(old,new):
            return old*R.from_rotvec((old.inv()*new).as_rotvec()*weight)
        s = 1 if not i else -1
        key = side+"Hand"
        arm = (local["Hips"]*local["Spine"]*local["Chest"]*local[side+"Shoulder"]
               *local[side+"Arm"]*local[side+"ForeArm"])
        x = s*(h[:,9]-h[:,0])
        palm = basis(x,np.cross(h[:,5]-h[:,17],x))
        local[key] = blend(local[key],arm.inv()*palm)
        for d,digit in enumerate(DIGITS):
            parent = palm
            for k in range(3):
                a = 1+d*4+k
                joint = key+digit+str(k+1)
                v = unit(h[:,a+1]-h[:,a],[s,0,0])
                rotation = swing([s,0,0],parent.inv().apply(v))
                local[joint] = blend(local[joint],rotation)
                parent = parent*rotation
        if combat:
            from grip import closure, fist
            strength = np.interp(grid,ts,closure(pts))
            strength = gaussian_filter1d(strength,.022*fps,mode="nearest")
            for name,goal in fist(side,np.ones(n)).items():
                q = local[name]
                local[name] = q*R.from_rotvec((q.inv()*goal).as_rotvec()*weight*strength[:,None])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Gimbal lock detected.*")
        result = np.stack([local[k].as_euler("ZXY") for k in EXTENDED],axis=1)
    return np.rad2deg(np.unwrap(result,axis=0)),counts
