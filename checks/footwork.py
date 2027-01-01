"""Three seconds of advancing cuts and lateral escapes before the clinch."""
import json
import sys
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks.clinch import motion, JOIN, DROP, SIDES, build, hinge, swing, fist

N = 90
T = np.arange(N)
# Positions are in metres. A foot moves only during its own swing interval.
STEPS = [
    [[(0,-.68,-.68),(4,12,-.23,-.46),(22,30,.49,-.69),(40,47,.93,-1.01),
      (62,69,.59,-.71),(79,87,.12,-.86)],
     [(0,-1.02,-1.19),(13,21,-.42,-1.05),(31,39,.25,-1.34),
      (48,56,.51,-1.56),(56,62,.03,-1.24),(70,78,-.16,-1.35)]],
    [[(0,-.79,1.78),(9,17,-.49,1.11),(28,36,.01,.74),(45,52,.38,.57),
      (64,71,-.04,.52),(80,88,-.14,.83)],
     [(0,-.47,2.28),(18,26,-.14,1.64),(37,44,.41,1.27),(54,61,.69,1.03),
      (72,79,.16,1.37)]]]


def foot(actor,j):
    (_,x,z),*steps = STEPS[actor][j]
    result = np.tile([x,.065,z],(N,1))
    for a,b,u,v in steps:
        t = np.clip((T-a)/(b-a),0,1)
        result += (t*t*(3-2*t))[:,None]*[u-x,0,v-z]
        result[:,1] += .105*np.sin(np.pi*t)**2
        x,z = u,v
    return result


def curve(keys):
    rows = np.asarray(keys)
    return PchipInterpolator(rows[:,0],rows[:,1:])(T).T


# Height, forward lean, axial rotation, lateral tilt.
TORSO = [
 [(0,.75,10,15,0),(8,.62,21,34,-9),(15,.73,17,8,5),(21,.62,6,53,-17),
  (26,.56,13,72,-16),(32,.67,25,31,5),(39,.70,8,-17,11),(46,.56,-14,-39,14),
  (53,.48,27,-46,13),(58,.58,18,-29,-6),(66,.73,26,-9,-12),(72,.59,9,-48,10),
  (80,.69,14,11,5),(90,.77,8,-14,0)],
 [(0,.76,8,-9,0),(10,.63,14,24,9),(16,.73,9,38,8),(21,.61,27,-28,-9),
  (25,.60,29,-44,-14),(31,.69,12,-8,3),(37,.72,9,35,6),(43,.58,31,-34,-13),
  (48,.65,15,-45,-4),(53,.63,18,30,12),(61,.73,9,18,4),(67,.55,31,-37,-12),
  (71,.61,19,-18,-4),(78,.69,12,21,6),(90,.77,9,9,0)]]


def entry(actor):
    base,local,grip = motion(actor)
    h,p,yaw,r = curve(TORSO[actor])
    face = R.from_euler('Y',180*actor,degrees=True)
    def rot(a,b,c):
        return face*R.from_euler('YXZ',np.column_stack((yaw*a,p*b,r*c)),degrees=True)
    hip,spine,chest = rot(.58,.27,.35),rot(.78,.61,.63),rot(1,1,1)
    neck,head = rot(.5,.44,.45),rot(.15,.25,.15)
    q = dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
             Neck=chest.inv()*neck,Head=neck.inv()*head)
    feet = [foot(actor,j) for j in range(2)]
    root = np.mean(feet,axis=0)
    root[:,1] = h
    root[:,[0,2]] += (base[0,[0,2]]-root[-1,[0,2]])*np.clip((T[:,None]-80)/10,0,1)
    for ankle,(_,s) in zip(feet,SIDES):
        offset = hip.apply([s*.095,0,0])
        d = np.sum((ankle-root-offset)[:,[0,2]]**2,axis=1)
        root[:,1] = np.minimum(root[:,1],ankle[:,1]-offset[:,1]+np.sqrt(np.maximum(0,.855**2-d)))
    center = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    pitch,turn,reach,raise_arm = curve([
        (0,120,-13,.29,.10),(12,89,-33,.22,.22),(17,58,-45,.16,.35),
        (22,167,4,.48,.04),(26,202,19,.39,-.15),(34,131,-31,.27,.13),
        (38,119,-50,.31,.16),(43,177,6,.49,.01),(48,186,48,.35,-.09),
        (53,153,-46,.44,.10),(60,96,-36,.22,.23),(64,70,-24,.17,.36),
        (68,181,12,.47,-.04),(72,212,38,.30,-.23),(79,138,28,.32,-.04),
        (90,132,0,.28,-.13)])
    orient = R.from_euler('YXZ',np.column_stack((turn,-pitch,T*0+90)),degrees=True)
    for j,(side,s) in enumerate(SIDES):
        top = root+hip.apply([s*.095,0,0])
        knee,end = hinge(top,feet[j],face.apply([s*.21,0,1])+0*root,.43,.43)
        thigh = hip*swing([0,-1,0],hip.inv().apply(knee-top))
        shin = thigh*swing([0,-1,0],thigh.inv().apply(end-knee))
        q[side+'UpLeg'],q[side+'Leg'] = hip.inv()*thigh,thigh.inv()*shin
        q[side+'Foot'],q[side+'ToeBase'] = shin.inv()*face,R.identity(N)
        shoulder = center+chest.apply([s*.195,.15,0])
        q[side+'Shoulder'] = R.identity(N)
        armed = actor and j==0
        if armed:
            target = shoulder+np.column_stack((.15*np.sin(np.radians(turn)),raise_arm,-reach))
        else:
            cover = np.exp(-((T-26)/5)**2)+np.exp(-((T-48)/6)**2)+np.exp(-((T-69)/4)**2)
            target = shoulder+face.apply(np.column_stack((s*(.13-.25*cover),
                .04+.105*np.cos((T-N)*.23+j)+.13*cover,.29-.08*cover)))
            if not actor and j:
                target[:,0] -= .12
        elbow,wrist = hinge(shoulder,target,face.apply([s*.97,-.86,-.36])+0*root,.29,.25)
        axis = [s,0,0]
        upper = chest*swing(axis,chest.inv().apply(elbow-shoulder))
        fore = upper*swing(axis,upper.inv().apply(wrist-elbow))
        q[side+'Arm'],q[side+'ForeArm'] = chest.inv()*upper,upper.inv()*fore
        q[side+'Hand'] = fore.inv()*orient if armed else R.identity(N)
        q.update(fist(side,np.full(N,.8 if armed else .6)))
    for k in q:
        if 'Leg' not in k and 'Foot' not in k and k not in ('Hips','Spine','Chest','Neck','Head'):
            w = np.clip((T-80)/10,0,1)
            q[k] = q[k]*R.from_rotvec((q[k].inv()*local[k][0]).as_rotvec()*(w*w*(3-2*w))[:,None])
        q[k] = R.concatenate([q[k],local[k]])
    return np.vstack((root,base)),q,None


if __name__=='__main__':
    out = Path(sys.argv[1])
    build(out,entry,[],turning=True)
    (out/'clinch.flag').touch()
    (out/'weight.json').write_text('{}')
    (out/'disarm.json').write_text(json.dumps(dict(shared=True,lead=N,catch=N+JOIN+1,
        release=N+DROP+1,counter=N+108,before='B.LeftHand',after='A.RightHand',offset=-.14)))
    (out/'moves.json').write_text(json.dumps(dict(fps=30,frames=N+142,
        clips=dict(circle=[1,17],diagonal=[18,32],chase=[33,48],duck=[49,61],
                   chop=[62,76],recover=[77,90],slip=[91,124],bind=[125,147],
                   contest=[148,172],counter=[173,198],fall=[199,232]),
        steps=STEPS),indent=2))
