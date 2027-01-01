"""Four exchanges, metres, 30 Hz. Source indices are zero-based."""
import sys
import json
import warnings
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks.relay import accessories, SIDES
from checks.stunt import hinge, flight, FPS
from skeleton import swing, forward, write_bvh
from grip import fist
from reaction import Recoil

T = np.arange(142)
HITS = [(22,0),(40,0),(64,1),(102,0)]


def path(keys):
    v = np.asarray(keys,float)
    return PchipInterpolator(v[:,0],v[:,1:])(T).T


# Hip height, advance, forward inclination, axial turn, lateral inclination.
BODY = [
[(0,.80,-1.27,11,-20,-4),(10,.67,-1.35,19,-45,-9),(15,.74,-1.26,10,-35,-5),
 (20,.785,-.947,14,9,2),(22,.718,-.827,28,31,11),(23,.718,-.827,28,31,11),
 (26,.69,-.877,18,6,-3),(32,.59,-.98,36,-34,-10),(37,.66,-.872,23,-11,-6),
 (40,.814,-.748,10,32,12),(41,.814,-.748,10,32,12),(46,.73,-.898,9,-12,0),
 (54,.805,-1.025,3,-30,-7),(62,.736,-.97,12,2,1),(64,.719,-.98,8,2,0),
 (65,.719,-.98,8,2,0),(68,.644,-1.13,-14,-24,-11),(73,.663,-1.262,5,-39,-8),
 (79,.753,-1.30,11,-16,-4),(86,.567,-1.34,36,-47,-12),(91,.856,-1.14,8,-32,-6),
 (98,1.12,-.84,4,-15,-7),(102,.936,-.67,31,31,10),(105,.77,-.54,34,38,11),
 (109,.565,-.46,42,24,7),(116,.695,-.54,18,4,-4),(128,.807,-.763,7,-24,-6),(141,.77,-.77,13,-16,-3)],
[(0,.805,-1.13,7,17,3),(13,.75,-1.067,15,34,6),(21,.784,-1.012,3,-6,-3),
 (23,.78,-1.012,3,-6,-3),(26,.653,-1.187,-12,22,10),(33,.698,-1.233,14,22,7),
 (39,.693,-1.104,16,-17,-6),(41,.693,-1.104,16,-17,-6),(45,.75,-1.261,-15,16,9),
 (50,.681,-1.33,10,32,8),(55,.635,-1.38,18,48,11),(60,.805,-1.125,7,13,5),
 (64,.708,-.875,27,-34,-11),(65,.708,-.875,27,-34,-11),(70,.664,-.947,13,5,-1),
 (80,.82,-1.06,5,23,4),(91,.714,-1.104,16,28,5),(98,.764,-1.075,11,0,0),
 (102,.752,-1.085,2,-15,-4),(103,.752,-1.085,2,-15,-4),(106,.621,-1.35,-19,24,14),
 (111,.671,-1.625,-9,35,11),(117,.565,-1.832,21,27,5),(124,.664,-1.897,15,17,4),
 (133,.76,-1.85,4,7,0),(141,.733,-1.83,10,16,4)]]

# World-space wrist tracks in each fighter's facing frame. Elevation is in degrees.
ARM = [
[(0,1.19,-.904,56),(10,1.413,-1.33,114),(16,1.53,-1.158,136),
 (19,1.552,-.742,105),(21,1.39,-.503,59),(22,1.176,-.409,27),(23,1.176,-.409,27),
 (25,1.313,-.563,61),(29,1.11,-.717,33),(34,.762,-.735,-37),(37,.717,-.57,-38),
 (39,.888,-.412,-9),(40,1.088,-.337,22),(41,1.088,-.337,22),(44,1.016,-.604,3),
 (50,1.23,-.72,59),(57,1.112,-.704,72),(63,1.18,-.517,47),(65,1.18,-.517,47),
 (68,1.139,-.855,74),(74,1.115,-.987,48),(82,1.103,-.952,43),(87,1.26,-1.153,84),
 (93,1.784,-1.17,138),(97,1.936,-.925,149),(99,1.924,-.562,111),
 (101,1.648,-.244,54),(102,1.345,-.098,20),(103,1.345,-.098,20),
 (106,1.08,.107,35),(110,.707,.128,-7),(117,.865,-.257,-26),
 (125,1.132,-.453,12),(135,1.203,-.469,51),(141,1.168,-.451,53)],
[(0,1.155,-.77,52),(14,1.083,-.685,62),(20,1.113,-.525,35),
 (22,1.112,-.508,36),(23,1.112,-.508,36),(26,1.02,-.829,59),(30,1.02,-.921,66),
 (35,1.263,-.808,28),(39,1.025,-.614,30),(41,1.025,-.614,30),(45,1.324,-.972,77),
 (52,1.35,-1.223,109),(57,1.465,-1.31,136),(61,1.52,-.756,114),
 (63,1.428,-.504,64),(64,1.252,-.42,31),(65,1.252,-.42,31),(68,1.272,-.545,67),
 (74,.907,-.597,22),(81,1.115,-.715,53),(93,1.03,-.76,71),
 (99,1.201,-.626,45),(102,1.218,-.594,33),(103,1.218,-.594,33),
 (106,1.008,-1.06,73),(111,1.036,-1.374,85),(116,.865,-1.5,38),
 (124,1.002,-1.533,21),(133,1.09,-1.49,43),(141,1.059,-1.471,48)]]

# Steps run from toe-off to touchdown. Outside them, ankle coordinates are pinned.
STEPS = [
[(-1.05,[(11,21,-.565),(60,70,-.833),(79,85,-1.027),(89,105,-.32),(116,125,-.548)]),
 (-1.36,[(20,30,-1.137),(46,55,-1.26),(65,74,-1.46),(91,107,-.851),(110,119,-1.016)])],
[(-.934,[(27,35,-.915),(48,55,-1.116),(56,63,-.594),(70,81,-.809),(105,115,-1.5)]),
 (-1.338,[(23,29,-1.484),(41,49,-1.443),(62,72,-1.343),(103,111,-1.907),(116,124,-2.111)])]]


def feet(actor,index):
    z0,steps = STEPS[actor][index]
    z = np.full(len(T),z0)
    y = np.full(len(T),.065)
    for a,b,target in steps:
        u = np.clip((T-a)/(b-a),0,1)
        z += (target-z0)*u*u*(3-2*u)
        y += .125*np.sin(np.pi*u)**2
        z0 = target
    if not actor:
        sl = slice(89,106) if not index else slice(91,108)
        keys = ([(89,.065,-1.027),(93,.47,-.687),(97,.839,-.427),
                 (101,.531,-.187),(105,.065,-.32)] if not index else
                [(91,.065,-1.46),(96,.474,-1.314),(100,.55,-1.148),(107,.065,-.851)])
        h,d = path(keys)
        y[sl],z[sl] = h[sl],d[sl]
    return y,z


def motion(actor):
    h,z,pitch,yaw,roll = path(BODY[actor])
    if not actor:
        h[91:106] = flight(T[91:106],91,105,.856,.77)
        z[91:106] = np.linspace(-1.14,-.54,15)
    root = np.column_stack((.033*np.sin(.22*T),h,z))
    return solve_pose(actor,root,pitch,yaw,roll,feet,HITS,weapon_track(actor))


def weapon_track(actor):
    hy,hz,angle = path(ARM[actor])
    lateral = np.full(len(T),.21 if actor else .247)
    lateral += np.interp(T,[96,101,104,110],[0,.085,.085,0])
    if actor:
        lateral += np.interp(T,[66,68,72],[0,.115,0])
    else:
        lateral += np.interp(T,[79,85,88,95],[0,.145,.145,0])
        lateral += np.interp(T,[104,108,118],[0,.132,0])
    return hy,hz,angle,lateral*(1 if actor else -1),0*T


def solve_pose(actor,root,pitch,yaw,roll,foot_path,events,weapon_path,free_offset=0.):
    def rot(y,x,r):
        return R.from_euler('YXZ',np.column_stack((y,x,r)),degrees=True)
    # The hips lead the ribcage into rotation. Absorb a blocked blow in stages.
    hip = rot(.55*yaw[np.minimum(T+2,T[-1])],pitch*.24,roll*.26)
    spine = rot(.76*yaw,pitch*.59,roll*.62)
    chest = rot(yaw,pitch,roll)
    neck = rot(yaw*.55,pitch*.5,roll*.47)
    head = rot(yaw*.09,pitch*.12+4,roll*.18)
    spring = Recoil(20)
    kicks = {f+1:(-3 if a==actor else -7,2*(-1)**actor,1) for f,a in events}
    head = R.concatenate([spring.step(r,1/FPS,kicks.get(i,(0,0,0))) for i,r in enumerate(head)])
    q = dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
             Neck=chest.inv()*neck,Head=neck.inv()*head)
    center = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    for index,(side,s) in enumerate(SIDES):
        foot = foot_path(actor,index)
        y,d = foot[:2]
        top = root+hip.apply([s*.095,0,0])
        ankle = np.column_stack((foot[2] if len(foot)>2 else s*.15+0*T,y,d))
        pole = np.column_stack((s*.14+0*T,d-top[:,2],top[:,1]-y))
        knee,end = hinge(top,ankle,pole,.43,.43)
        q[side+'UpLeg'] = swing([0,-1,0],hip.inv().apply(knee-top))
        thigh = hip*q[side+'UpLeg']
        q[side+'Leg'] = swing([0,-1,0],thigh.inv().apply(end-knee))
        q[side+'Foot'] = (thigh*q[side+'Leg']).inv()*R.from_euler('X',np.clip((y-.065)*80,0,30)[:,None],degrees=True)
        q[side+'ToeBase'] = R.identity(len(T))
        a = center+chest.apply([s*.195,.15,0])
        q[side+'Shoulder'] = R.identity(len(T))
        weapon = index!=actor
        if weapon:
            hy,hz,angle,lateral,azimuth = weapon_path
            target = np.column_stack((lateral,hy,hz))
        else:
            target = a+free_offset+np.column_stack((s*(.09+.07*np.sin(T*.19)),.035+.11*np.cos(T*.18),
                                        .344-.106*np.clip(abs(yaw)/33,0,1)))
        elbow,wrist = hinge(a,target,np.column_stack((s*.72+0*T,0*T-1,0*T-.5)),.29,.25)
        axis = [s,0,0]
        q[side+'Arm'] = swing(axis,chest.inv().apply(elbow-a))
        upper = chest*q[side+'Arm']
        q[side+'ForeArm'] = swing(axis,upper.inv().apply(wrist-elbow))
        fore = upper*q[side+'ForeArm']
        if weapon:
            hand = R.from_euler('Y',azimuth[:,None],degrees=True)*R.from_euler('X',-angle[:,None],degrees=True)*R.from_euler('Z',-90*s,degrees=True)
            q[side+'Hand'] = fore.inv()*hand
            rod = np.stack([wrist+hand.apply([s*.054,-.030,l]) for l in (.125,.805)],axis=1)
        else:
            q[side+'Hand'] = R.identity(len(T))
        q.update(fist(side,.77+0*T))
        if weapon:
            prev = R.identity(len(T))
            for j,(x,y,w) in enumerate([(-.14,-.86,.48),(.28,-.94,.12),(.51,-.86,-.10)],1):
                aim = swing(axis,np.tile([s*x,y,w],(len(T),1)))
                q[side+'HandThumb'+str(j)] = prev.inv()*aim
                prev = aim
    if actor:
        root[:,[0,2]] *= -1
        rod[:,:,[0,2]] *= -1
        q['Hips'] = R.from_euler('Y',180,degrees=True)*q['Hips']
    return root,q,rod

def impacts(rods,events=HITS):
    if not events:
        return []
    a,b = rods
    axes = np.stack((a[:,1]-a[:,0],b[:,0]-b[:,1]),axis=2)
    uv = np.einsum('ijk,ik->ij',np.linalg.pinv(axes),b[:,0]-a[:,0])
    results = []
    for frame,attacker in events:
        speed = np.linalg.norm(np.diff(rods[attacker][:,1],axis=0),axis=1)*FPS
        pa,pb = [rod[frame,0]+u*(rod[frame,1]-rod[frame,0]) for rod,u in zip(rods,uv[frame])]
        results.append(dict(frame=frame+1,attacker='AB'[attacker],before_mps=float(speed[frame-1]),
                            after_mps=float(speed[frame]),fractions=uv[frame].tolist(),
                            shaft_gap_mm=float((np.linalg.norm(pa-pb)-.034)*1000),
                            point=((pa+pb)/2).tolist()))
    return results


def build(folder,generate=motion,events=HITS,turning=False):
    folder.mkdir(parents=True,exist_ok=False)
    rods = []
    for actor,name in enumerate('AB'):
        root,q,rod = generate(actor)
        rods.append(rod)
        rig = accessories(root,q,actor,turning=turning)
        np.savez(folder/(name+'.npz'),**forward(root,q,rig))
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Gimbal lock detected.*')
            angles = np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in rig],axis=1)
        write_bvh(folder/(name+'.bvh'),root,angles,FPS,rig)
    (folder/'impacts.json').write_text(json.dumps(impacts(rods,events),indent=2))

    return rods


if __name__=='__main__':
    build(Path(sys.argv[1]))
