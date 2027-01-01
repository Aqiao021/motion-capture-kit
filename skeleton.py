"""Fixed-length T-pose skeleton, metres, +Y up, +Z forward, anatomical left +X."""
import warnings

import numpy as np
from scipy.interpolate import interp1d, PchipInterpolator
from dynamics import resolve_roll, flex_limit, motion_events
from stabilize import filter_motion, lock_feet, remove_spikes
from scipy.spatial.transform import Rotation as R

# In depth-first channel order. The final vector of a leaf is its End Site.
RIG = {
    "Hips": (None, (0,0,0)),
    "Spine": ("Hips", (0,.16,0)),
    "Chest": ("Spine", (0,.18,0)),
    "Neck": ("Chest", (0,.20,0)),
    "Head": ("Neck", (0,.12,0), (0,.15,0)),
}
for side, s in [("Left",1), ("Right",-1)]:
    RIG.update({
        side+"Shoulder": ("Chest", (s*.075,.15,0)),
        side+"Arm": (side+"Shoulder", (s*.12,0,0)),
        side+"ForeArm": (side+"Arm", (s*.29,0,0)),
        side+"Hand": (side+"ForeArm", (s*.25,0,0), (s*.1,0,0)),
    })
for side,s in [("Left",1), ("Right",-1)]:
    RIG.update({
        side+"UpLeg": ("Hips", (s*.095,0,0)),
        side+"Leg": (side+"UpLeg", (0,-.43,0)),
        side+"Foot": (side+"Leg", (0,-.43,0)),
        side+"ToeBase": (side+"Foot", (0,-.06,.15), (0,0,.07)),
    })
BONES = list(RIG)
CORE = [11,12,23,24]
LIMBS = [13,14,15,16,25,26,27,28]


def unit(v, fallback):
    norm = np.linalg.norm(v,axis=-1,keepdims=True)
    return np.where(norm > 1e-6, v/np.maximum(norm,1e-6), fallback)


def basis(x, up):
    x = unit(x,[1,0,0])
    aux = np.where(abs(x[:,1:2]) < .9, [0,1,0], [0,0,1])
    z = unit(np.cross(x,up), unit(np.cross(x,aux),[0,0,1]))
    return R.from_matrix(np.stack([x,np.cross(z,x),z],axis=-1))


def swing(rest, target):
    """Minimal rotation in parent coordinates with a 180-degree fallback."""
    a = np.array(rest,dtype=float)
    a /= np.linalg.norm(a)
    b = unit(target,a)
    q = np.column_stack([np.cross(a,b),1+b@a])
    singular = q[:,3] < 1e-8
    axis = np.eye(3)[np.argmin(abs(a))]
    q[singular] = np.r_[np.cross(a,axis),0]
    return R.from_quat(q)


def fit(p,fps=30):
    hip = (p[:,23]+p[:,24])*.5
    chest = (p[:,11]+p[:,12])*.5
    up = chest-hip
    pelvis = basis(p[:,23]-p[:,24],up)
    torso = basis(p[:,11]-p[:,12],up)
    half = R.from_rotvec((pelvis.inv()*torso).as_rotvec()*.5)
    local = {"Hips":pelvis, "Spine":half, "Chest":half}
    ears = (p[:,7]+p[:,8])*.5
    local["Neck"] = swing([0,1,0],torso.inv().apply(ears-chest))
    head = basis(p[:,7]-p[:,8],np.cross(p[:,0]-ears,p[:,7]-p[:,8]))
    local["Head"] = (torso*local["Neck"]).inv()*head
    identity = R.identity(len(p))
    for i,side in enumerate(("Left","Right")):
        # Let the clavicle follow a reach. Solve the humerus in that moving
        # frame so the measured upper arm direction stays unchanged.
        upper = unit(torso.inv().apply(p[:,13+i]-p[:,11+i]),[0,-1,0])
        sign = 1-2*i
        lift = .27*np.maximum(upper[:,1],0)+.055*upper[:,1]
        reach = .21*upper[:,2]
        clavicle = np.column_stack((np.full(len(p),sign),lift,reach))
        local[side+"Shoulder"] = swing([sign,0,0],clavicle)
        local[side+"ToeBase"] = identity
        for parent,chain in [(torso*local[side+"Shoulder"],[("Arm",11,13),("ForeArm",13,15),("Hand",15,19)]),
                             (pelvis,[("UpLeg",23,25),("Leg",25,27),("Foot",27,31)])]:
            for name,start,end in chain:
                bone = side+name
                rest = next((v[1] for v in RIG.values() if v[0]==bone), RIG[bone][-1])
                direction = parent.inv().apply(p[:,end+i]-p[:,start+i])
                local[bone] = swing(rest,direction)
                if name in ("Arm","UpLeg"):
                    local[bone] = resolve_roll(local[bone],rest,fps)
                elif name in ("ForeArm","Leg"):
                    local[bone] = flex_limit(local[bone],155)
                parent = parent*local[bone]
    return local


def forward(pos, local, rig=RIG):
    """World joint positions, also used to verify imported Blender actions."""
    points, rotations = {}, {}
    for bone,(parent,offset,*_) in rig.items():
        points[bone] = pos if parent is None else points[parent]+rotations[parent].apply(offset)
        rotations[bone] = local[bone] if parent is None else rotations[parent]*local[bone]
    return points


def correct_crossings(t, points):
    """Only correct isolated left/right label flips with bilateral length evidence."""
    out, corrected = points.copy(), {}
    for label,left,right,p,q in (("腕",[15,17,19,21],[16,18,20,22],13,14),
                                  ("踝",[27,29,31],[28,30,32],25,26)):
        joints = [left[0],right[0]]
        tips = points[:,joints]
        parents = points[:,[p,q]]
        lengths = np.linalg.norm(tips-parents,axis=2)
        valid = lengths[np.isfinite(lengths).all(1)]
        if len(valid)<5:
            continue
        normal = np.median(valid,axis=0)
        dt = np.diff(t)
        for i in np.flatnonzero((dt[:-1]>0)&(dt[1:]>0)&(np.maximum(dt[:-1],dt[1:])<.06))+1:
            # Use nearby clean frames as the reference during extension and recoil.
            ref = .5*(lengths[i-1]+lengths[i+1])
            if not (np.abs(ref-normal)<.09).all() or not (np.abs(lengths[i]-ref)>.075).all():
                continue
            swapped = tips[i,::-1]
            if not (np.abs(np.linalg.norm(swapped-parents[i],axis=1)-ref)<.045).all():
                continue
            pred = tips[i-1]+(tips[i+1]-tips[i-1])*(dt[i-1]/(dt[i-1]+dt[i]))
            if ((np.linalg.norm(pred-swapped,axis=1)<.09).all() and
                    (np.linalg.norm(pred-tips[i],axis=1)>.23).all()):
                out[i,joints] = swapped
                # Fingers and heels may still be labelled correctly.
                for a,b in zip(left[1:],right[1:]):
                    pair = points[i,[a,b]]
                    expected = points[[i-1,i+1]][:,[a,b]].mean(0)
                    gain = np.linalg.norm(pair-expected,axis=1)-np.linalg.norm(pair[::-1]-expected,axis=1)
                    if (gain>.05).all():
                        out[i,[a,b]] = pair[::-1]
                corrected.setdefault(label,[]).append(int(i+1))
    return out,corrected


def solve(t, p, root, fps, smoothing, in_place, *, combat=False, foot_lock=False):
    t = np.asarray(t,dtype=float)
    if len(t)<2 or not np.isfinite(t).all() or np.any(np.diff(t)<=0):
        raise ValueError("需要至少两个时间戳递增的视频帧")
    if not (1 <= fps <= 120 and 0 <= smoothing <= 3):
        raise ValueError("输出帧率范围 1–120，平滑范围 0–3")
    t = t-t[0]
    end = t[-1]+np.median(np.diff(t))
    grid = np.arange(max(2,round(end*fps)))/fps
    p,flips = correct_crossings(t,p) if combat else (p,{})
    p,spikes = remove_spikes(p) if combat else (p,{})
    valid = np.isfinite(p).all(axis=2)
    good = valid[:,CORE].all(axis=1) & np.isfinite(root).all(axis=1)
    ids = np.flatnonzero(good)
    if len(ids)<2 or good.mean()<.6:
        raise ValueError("有效躯干帧不足 60% 或少于两帧，请使用单人全身视频")
    step = np.median(np.diff(t))
    longest = max(t[ids[0]],t[-1]-t[ids[-1]],max(np.diff(t[ids]))-step)
    if longest > .50 + 1e-6:
        raise ValueError(f"躯干连续缺失 {longest:.2f} 秒，请裁掉遮挡或出画片段")

    def sample(values, mask, fast=False):
        times, data = t[mask], values[mask]
        y = interp1d(times,data,axis=0,bounds_error=False,
                     fill_value=(data[0],data[-1]))(grid)
        if len(times)>=3 and (fast or fps*step>1.05):
            # Shape-preserving interpolation only inside reliably sampled runs.
            cuts = np.flatnonzero(np.diff(times)>min(.25,1.55*step))+1
            for run in np.split(np.arange(len(times)),cuts):
                if len(run)<3:
                    continue
                sl = slice(grid.searchsorted(times[run[0]]),grid.searchsorted(times[run[-1]],"right"))
                y[sl] = PchipInterpolator(times[run],data[run],axis=0)(grid[sl])
        return filter_motion(y,fps,smoothing,fast)

    clean = np.zeros((len(grid),33,3))
    repaired = {}
    for j in CORE+LIMBS+[0,7,8,19,20,31,32]:
        mask = valid[:,j] & good
        if mask.sum()<2:
            raise ValueError(f"关键点 {j} 无法定位，请检查头部、手脚是否完整入镜")
        clean[:,j] = sample(p[:,j],mask,combat)
        if not mask.all():
            repaired[str(j)] = (np.flatnonzero(~mask)+1).tolist()
    pos = sample(root,good)
    if pos.shape[1]==2:
        pos = np.column_stack([pos,np.zeros(len(grid))])
    pos -= pos[0].copy()
    if in_place:
        pos[:,0] = 0
    local = fit(clean,fps)
    points = forward(pos,local)
    floor = np.minimum(points["LeftToeBase"][:,1],points["RightToeBase"][:,1])
    pos[:,1] -= np.percentile(floor,2)
    contacts = lock_feet(pos,local,fps) if foot_lock else []
    points = forward(pos,local)
    floor = np.minimum(points["LeftToeBase"][:,1],points["RightToeBase"][:,1])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Gimbal lock detected.*")
        angles = np.stack([local[k].as_euler("ZXY") for k in BONES],axis=1)
    angles = np.rad2deg(np.unwrap(angles,axis=0))
    report = dict(input_frames=len(t), frames=len(grid), fps=fps, in_place=in_place,
                  smoothing=smoothing, lost_frames=(np.flatnonzero(~good)+1).tolist(),
                  interpolated_by_landmark=repaired,
                  combat=combat, corrected_crossings=flips, rejected_spikes=spikes, foot_lock=foot_lock, contacts=contacts,
                  source_fps=round(1/float(step),2),
                  min_toe_height_m=round(float(np.min(floor)),4),
                  lowest_toe_frame=int(np.argmin(floor))+1)
    report['speed_events'] = motion_events(points,fps)
    return pos, angles, report


def write_bvh(path, pos, angles, fps, rig=RIG):
    if angles.shape != (len(pos),len(rig),3):
        raise ValueError("骨架和旋转通道数量不一致")
    if not np.isfinite(pos).all() or not np.isfinite(angles).all():
        raise ValueError("动作数据存在无效数值")
    lines = ["HIERARCHY"]

    def emit(name, indent=""):
        parent, offset, *tip = rig[name]
        kind = "JOINT " if parent else "ROOT "
        lines.extend([indent+kind+name,indent+"{",indent+"  OFFSET "+" ".join(map(str,offset))])
        prefix = "3 " if parent else "6 Xposition Yposition Zposition "
        lines.append(indent+"  CHANNELS "+prefix+"Zrotation Xrotation Yrotation")
        for child,data in rig.items():
            if data[0]==name:
                emit(child,indent+"  ")
        if tip:
            lines.extend([indent+"  End Site",indent+"  {",
                          indent+"    OFFSET "+" ".join(map(str,tip[0])),indent+"  }"])
        lines.append(indent+"}")

    emit("Hips")
    lines.extend(["MOTION",f"Frames: {len(pos)}",f"Frame Time: {1/fps:.10f}"])
    with path.open("x",encoding="ascii",newline="\n") as f:
        f.write("\n".join(lines)+"\n")
        np.savetxt(f,np.column_stack([pos,angles.reshape(len(pos),-1)]),fmt="%.7f")
