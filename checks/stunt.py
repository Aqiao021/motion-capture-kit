"""Paired motion lab. SI units, Y up, +Z forward, local tracks for two facing actors."""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reaction import Recoil
from fingers import EXTENDED
from grip import fist
from skeleton import swing, write_bvh, forward

FPS = 30
LENGTH = {'clash':91,'sweep':130}


def flight(t, start, end, y0, y1):
    elapsed = (t-start)/FPS
    duration = (end-start)/FPS
    return y0+(y1-y0)*elapsed/duration+4.905*elapsed*(duration-elapsed)


def unit(v):
    return v/np.maximum(1e-8,np.linalg.norm(v,axis=1,keepdims=True))


def hinge(root,goal,pole,a,b):
    axis = unit(goal-root)
    distance = np.clip(np.linalg.norm(goal-root,axis=1,keepdims=True),abs(a-b)+.001,a+b-.0001)
    side = unit(pole-axis*np.sum(axis*pole,axis=1,keepdims=True))
    along = (distance**2+a*a-b*b)/(2*distance)
    return root+axis*along+side*np.sqrt(np.maximum(0,a*a-along**2)),root+axis*distance


def pose(clip,blue):
    n = LENGTH[clip]
    t = np.arange(n)
    def path(rows):
        keys = np.array(rows,float)
        return PchipInterpolator(keys[:,0],keys[:,1:],axis=0)(t)
    def pulse(a,b):
        x = np.clip((t-a)/(b-a),0,1)
        return x*x*(3-2*x)
    def rot(y,x,z):
        return R.from_euler('YXZ',np.column_stack(np.broadcast_arrays(y,x,z)),degrees=True)
    # frame, hip height, forward position, pitch, yaw, roll
    if clip=='clash':
        if not blue:
            body = [(0,.84,-1.16,7,-18,0),(10,.75,-1.23,6,-41,-6),
                    (18,.79,-.99,13,-4,2),(22,.77,-.88,19,17,4),(27,.72,-.97,9,-11,-4),
                    (36,.82,-1.09,3,-28,-5),(44,.645,-1.12,24,-39,-9),
                    (50,.89,-1.01,6,-28,0),(57,1.16,-.864,4,-15,-9),
                    (61,1.07,-.782,19,14,4),(65,.86,-.70,24,23,8),
                    (70,.63,-.65,33,16,5),(78,.785,-.81,12,-11,-4),(90,.84,-.93,6,-19,0)]
        else:
            body = [(0,.84,-1.11,6,14,1),(14,.81,-1.045,9,24,5),(22,.80,-.985,7,-5,-4),
                    (26,.735,-1.08,-6,10,5),(36,.82,-1.16,6,21,1),
                    (48,.77,-1.16,13,19,0),(57,.81,-1.09,6,-8,-4),
                    (61,.76,-1.12,-3,-15,-6),(66,.66,-1.25,-10,10,6),
                    (76,.748,-1.37,11,21,5),(90,.84,-1.40,7,15,0)]
    elif not blue:
        body = [(0,.84,-.73,8,-18,0),(11,.76,-.70,12,-26,-3),(19,.799,-.53,14,-3,2),
                (27,.736,-.56,9,11,6),(37,.684,-.465,21,-18,-6),
                (44,.785,-.39,15,5,6),(50,.81,-.348,19,19,9),
                (57,.723,-.304,27,33,12),(64,.69,-.40,26,22,7),
                (75,.816,-.54,9,-12,-3),(87,.823,-.69,5,-22,0),
                (106,.785,-.68,13,-18,-5),(129,.84,-.62,8,-16,0)]
    else:
        body = [(0,.83,-.74,6,4,0),(10,.74,-.67,13,22,5),(19,.797,-.513,16,11,1),
                (27,.77,-.535,22,-5,-5),(37,.704,-.414,14,7,6),
                (44,.82,-.443,-8,-9,-4),(50,.88,-.536,-31,-11,-8),
                (55,.692,-.788,-57,-7,-5),(60,.139,-1.04,-83,0,0),
                (63,.124,-1.085,-89,0,0),(68,.143,-1.096,-79,0,0),
                (74,.124,-1.107,-86,0,0),(83,.133,-1.11,-62,-5,-4),
                (93,.18,-1.075,-19,-10,-6),(100,.303,-.987,15,-8,3),
                (107,.51,-.875,36,-13,6),(116,.738,-.828,19,-19,0),
                (123,.859,-.808,4,-8,2),(129,.827,-.84,9,-16,0)]
    h,z,pitch,yaw,roll = path(body).T
    fall = clip=='sweep' and blue
    if clip=='clash' and not blue:
        h[50:66] = flight(t[50:66],50,65,.89,.86)
        z[50:66] = np.linspace(-1.01,-.70,16)
    if fall:
        h[50:61] = flight(t[50:61],50,60,.88,.099)
        z[50:61] = np.linspace(-.536,-1.04,11)
        # Fit the rigid pelvis shell to the mat, retaining the first rebound.
        h[61:] -= np.interp(t[61:],[61,63,68,74,83,93,100],
                             [.036,.023,.041,.025,.025,.01,0])
        h += .014*np.exp(-.23*np.maximum(t-60,0))*np.maximum(0,np.sin((t-60)*.89))*(t>=60)
    x = .035*np.sin(.195*t)
    if clip=='sweep':
        x += .074*(pulse(29,42)-pulse(57,77))
    root = np.column_stack((x,h,z))
    flat = (pulse(43,60)-pulse(81,105)) if fall else np.zeros(n)
    hip = rot(yaw*.49,pitch*(.25+.75*flat),roll*.28)
    spine = rot(yaw*.72,pitch*(.58+.42*flat),roll*.64)
    chest = rot(yaw,pitch,roll)
    neck = rot(yaw*.42,pitch*(.58+.34*flat),roll*.53)
    head = rot(yaw*.12,pitch*(.2+.57*flat)+4,roll*.21)
    impacts = {}
    if clip=='clash':
        sign = 1 if blue else -1
        impacts = {21:(-3.,sign*1.3,0),61:(-5.,-sign*2.,1.)}
    elif fall:
        impacts = {60:(5.,0.,-1.)}
    spring = Recoil()
    head = R.concatenate([spring.step(base,1/FPS,impacts.get(i,(0,0,0)),.86)
                          for i,base in enumerate(head)])
    q = dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
             Neck=chest.inv()*neck,Head=neck.inv()*head)
    chest_pos = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    meta = {}
    for s,side in [(1,'Left'),(-1,'Right')]:
        lead = s==1
        if clip=='clash' and not blue:
            feet = ([(0,.065,-1.01),(11,.065,-1.01),(15,.156,-.83),(20,.065,-.68),
                     (36,.065,-.68),(44,.065,-.68),(50,.116,-.79),(57,.84,-.477),
                     (61,.503,-.349),(65,.065,-.529),(78,.065,-.529),(84,.145,-.624),(90,.065,-.751)]
                    if lead else [(0,.065,-1.35),(26,.065,-1.35),(31,.139,-1.272),(36,.065,-1.206),
                     (48,.065,-1.206),(51,.179,-1.178),(56,.474,-1.30),(61,.46,-1.156),(67,.065,-.986),
                     (71,.065,-.986),(76,.16,-1.006),(81,.065,-1.126),(90,.065,-1.126)])
        elif clip=='clash':
            feet = ([(0,.065,-.965),(24,.065,-.965),(28,.143,-.938),(33,.065,-.92),
                     (68,.065,-.92),(73,.131,-1.02),(78,.065,-1.198),(90,.065,-1.198)]
                    if lead else [(0,.065,-1.32),(59,.065,-1.32),(64,.159,-1.44),
                        (69,.065,-1.62),(90,.065,-1.62)])
        elif not blue:
            feet = ([(0,.065,-.565),(10,.065,-.565),(15,.141,-.452),(20,.065,-.273),
                     (38,.065,-.273),(44,.368,.227),(49,.418,.019),(56,.324,-.457),
                     (64,.065,-.324),(89,.065,-.324),(97,.143,-.422),(104,.065,-.474),(129,.065,-.474)]
                    if not lead else [(0,.065,-.93),(21,.065,-.93),(26,.151,-.777),(32,.065,-.526),
                     (66,.065,-.526),(72,.146,-.681),(78,.065,-.875),(129,.065,-.875)])
        else:
            feet = ([(0,.065,-.58),(7,.065,-.58),(13,.156,-.45),(19,.065,-.317),
                     (43,.065,-.317),(49,.294,-.055),(55,.601,-.222),(61,.696,-.448),
                     (68,.351,-.360),(75,.065,-.456),(87,.065,-.456),(92,.13,-.543),
                     (98,.065,-.627),(129,.065,-.627)] if lead else
                    [(0,.065,-.943),(22,.065,-.943),(27,.13,-.789),(32,.065,-.629),
                     (49,.065,-.629),(55,.355,-.412),(61,.351,-.258),(67,.065,-.336),
                     (78,.065,-.336),(86,.157,-.406),(96,.065,-.756),(100,.105,-.922),
                     (105,.065,-1.031),(129,.065,-1.031)])
        yfoot,zfoot = path(feet).T
        lateral = s*.14+np.zeros(n)
        if clip=='sweep' and not blue and not lead:
            sweep = pulse(34,43)-pulse(55,65)
            lateral -= .232*sweep
        toe = -66*flat
        if fall:
            c,d = np.cos(np.radians(toe)),np.sin(np.radians(toe))
            p = 2/(2-.39)
            heel = .047*c+.062*d+((.018*c)**p+abs(.146*d)**p)**(1/p)
            yfoot = np.maximum(yfoot,heel+.00025*flat)
        ankle = np.column_stack((lateral,yfoot,zfoot))
        top = root+hip.apply([s*.095,0,0])
        pole = np.column_stack((s*.11+0*t,ankle[:,2]-top[:,2],top[:,1]-ankle[:,1]))
        if clip=='sweep' and not blue and not lead:
            pole[:,0] -= .80*sweep
        knee,end = hinge(top,ankle,pole,.43,.43)
        q[side+'UpLeg'] = swing([0,-1,0],hip.inv().apply(knee-top))
        thigh = hip*q[side+'UpLeg']
        q[side+'Leg'] = swing([0,-1,0],thigh.inv().apply(end-knee))
        if clip=='clash' and not blue:
            toe += (12 if lead else 36)*np.minimum(1,(yfoot-.065)*4)
        q[side+'Foot'] = (thigh*q[side+'Leg']).inv()*rot(0,toe,0)
        q[side+'ToeBase'] = R.identity(n)
        meta[side+'FootError'] = np.linalg.norm(end-ankle,axis=1)
        a = chest_pos+chest.apply([s*.195,.15,0])
        q[side+'Shoulder'] = R.identity(n)
        hand = a+np.tile([-.065*s,-.035,.319],(n,1))
        hand[:,1] += .038*np.cos(.21*t+s)
        weapon = clip=='clash' and (lead==blue)
        if weapon:
            if not blue:
                rows = [(0,1.22,-.79,63),(10,1.55,-1.17,134),(16,1.64,-.80,98),
                        (22,1.155,-.431,46),(24,1.171,-.442,47),(30,1.38,-.70,81),
                        (39,1.12,-.77,49),(45,1.28,-.88,91),(52,1.795,-1.05,142),
                        (57,1.943,-.582,104),(61,1.42,-.338,21),(64,1.37,-.366,26),
                        (70,1.026,-.224,59),(80,1.18,-.525,64),(90,1.23,-.59,71)]
            else:
                rows = [(0,1.15,-.805,53),(12,1.11,-.76,41),(19,1.176,-.54,51),
                        (22,1.142,-.476,46),(26,1.09,-.659,59),(36,1.14,-.759,67),
                        (47,1.003,-.80,42),(56,1.225,-.799,74),(61,1.19,-.662,45),
                        (65,1.108,-.777,54),(72,1.015,-.896,64),(90,1.16,-1.03,59)]
            hy,hz,angle = path(rows).T
            hand = np.column_stack((t*0+s*(.147 if blue else .192),hy,hz))
        elif clip=='sweep':
            if not blue:
                rows = [(0,1.279,-.412),(12,1.16,-.345),(19,1.171,-.068),(26,1.125,-.103),
                        (37,1.022,-.061),(44,1.099,.023),(50,1.16,.185),(55,1.076,.119),
                        (61,.941,-.009),(74,1.13,-.176),(90,1.257,-.354),(129,1.28,-.28)]
            else:
                rows = [(0,1.252,-.428),(11,1.19,-.261),(19,1.176,-.048),(26,1.13,-.019),
                        (37,1.012,-.053),(44,1.135,-.154),(50,1.18,-.313),(56,.803,-.851),
                        (60,.181,-1.368),(64,.070,-1.364),(77,.070,-1.364),(86,.070,-1.364),
                        (95,.070,-1.364),(100,.186,-1.20),(108,.632,-.382),(119,1.23,-.523),(129,1.26,-.523)]
            hy,hz = path(rows).T
            if blue:
                hz -= .023*(pulse(10,18)-pulse(50,55))
                hz -= .009*(pulse(17,20)-pulse(22,25))+.016*(pulse(45,47)-pulse(49,53))
            reach = flat
            if blue:
                reach = pulse(43,60)-pulse(90,107)
                hy += .076*pulse(86,94)*(1-pulse(94,103))
            hand = np.column_stack((s*(.192+.19*reach),hy,hz))
            hand[:,1] += (-s if blue else s)*.044*(1-flat)*(1-pulse(50,60) if blue else 1)
        elbow_pole = np.column_stack((s*(.54+.5*flat),-1+flat*2,-.55+flat))
        elbow,wrist = hinge(a,hand,elbow_pole,.29,.25)
        axis = [s,0,0]
        q[side+'Arm'] = swing(axis,chest.inv().apply(elbow-a))
        upper = chest*q[side+'Arm']
        q[side+'ForeArm'] = swing(axis,upper.inv().apply(wrist-elbow))
        fore = upper*q[side+'ForeArm']
        if weapon:
            blade = rot(0,90-angle,0)
            q[side+'Hand'] = fore.inv()*blade
            meta['weapon'] = np.stack((wrist,wrist+blade.apply([0,.806,0])),axis=1)
        else:
            q[side+'Hand'] = R.identity(n)
        q.update(fist(side,1-.72*flat))
    return root,q,meta

def crossings(a,b):
    """Closest points on two straight batons, excluding the grip and tip overrun."""
    axes = np.stack((a[:,1]-a[:,0],b[:,0]-b[:,1]),axis=2)
    delta = b[:,0]-a[:,0]
    uv = np.einsum('ijk,ik->ij',np.linalg.pinv(axes),delta)
    distance = np.linalg.norm(np.einsum('ijk,ik->ij',axes,uv)-delta,axis=1)
    valid = (uv.min(axis=1)>.17)&(uv.max(axis=1)<1)&(distance<=.05)
    return {int(i+1):float(distance[i]) for i in np.flatnonzero(valid)}


def build(folder,clip):
    folder.mkdir(parents=True,exist_ok=False)
    summary = {}
    weapons = []
    for blue,name in enumerate('AB'):
        root,q,meta = pose(clip,blue)
        if blue:
            root[:,[0,2]] *= -1
            q['Hips'] = R.from_euler('Y',180,degrees=True)*q['Hips']
        if 'weapon' in meta:
            weapons.append(meta['weapon']*np.array([-1,1,-1] if blue else [1,1,1]))
        points = forward(root,q,EXTENDED)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore",message="Gimbal lock detected.*")
            angles = np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in EXTENDED],axis=1)
        write_bvh(folder/(name+'.bvh'),root,angles,FPS,EXTENDED)
        summary[name] = {}
        for side in ['Left','Right']:
            err = meta[side+'FootError']
            summary[name][side] = float(err.max())
            print(clip,name,side,'gap',round(float(err.max()),4),np.where(err>.002)[0])
        np.savez(folder/(name+'.npz'),**points)
    if weapons:
        summary['baton_axis_distance_m'] = crossings(*weapons)
    (folder/'metrics.json').write_text(json.dumps(summary,indent=2))


if __name__=='__main__':
    for clip in LENGTH:
        build(Path(sys.argv[1])/clip,clip)
