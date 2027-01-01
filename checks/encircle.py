"""An original one-vs-two sequence. Internal keys are zero-based, metres, Y up."""
import sys
import json
from pathlib import Path
import warnings

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks.clinch import SIDES,hinge,swing,fist
from checks.relay import accessories
from skeleton import forward,write_bvh

FPS = 30
T = np.arange(205)
# x, z, facing, pelvis height, spine pitch, lateral tilt
ROUTES = [
 [(0,-.62,-2.62,14,.78,10,0),(7,-.58,-2.51,20,.59,24,-6),
  (18,-.26,-1.52,13,.72,24,4),(26,-.08,-.83,4,.63,19,-7),
  (31,-.04,-.71,0,.66,21,6),(36,.23,-.81,22,.55,-6,-17),
  (45,.92,-.33,21,.65,25,-9),(52,1.05,.47,-8,.71,19,7),
  (61,.56,1.25,-20,.63,15,9),(67,.42,1.43,1,.71,23,-4),
  (73,.41,1.34,3,.56,-9,14),(80,.51,1.49,-3,.67,19,7),
  (87,.46,1.32,-16,.63,10,-14),(92,.40,1.28,-43,.49,29,-13),
  (96,.38,1.23,-26,.77,12,2),(101,.35,1.02,39,1,3,19),
  (106,.32,.81,128,1,-14,29),(110,.30,.64,175,1,-31,16),
  (116,.26,.39,206,.77,7,3),(120,.16,.18,219,.49,33,-14),
  (129,-.48,-.07,259,.69,20,-8),(137,-.91,.05,322,.61,14,7),
  (145,-.87,.42,361,.68,26,-7),(149,-.91,.34,365,.61,4,9),
  (155,-1.07,.52,370,.67,19,-10),(162,-1.36,.26,413,.59,8,-13),
  (171,-1.44,-.26,479,.67,17,-4),(180,-1.21,-.72,498,.57,28,7),
  (185,-1.02,-.83,504,.69,23,-5),(192,-1.17,-.69,472,.6,9,9),
  (204,-1.39,-.57,445,.76,9,-3)],
 [(0,.12,1.12,193,.76,9,0),(15,.05,.91,188,.65,17,-7),
  (24,.02,.43,184,.72,14,5),(30,.02,.39,184,.63,8,-7),
  (36,-.08,.22,166,.57,28,9),(44,-.21,-.31,138,.7,19,-8),
  (55,-.33,-.49,72,.61,13,5),(64,-.42,-.27,34,.72,14,8),
  (77,-.24,-.35,20,.63,21,-5),(91,.08,-.24,12,.74,13,7),
  (101,.24,-.62,5,.61,17,-4),(109,.29,-.62,0,.71,5,5),
  (113,.33,-.78,-9,.67,-26,14),(122,.46,-1.65,-18,.52,-13,9),
  (132,.39,-2.04,-36,.61,24,-8),(144,.04,-2.18,-28,.72,14,6),
  (159,-.14,-1.96,-32,.65,17,-9),(172,-.22,-1.55,-39,.69,18,4),
  (180,-.29,-1.4,-48,.64,25,8),(185,-.29,-1.57,-51,.62,-16,-12),
  (193,.21,-1.97,-49,.55,-28,7),(204,.63,-2.16,-56,.68,17,9)],
 [(0,2.52,2.26,-124,.76,12,5),(20,2.35,2.08,-131,.68,17,-6),
  (37,2.14,2.06,-137,.73,13,9),(49,1.88,2.45,-119,.64,18,4),
  (59,1.21,2.77,-148,.68,22,-7),(67,.54,2.62,-173,.61,12,7),
  (73,.43,2.42,-181,.63,26,-7),(80,.42,2.62,-179,.68,-13,8),
  (88,.67,2.96,-171,.56,-9,-4),(97,1.06,2.8,-154,.7,19,5),
  (111,1.34,2.18,-150,.67,13,-5),(124,.54,1.99,-155,.74,21,5),
  (135,-.34,1.82,-165,.62,24,7),(145,-.79,1.53,-175,.62,14,-7),
  (151,-.91,1.55,-176,.65,24,8),(156,-.88,1.67,-178,.65,-14,14),
  (164,-.62,2.28,-159,.56,-26,-4),(176,-.35,2.49,-162,.68,17,8),
  (193,-.11,1.87,-155,.66,19,-9),(204,.37,1.06,-132,.74,14,4)]]
# actor, peak, side (0 left), action
BLOWS = [(0,30,1,'cross'),(1,36,0,'cross'),(0,67,0,'jab'),(2,73,1,'cross'),
         (0,80,1,'cross'),(0,110,1,'kick'),(0,145,0,'jab'),(2,151,0,'jab'),
         (0,155,1,'cross'),(1,180,0,'jab'),(0,184,1,'cross')]
CLIPS = dict(advance=[1,24],exchange=[25,37],flank=[38,62],intercept=[63,85],
             load=[86,96],turn_kick=[97,116],land=[117,125],reverse=[126,141],
             combination=[142,160],pivot=[161,177],counter=[178,191],reset=[192,205])


def ramp(a,b):
    u = np.clip((T-a)/(b-a),0,1)
    return u*u*(3-2*u)


def pulse(f,before=5,after=6):
    return ramp(f-before,f)-ramp(f,f+after)


def footpath(actor,j,root,yaw):
    # Alternate planted contacts. Use the centre of the coming stance, not the
    # moving root, as the anchor. Transfer yaw only during swing.
    sign = 1-2*j
    def anchor(i):
        i = min(i,len(T)-1)
        angle = yaw[i]
        v = R.from_euler('Y',angle,degrees=True).apply([sign*.17,0,sign*.155])
        return np.array([root[i,0]+v[0],.065,root[i,2]+v[2]]),angle
    start,angle = anchor(0)
    position = np.tile(start,(len(T),1))
    heading = T*0.+angle
    swings = list(range(3+6*j,198,12))
    if actor==0:
        swings = [a for a in swings if a<90]+list(range(119+6*(1-j),198,12))
        swings.append(96)
    for a in sorted(swings):
        air = actor==0 and a==96
        b = 116 if air else min(a+6,204)
        end,theta = anchor(b+3)
        if not air and np.linalg.norm(start-end)<.13 and abs(theta-angle)<15:
            continue
        u = ramp(a,b)
        lift = np.sin(np.clip((T-a)/(b-a),0,1)*np.pi)**2
        position += u[:,None]*(end-start)
        heading += u*(theta-angle)
        position[:,1] += lift*min(.19,.045+.145*np.linalg.norm(start-end))
        start,angle = end,theta
    tilt = T*0.
    if actor==0:
        w = ramp(96,101)-ramp(111 if not j else 110,116)
        kick = pulse(110,5,5)*j
        local = np.column_stack((sign*(.19+.15*kick),-.43+.17*sign+.55*kick,.11+.74*kick))
        goal = root+R.from_euler('Y',yaw[:,None],degrees=True).apply(local)
        position += w[:,None]*(goal-position)
        heading += w*(yaw-heading)
        tilt = 17*w-42*kick
    return position,R.from_euler('YX',np.column_stack((heading,tilt)),degrees=True)


def pose(actor,spacing=()):
    route = np.array(ROUTES[actor])
    x,z,yaw,h,pitch,roll = PchipInterpolator(route[:,0],route[:,1:])(T).T
    for row in spacing:
        if row['actor']=='ABC'[actor]:
            start,end = row['start'],row['end']
            w = ramp(start-20,start-6)-ramp(end+6,end+23)
            x += w*row['delta'][0]
            z += w*row['delta'][1]
    if actor==0:
        u = np.clip((T-96)/20,0,1)
        flight = (T>=96)&(T<=116)
        h[flight] = (.77+4.905*(20/FPS)**2*u*(1-u))[flight]
    root = np.column_stack((x,h,z))
    feet = [footpath(actor,j,root,yaw) for j in range(2)]
    twist = 11*np.sin(.26*T+actor)
    for a,f,j,k in BLOWS:
        if a==actor and k!='kick':
            twist += (1-2*j)*(18*pulse(f-5,4,4)-32*pulse(f,4,6))
    if not actor:
        twist += 24*pulse(100,6,7)-23*pulse(111)
    def torso(a,b,c):
        return R.from_euler('YXZ',np.column_stack((yaw+twist*a,pitch*b,roll*c)),degrees=True)
    face,hip,spine,chest = torso(0,0,0),torso(.18,.24,.27),torso(.64,.63,.64),torso(1,1,1)
    neck,head = torso(.5,.53,.35),torso(.18,.3,.12)
    q = dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
             Neck=chest.inv()*neck,Head=neck.inv()*head)
    for (_,s),(ankle,_) in zip(SIDES,feet):
        off = hip.apply([s*.095,0,0])
        d = np.sum((ankle-root-off)[:,[0,2]]**2,axis=1)
        ceiling = ankle[:,1]-off[:,1]+np.sqrt(np.maximum(0,.858**2-d))
        grounded = ankle[:,1]<.066
        root[grounded,1] = np.minimum(root[grounded,1],ceiling[grounded])
    center = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    for j,(side,s) in enumerate(SIDES):
        top = root+hip.apply([s*.095,0,0])
        ankle,shoe = feet[j]
        knee,end = hinge(top,ankle,face.apply([s*.19,0,1]),.43,.43)
        thigh = hip*swing([0,-1,0],hip.inv().apply(knee-top))
        shin = thigh*swing([0,-1,0],thigh.inv().apply(end-knee))
        q[side+'UpLeg'],q[side+'Leg'] = hip.inv()*thigh,thigh.inv()*shin
        q[side+'Foot'],q[side+'ToeBase'] = shin.inv()*shoe,R.identity(len(T))
        shoulder = center+chest.apply([s*.195,.15,0])
        q[side+'Shoulder'] = R.identity(len(T))
        reach = sum((pulse(f,4,6) for a,f,b,k in BLOWS if a==actor and b==j and k!='kick'),T*0.)
        wind = sum((pulse(f-5,3,4) for a,f,b,k in BLOWS if a==actor and b==j and k!='kick'),T*0.)
        run = np.clip(np.hypot(np.gradient(x),np.gradient(z))*10,0,1)
        swingarm = s*np.sin((T+1)*np.pi/6)*run
        spread = pulse(106,11,11) if actor==0 else T*0.
        dx = s*(-.103+.07*wind+.24*spread)
        dy = .064+.068*swingarm+.05*np.sin(T*.33+j)-.2*wind-.15*spread
        dz = .265+.108*swingarm-.12*wind-.22*spread
        guard = np.column_stack((dx,dy,dz))
        guard += reach[:,None]*([-.17*s,.05,.53]-guard)
        target = shoulder+face.apply(guard)
        elbow,wrist = hinge(shoulder,target,face.apply([s*.65,-.91,-.5]),.29,.25)
        axis = [s,0,0]
        upper = chest*swing(axis,chest.inv().apply(elbow-shoulder))
        fore = upper*swing(axis,upper.inv().apply(wrist-elbow))
        q[side+'Arm'],q[side+'ForeArm'] = chest.inv()*upper,upper.inv()*fore
        q[side+'Hand'] = R.identity(len(T))
        q.update(fist(side,.74+.17*reach))
    return root,q,feet


def build(folder,spacing=()):
    folder.mkdir(parents=True,exist_ok=False)
    report = {}
    motion = {}
    for i,name in enumerate('ABC'):
        root,q,feet = pose(i,spacing)
        rig = accessories(root,q,i,turning=True)
        pts = forward(root,q,rig)
        np.savez(folder/(name+'.npz'),**pts)
        heading = q["Hips"].apply([0,0,1])
        yaw = np.unwrap(np.arctan2(heading[:,0],heading[:,2]))
        motion[name] = dict(hips_xyz_m=root.round(6).tolist(),yaw_rad=yaw.round(6).tolist(),
                            planted={side:(ankle[:,1]<.06501).tolist()
                                     for (side,_),(ankle,_) in zip(SIDES,feet)})
        support = []
        for (side,_),(ankle,_) in zip(SIDES,feet):
            planted = ankle[:,1]<.06501
            error = np.linalg.norm(pts[side+'Foot'][planted]-ankle[planted],axis=1)
            support.append(float(error.max()*1000))
        if max(support)>.1:
            raise ValueError(f"{name} support foot unreachable (mm): {support}")
        report[name] = dict(max_anchor_error_mm=support,travel_m=float(np.linalg.norm(
            np.diff(root[:,[0,2]],axis=0),axis=1).sum()))
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore',message='Gimbal lock detected.*')
            angles = np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in rig],axis=1)
        write_bvh(folder/(name+'.bvh'),root,angles,FPS,rig)
    (folder/'root_motion.json').write_text(json.dumps(dict(fps=FPS,axes='Y up, +Z forward',actors=motion)))
    (folder/'moves.json').write_text(json.dumps(dict(actors="ABC",frames=len(T),fps=FPS,
        clips=CLIPS,metrics=report,beats=[dict(actor="ABC"[i],frame=f+1,side=SIDES[j][0],move=k)
                                         for i,f,j,k in BLOWS]),indent=2))
    (folder/'clinch.flag').touch()
    (folder/'impacts.json').write_text('[]')
    print(report)


if __name__=='__main__':
    build(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv)>2 else ())
