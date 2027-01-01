"""A parry, disarm, airborne prop and two-sword reversal at 30 Hz."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R, Slerp

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks import strike, weight
from checks.strike import T, path, hinge, swing, fist

RELEASE, CATCH = 88,108
HITS = weight.HITS[:4]
CLOCK = PchipInterpolator([0,87,88,98,110,120,130,141],[0,87,88,92,96,104,120,141])(T)
CLOCK[-1] = 141
CLOCK[:89] = T[:89]


def interval(a,b):
    u = np.clip((T-a)/(b-a),0,1)
    return u*u*(3-2*u)


def motion(actor):
    root,old,rod = weight.motion(actor)
    root = PchipInterpolator(T,root)(CLOCK)
    q = {k:Slerp(T,v)(CLOCK) for k,v in old.items()}
    hip = q['Hips']
    # Retiming angular keys alone would drag the support foot below the floor.
    for j,(side,sign) in enumerate(strike.SIDES):
        y,z,x = weight.feet(actor,j)
        ankle = PchipInterpolator(T,np.column_stack((x,y,z)))(CLOCK)
        if actor:
            ankle[:,[0,2]] *= -1
        top = root+hip.apply([sign*.095,0,0])
        pole = np.column_stack((T*0+sign*.14,ankle[:,2]-top[:,2],top[:,1]-ankle[:,1]))
        if actor:
            pole[:,[0,2]] *= -1
            pole[:,1] *= -1
        knee,end = hinge(top,ankle,pole,.43,.43)
        upper = hip*swing([0,-1,0],hip.inv().apply(knee-top))
        lower = upper*swing([0,-1,0],upper.inv().apply(end-knee))
        desired = R.from_euler('X',np.clip((ankle[:,1]-.065)*80,0,30)[:,None],degrees=True)
        if actor:
            desired = R.from_euler('Y',180,degrees=True)*desired
        for k,rot in [('UpLeg',hip.inv()*upper),('Leg',upper.inv()*lower),('Foot',lower.inv()*desired)]:
            q[side+k][89:] = rot[89:]
    spine = hip*q['Spine']
    chest = spine*q['Chest']
    center = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])

    def reach(side,keys,start,end):
        sign = 1 if side=='Left' else -1
        x,y,z,pitch = path(keys)
        a = center+chest.apply([sign*.195,.15,0])
        axis = [sign,0,0]
        upper = chest*q[side+'Arm']
        fore = upper*q[side+'ForeArm']
        hand = fore*q[side+'Hand']
        oldw = a+upper.apply([sign*.29,0,0])+fore.apply([sign*.25,0,0])
        u = interval(start,end)
        target = oldw+(np.column_stack((x,y,z))-oldw)*u[:,None]
        pole = np.tile([(-1 if actor else 1)*sign*.81,-1,.3 if actor else -.3],(len(T),1))
        elbow,wrist = hinge(a,target,pole,.29,.25)
        aim = R.from_euler('X',-pitch[:,None],degrees=True)*R.from_euler('Z',-90*sign,degrees=True)
        if actor:
            aim = R.from_euler('Y',180,degrees=True)*aim
        goal = hand*R.from_rotvec((hand.inv()*aim).as_rotvec()*u[:,None])
        upper2 = chest*swing(axis,chest.inv().apply(elbow-a))
        fore2 = upper2*swing(axis,upper2.inv().apply(wrist-elbow))
        for key,value in [('Arm',chest.inv()*upper2),('ForeArm',upper2.inv()*fore2),('Hand',fore2.inv()*goal)]:
            prior = q[side+key]
            q[side+key] = prior*R.from_rotvec((prior.inv()*value).as_rotvec()*u[:,None])

    if actor:
        reach('Left',[(88,-.25,1.25,.38,26),(93,-.48,1.55,.58,66),
              (100,-.42,1.32,.84,16),(111,-.42,1.17,.66,34),(119,-.4,1.37,.52,56),
              (125,-.49,1.51,1.13,81),(134,-.46,.86,1.45,10),(141,-.37,1.17,1.2,45)],88,93)
        opening = interval(86,90)
        for k,v in fist('Left',.12+interval(121,134)*.36).items():
            q[k] = q[k]*R.from_rotvec((q[k].inv()*v).as_rotvec()*opening[:,None])
    else:
        reach('Right',[(88,-.3,1.03,-.51,49),(93,-.51,1.49,-.51,78),
              (100,-.67,1.08,-.94,27),(108,-.65,.90,-.91,-19),
              (116,-.48,1.41,-.61,75),(121,-.47,1.03,-.48,34),
              (132,-.53,.98,-.51,8),(141,-.49,1.08,-.62,42)],88,93)
        reach('Left',[(88,.21,1.26,-.76,39),(100,.32,1.37,-.8,46),
              (108,.28,1.61,-.62,57),(111,.32,1.42,-.7,62),
              (116,.53,1.49,-.68,85),(119,.32,1.32,-.42,45),
              (121,.17,1.09,-.26,12),(124,.24,.85,-.34,-13),
              (133,.52,1.06,-.66,38),(141,.42,1.11,-.55,54)],90,101)
        q.update(fist('Left',.77-.68*interval(96,105)+.72*interval(107,110)))
    # Rebuild blade axes from the final FK, including the parry.
    side,sign = ('Left',1) if actor else ('Right',-1)
    upper = chest*q[side+'Arm']
    fore = upper*q[side+'ForeArm']
    wrist = center+chest.apply([sign*.195,.15,0])+upper.apply([sign*.29,0,0])+fore.apply([sign*.25,0,0])
    orient = fore*q[side+'Hand']
    rod = np.stack([wrist+orient.apply([sign*.054,-.03,d]) for d in (.125,.805)],axis=1)
    return root,q,rod


if __name__=='__main__':
    folder = Path(sys.argv[1])
    strike.build(folder,motion,HITS,turning=True)
    (folder/'weight.json').write_text(json.dumps(dict(takeoff=63,landing=81,bind=[37,52])))
    (folder/'disarm.json').write_text(json.dumps(dict(release=RELEASE+1,catch=CATCH+1,counter=122,
        before='B.LeftHand',after='A.LeftHand'),indent=2))
    contacts = folder/'impacts.json'
    events = json.loads(contacts.read_text())
    for event in events:
        event['blade_axis_distance_mm'] = 34+event.pop('shaft_gap_mm')
    contacts.write_text(json.dumps(events,indent=2))
