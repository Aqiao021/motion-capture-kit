"""Flat-floor constraints in the destination character's world frame (Blender Z up)."""
import math
import numpy as np
from mathutils import Vector, Quaternion

UP = Vector((0,0,1))
SIDES = ("Left","Right")


def yaw(q):
    forward = q @ Vector((0,-1,0))
    return Quaternion(UP,math.atan2(forward.x,-forward.y))


def smooth_floor(values, radius):
    # Conservative smoothing: never raise a pelvis above either leg's reach.
    x = np.array(values)
    offsets = np.arange(-radius,radius+1)
    kernel = np.exp(-.5*(offsets/(radius*.45))**2)
    average = np.convolve(np.pad(x,radius,mode="edge"),kernel/kernel.sum(),"valid")
    return np.minimum(x,average)


def position_chain(rest,shift,rot,side):
    upper,lower,foot = [side+k for k in ("UpLeg","Leg","Foot")]
    a = rest["Hips"]+shift+rot["Hips"]@(rest[upper]-rest["Hips"])
    b = a+rot[upper]@(rest[lower]-rest[upper])
    c = b+rot[lower]@(rest[foot]-rest[lower])
    return a,b,c


def solve_leg(rest,shift,rot,side,goal,flat,amount):
    a,b,c = position_chain(rest,shift,rot,side)
    upper,lower,foot = [side+k for k in ("UpLeg","Leg","Foot")]
    u,v = (b-a).length,(c-b).length
    ray = goal-a
    if min(u,v,ray.length)<1e-6:
        raise ValueError("目标腿骨长度或方向无效")
    axis = ray.normalized()
    d = min((u+v)*.99999,max(abs(u-v)+1e-5*(u+v),ray.length))
    along = (u*u-v*v+d*d)/(2*d)
    # Use the measured knee plane when flexed, facing direction near extension.
    front = flat@Vector((0,-1,0))
    reference = (front-axis*axis.dot(front)).normalized()
    pole = b-a-axis*(b-a).dot(axis)
    confidence = min(1.,pole.length/(.24*u))
    if pole.dot(reference)<0:
        confidence = 0
    bend = reference.lerp(pole.normalized(),confidence).normalized()
    if bend.length<.9:
        bend = axis.orthogonal().normalized()
    middle = a+axis*along+bend*math.sqrt(max(0,u*u-along*along))
    for key,old,new in ((upper,b-a,middle-a),(lower,c-b,a+axis*d-middle)):
        desired = old.rotation_difference(new) @ rot[key]
        rot[key] = desired if amount==1 else rot[key].slerp(desired,amount)
    rot[foot] = rot[foot].slerp(flat,amount)
    if side+"ToeBase" in rot:
        rot[side+"ToeBase"] = rot[side+"ToeBase"].slerp(flat,amount)


def correct(rest, shifts, rotations, settings, fps):
    """Pin contacts without changing bone lengths or smoothing airborne motion."""
    count = len(shifts)
    stance = settings.get("planted",False)
    intervals = settings.get("contacts",[]) if settings.get("foot_lock") else []
    if stance:
        intervals = [dict(side=s,first=1,last=count) for s in SIDES]
    if not intervals:
        return {"mode":"off" if not settings.get("foot_lock") else "no contacts","segments":[]}
    fade = max(2,round(.10*fps))
    constraints = {s:{} for s in SIDES}
    drops = np.zeros(count)
    original = {s:[position_chain(rest,t,r,s)[2] for t,r in zip(shifts,rotations)] for s in SIDES}
    for segment in intervals:
        side = segment["side"]
        a,b = segment["first"]-1,segment["last"]
        foot = side+"Foot"
        if not 0<=a<b<=count:
            raise ValueError("接地帧超出动作时长")
        samples = original[side][a:b]
        goal = Vector(np.median(np.array(samples),axis=0))
        goal.z = rest[foot].z
        # Preserve the character's original foot angle, following horizontal heading only.
        facing = yaw(rotations[(a+b-1)//2]["Hips"])
        if stance:
            facing = yaw(rotations[0]["Hips"])
            initial = rest["Hips"]+shifts[0]+facing@(rest[foot]-rest["Hips"])
            goal.x,goal.y = initial.x,initial.y
        for i in range(max(0,a-fade+1),min(count,b+fade-1)):
            w = 1-max(0,a-i,i-b+1)/fade
            w = w*w*(3-2*w)
            if i not in constraints[side] or constraints[side][i][0]<w:
                constraints[side][i] = (w,goal,facing)
    max_shift = 0.
    if settings.get("dynamic"):
        # Estimate upper-body mass displacement using current world-space limb
        # segments. Counter-shift only during supported double stance, before IK.
        offsets = []
        for i,r in enumerate(rotations):
            d = Vector((0,0,0))
            for side in SIDES:
                for a,b,mass in (("Arm","ForeArm",.035),("ForeArm","Hand",.016)):
                    bone = side+a
                    link = rest[side+b]-rest[bone]
                    d += (r[bone]@link-rotations[0][bone]@link)*mass
            head = rest["Head"]-rest["Hips"]
            d += (r["Spine"]@head-rotations[0]["Spine"]@head)*.19
            d.z = 0
            limit = .045*head.length
            offsets.append(-d*min(1.,limit/max(d.length,1e-6)))
        for i,shift in enumerate(shifts):
            weight = min(constraints[s].get(i,(0,))[0] for s in SIDES)
            window = offsets[max(0,i-fade):i+fade+1]
            correction = sum(window,Vector((0,0,0)))*(weight/len(window))
            shift += correction
            max_shift = max(max_shift,correction.length)
    for side,frames in constraints.items():
        for i,(w,goal,_) in frames.items():
            a,b,c = position_chain(rest,shifts[i],rotations[i],side)
            reach = ((a-b).length+(b-c).length)*.998
            horizontal = (a.x-goal.x)**2+(a.y-goal.y)**2
            dz = goal.z+math.sqrt(max(0,reach**2-horizontal))-a.z
            drops[i] = min(drops[i],max(-.18*reach,dz)*w)
    drops = smooth_floor(drops,fade)
    for i,drop in enumerate(drops):
        if not any(i in frames for frames in constraints.values()):
            continue
        shifts[i].z += float(drop)
        for side in SIDES:
            if i in constraints[side]:
                w,goal,facing = constraints[side][i]
                solve_leg(rest,shifts[i],rotations[i],side,goal,facing,w)
    results = []
    for seg in intervals:
        side = seg["side"]
        a,b = seg["first"]-1,seg["last"]
        after = np.array([position_chain(rest,shifts[i],rotations[i],side)[2] for i in range(a,b)])
        def drift(x):
            return round(float(np.linalg.norm(np.ptp(np.array(x)[:,:2],axis=0))*1000),3)
        results.append(dict(side=side,first=a+1,last=b,before_mm=drift(original[side][a:b]),
                            after_mm=drift(after),height_error_mm=round(float(
                                np.max(np.abs(after[:,2]-rest[side+"Foot"].z)))*1000,3)))
    return dict(mode="planted" if stance else "auto",segments=results,
                max_balance_shift_mm=round(max_shift*1000,3),
                max_pelvis_drop_mm=round(float(-min(drops))*1000,2))
