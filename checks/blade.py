"""Sword exchange with a turning kick between the opening bind and the riposte."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks import strike as base
from checks.strike import path, T, FPS

CUTS = [(22,0),(64,1),(102,0)]


def window(a,b,c,d):
    u = np.clip(np.minimum((T-a)/(b-a),(d-T)/(d-c)),0,1)
    return u*u*(3-2*u)


def feet(actor,index):
    y,z = base.feet(actor,index)
    x = np.full(len(T),.15 if not index else -.15)
    if not actor and index:
        h,d,w = path([(29,.065,-1.137,-.15),(33,.288,-.923,-.28),
                      (37,.603,-.27,-.232),(39,.912,.086,-.209),
                      (40,.971,.221,-.214),(41,.971,.221,-.214),
                      (43,.673,-.061,-.38),(46,.275,-.732,-.33),
                      (50,.065,-1.26,-.15)])
        y[30:51],z[30:51],x[30:51] = h[30:51],d[30:51],w[30:51]
        z[51:56] = -1.26
    return y,z,x


def motion(actor):
    h,z,pitch,yaw,roll = path(base.BODY[actor])
    arm = np.array(base.weapon_track(actor))
    x = .033*np.sin(.22*T)
    if not actor:
        h[91:106] = base.flight(T[91:106],91,105,.856,.77)
        z[91:106] = np.linspace(-1.14,-.54,15)
        w = window(26,35,43,52)
        action = path([(26,.69,-.877,18,6,-3,.0),(32,.606,-.804,27,-42,-10,.032),
                       (36,.777,-.653,6,3,7,.085),(40,.863,-.536,-21,63,25,.026),
                       (41,.86,-.532,-20,64,24,.026),(45,.709,-.705,10,23,13,.062),
                       (50,.731,-.912,16,-14,-2,.018),(52,.776,-.986,6,-23,-5,.0)])
        h,z,pitch,yaw,roll,x = np.array([h,z,pitch,yaw,roll,x])*(1-w)+action*w
        target = path([(26,1.29,-.615,55,-.3,0),(32,1.028,-.673,33,-.52,-51),
                       (36,1.308,-.402,74,-.44,-45),(40,1.48,-.176,57,-.413,-19),
                       (44,1.376,-.356,74,-.475,-35),(52,1.12,-.697,61,-.252,-4)])
        arm = arm*(1-w)+target*w
    else:
        w = window(31,39,41,49)
        arm = arm*(1-w)+np.array([[1.037],[-.553],[56],[.206],[0]])*w
        pitch -= 7*window(40,44,45,50)
    if not actor:
        arm[1] += .098*window(17,21,29,33)
        arm[3] -= .058*window(15,20,31,34)
    else:
        arm[3] += .058*window(15,20,31,34)
    root,q,rod = base.solve_pose(actor,np.column_stack((x,h,z)),pitch,yaw,roll,
                                 feet,base.HITS,arm)
    if not actor:
        for side,s in base.SIDES:
            foot = q['Hips']*q[side+'UpLeg']*q[side+'Leg']
            if s>0:
                turn = R.from_euler('Y',(72*window(31,40,42,51))[:,None],degrees=True)
                q[side+'Foot'] = foot.inv()*turn*(foot*q[side+'Foot'])
            else:
                angle = np.clip((feet(0,1)[0]-.065)*80,0,30)-60*window(36,40,41,46)
                q[side+'Foot'] = foot.inv()*R.from_euler('X',angle[:,None],degrees=True)
    return root,q,rod


if __name__=='__main__':
    folder = Path(sys.argv[1])
    base.build(folder,motion,CUTS)
    records = folder/'impacts.json'
    strikes = json.loads(records.read_text())
    for strike in strikes:
        strike['blade_axis_distance_mm'] = strike.pop('shaft_gap_mm')+34
    records.write_text(json.dumps(strikes,indent=2))
    with np.load(folder/'A.npz') as p:
        ankle = p['RightFoot']
        speed = np.linalg.norm(np.diff(ankle,axis=0),axis=1)*FPS
        info = dict(frame=41,peak_mps=float(speed[34:40].max()),point=ankle[40].tolist())
    (folder/'kick.json').write_text(json.dumps(info,indent=2))
