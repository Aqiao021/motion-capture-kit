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


def chain(actor,arm,pitch,yaw,roll):
    """Blade paths independent of the kick, with a follow-up from each side."""
    keys = [
        [(24,1.23,-.49,42,-.305),(27,1.01,-.552,18,-.37),
         (29,.875,-.506,-30,-.35),(31,.928,-.412,-6,-.295),
         (32,1.104,-.342,25,-.294),(33,1.104,-.342,25,-.294),
         (35,1.24,-.493,62,-.41),(38,1.447,-.286,68,-.435)],
        [(24,1.10,-.604,48,.268),(28,1.22,-.81,46,.28),
         (31,1.114,-.689,27,.257),(33,1.114,-.689,27,.257),
         (35,1.217,-.791,54,.277),(38,1.11,-.621,65,.23)],
        [(68,1.14,-.814,74,-.315),(72,1.085,-.842,51,-.325),
         (76,1.134,-.696,32,-.301),(78,1.134,-.696,32,-.301),
         (81,1.23,-.965,66,-.36),(85,1.15,-1.049,65,-.33)],
        [(68,1.272,-.55,67,.32),(72,.975,-.611,16,.31),
         (74,.839,-.647,-36,.244),(76,.928,-.518,-6,.218),
         (77,1.119,-.471,33,.264),(78,1.119,-.471,33,.264),
         (81,1.008,-.679,8,.28),(85,1.084,-.732,39,.24)]]
    for j,w in enumerate([window(24,28,34,38),window(68,72,81,85)]):
        arm[:4] = arm[:4]*(1-w)+path(keys[actor+2*j])*w
        arm[4] *= 1-w
    if actor:
        # Turn the incoming tip away from the opposing edge during the rising parry.
        arm[3] -= .046*window(60,63,63,64)
        arm[4] -= 20*window(73,76,76,77)
    for f,attacker in ((32,0),(77,1)):
        push = window(f-4,f,f+1,f+6)
        if actor==attacker:
            yaw += (36 if not actor else -30)*push
            pitch += 8*push
            roll += (10 if not actor else -10)*push
        else:
            pitch -= 12*window(f,f+3,f+4,f+9)


CHAIN = [(22,0),(32,0),(64,1),(77,1),(102,0)]


def motion(actor,extended=False):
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
    if extended:
        chain(actor,arm,pitch,yaw,roll)
    root,q,rod = base.solve_pose(actor,np.column_stack((x,h,z)),pitch,yaw,roll,
                                 feet,sorted(CHAIN+[(40,0)]) if extended else base.HITS,arm)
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
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--chain',action='store_true')
    args = parser.parse_args()
    folder = args.folder
    extended = args.chain
    rods = base.build(folder,lambda i:motion(i,extended),CHAIN if extended else CUTS)
    np.save(folder/'edges.npy',np.array(rods))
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
