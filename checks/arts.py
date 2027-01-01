"""Duel variations and original fantasy techniques in shared stage coordinates."""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R, Slerp

from checks import blade, evade, stunt, weight
from fingers import EXTENDED
from skeleton import forward


def clock(keys):
    x,y=np.array(keys).T
    return PchipInterpolator(x,y)(np.arange(x[-1]+1))


def sample(actor,t):
    root,q,rod=actor
    frames=np.arange(len(root))
    local={k:Slerp(frames,q[k])(t) for k in EXTENDED}
    result=PchipInterpolator(frames,root)(t)
    if rod is not None:
        # Interpolate the axis separately so slow motion never shrinks a blade.
        origin=PchipInterpolator(frames,rod[:,0])(t)
        direction=PchipInterpolator(frames,rod[:,1]-rod[:,0])(t)
        rod=np.stack([origin,origin+stunt.unit(direction)*np.linalg.norm(rod[0,1]-rod[0,0])],axis=1)
    toes=forward(result,local)
    lift=np.maximum(0,-np.minimum(toes['LeftToeBase'][:,1],toes['RightToeBase'][:,1]))
    result[:,1]+=lift
    if rod is not None:
        rod[:,:,1]+=lift[:,None]
    return result,local,rod


def twist(q,key,axis,angle):
    q[key]=q[key]*R.from_euler(axis,angle[:,None],degrees=True)


def rotate_blade(actor,hand,axis,angle):
    r,q,rod=actor
    before=forward(r,q)[hand]
    turn=R.from_euler(axis,angle[:,None],degrees=True)
    world=q['Hips']*q['Spine']*q['Chest']
    side=hand[:-4]
    fore=world*q[side+'Shoulder']*q[side+'Arm']*q[side+'ForeArm']
    q[hand]=fore.inv()*turn*fore*q[hand]
    for j in (0,1):
        rod[:,j]=before+turn.apply(rod[:,j]-before)


def parry(i):
    # Deflect after the bind, then counter during the opponent's recoil.
    t=clock([(0,32),(11,42),(14,46),(18,47),(24,52),(29,57),(31,59),(35,60),(48,68),(62,73)])
    actor=sample(evade.motion(i),t)
    pulse=clock([(0,0),(14,0),(19,1),(26,0),(31,0),(37,-.62),(62,0)])
    rotate_blade(actor,'LeftHand' if i else 'RightHand','Z',pulse*(33 if i else -29))
    return actor


def sidestep(i):
    t=clock([(0,61),(14,73),(19,78),(28,81),(35,88),(45,99),(51,109),(55,110),(74,130)])
    r,q,rod=sample(evade.motion(i),t)
    if not i:
        # Deepen the lean around the spine; carry the sword with the upper body.
        pivot=forward(r,q)['Spine']
        roll=clock([(0,0),(12,0),(21,-12),(30,-8),(40,0),(74,0)])
        tilt=R.from_euler('Z',roll[:,None],degrees=True)
        q['Spine']=q['Hips'].inv()*tilt*q['Hips']*q['Spine']
        for j in (0,1):
            rod[:,j]=pivot+tilt.apply(rod[:,j]-pivot)
    return r,q,rod


def finish(i):
    r,q,_=stunt.pose('sweep',i)
    if i:
        r[:,[0,2]]*=-1
        q['Hips']=R.from_euler('Y',180,degrees=True)*q['Hips']
    # A shockwave finisher. The fallen fighter stays down through the final pose.
    t=clock([(0,18),(15,34),(23,39),(27,44),(32,46),(39,52),(49,60),(53,62),
             (65,71),(79,74),(99,76 if i else 101)])
    r,q,_=sample((r,q,None),t)
    if not i:
        wind=clock([(0,0),(13,1),(22,1),(27,0),(33,-.15),(53,0),(74,.35),(99,0)])
        for side,sign in [('Left',1),('Right',-1)]:
            twist(q,side+'Arm','Y',sign*wind*34)
            twist(q,side+'ForeArm','Z',sign*wind*23)
            for finger in ('Index','Middle','Ring','Pinky'):
                for k in '123':
                    key=side+'Hand'+finger+k
                    q[key]=R.from_rotvec(q[key].as_rotvec()*np.clip(wind[:,None],.05,1))
    return r,q,None


def flying():
    t=clock([(0,0),(12,10),(20,17),(46,22),(69,28),(84,36),(98,44),(114,55)])
    r,q,rod=sample(weight.motion(0),t)
    # Free flight: cast, arc across the stage, reverse and return to the grip.
    phase=clock([(0,0),(20,0),(36,.31),(63,.67),(84,1),(114,1)])
    lift=np.sin(np.pi*phase)**2
    centre=rod.mean(axis=1)
    centre+=np.column_stack((.95*np.sin(2*np.pi*phase),.94*lift,1.65*lift))
    half=R.from_euler('X',(720*phase)[:,None],degrees=True).apply((rod[:,1]-rod[:,0])/2)
    for finger in ('Index','Middle','Ring','Pinky'):
        for k in '123':
            key='RightHand'+finger+k
            q[key]=R.from_rotvec(q[key].as_rotvec()*(1-.95*np.sqrt(lift[:,None])))
    return r,q,np.stack((centre-half,centre+half),axis=1)


def cyclone():
    t=clock([(0,46),(14,57),(21,62),(37,70),(54,80),(63,86),(73,94),(90,102)])
    r,q,rod=sample(weight.motion(0),t)
    phase=np.clip((np.arange(len(t))-21)/33,0,1)
    spin=R.from_euler('Y',(360*(phase-np.sin(2*np.pi*phase)/(2*np.pi)))[:,None],degrees=True)
    lift=.38*np.sin(np.pi*phase)**2
    q['Hips']=spin*q['Hips']
    for j in (0,1):
        rod[:,j]=r+spin.apply(rod[:,j]-r)
    rod[:,:,1]+=lift[:,None]
    r[:,1]+=lift
    return r,q,rod


def repertoire():
    time=np.array(json.loads(Path(__file__).with_name('vortex_time.json').read_text()))
    yield 'vortex','双人舞剑 · 腾身避扫',[sample(weight.motion(i),time) for i in range(2)],[
        (21,'踏步刺'),(45,'压剑角力'),(87,'起跳'),(130,'落地'),(137,'接剑'),(164,'反挑破防')]
    yield 'rebound','弹反 · 听雷',[parry(i) for i in range(2)],[(14,'接刃'),(19,'震开'),(31,'回击')]
    yield 'finish','处决 · 破岳掌',[finish(i) for i in range(2)],[(15,'聚气'),(27,'双掌震出'),(49,'倒地'),(79,'定势')]
    yield 'dodge','闪避 · 柳叶穿风',[sidestep(i) for i in range(2)],[(19,'侧倾'),(28,'避刺'),(51,'回剑')]
    yield 'summon','御剑 · 飞星回掌',[flying()],[(20,'掷剑'),(49,'回旋'),(84,'接剑')]
    yield 'cyclone','轻功 · 云中双旋',[cyclone()],[(21,'腾身'),(37,'空中换向'),(54,'落地')]
    yield 'chain','剑腿连式 · 踏雪',[blade.motion(i,True) for i in range(2)],[
        (22,'截剑'),(32,'压刃'),(40,'旋踢'),(64,'反击'),(77,'追剑'),(102,'收招')]
