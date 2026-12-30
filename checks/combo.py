"""Original 30 Hz sparring combination, Y up, forward +Z. Times are zero-based."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from skeleton import swing, write_bvh
from fingers import EXTENDED
from grip import fist

BONES = list(EXTENDED)

# frame, pelvis xyz, pelvis yaw, chest yaw, lean, side bend (degrees)
BODY = [
    (0,0,.845,0,-14,-26,7,0), (10,-.06,.79,-.045,-10,-16,10,-5),
    (17,.02,.81,.08,-21,-39,12,1), (20,.045,.82,.14,-23,-47,14,3),
    (25,.01,.79,.155,4,-10,9,0), (29,.04,.81,.20,8,32,12,-4),
    (32,.05,.82,.21,9,35,12,-5), (41,-.02,.80,.16,-6,-17,9,1),
    (50,-.12,.735,.10,0,15,19,18), (56,-.035,.677,.16,-11,-7,27,5),
    (63,.115,.735,.22,-18,-36,17,-15), (68,.1,.8,.21,4,-18,12,-8),
    (73,.04,.82,.225,23,37,9,5), (77,0,.8,.19,20,52,8,8),
    (86,-.055,.77,.12,-11,-19,4,2), (94,.04,.805,.26,-19,-36,10,-2),
    (100,.122,.865,.347,1,-15,-2,-6), (107,.15,.89,.42,-4,3,-14,-9),
    (111,.15,.89,.439,-3,9,-17,-9), (118,.14,.855,.38,-5,-14,-6,-5),
    (126,.04,.768,.245,-16,-33,14,4), (134,-.03,.8,.19,-12,-19,7,2),
    (143,.065,.78,.19,-22,-44,12,1), (151,.15,.73,.145,-7,-14,19,-10),
    (158,.182,.81,.115,15,34,10,-4), (162,.163,.84,.12,18,44,5,-3),
    (171,.115,.783,.055,-5,-8,9,4), (182,.04,.819,-.06,-18,-32,6,0),
    (192,.04,.845,-.06,-14,-26,7,0)]
# Each swing ends on a new contact. Intermediate knots shape the knee chamber.
STEPS = {
    'Left': [(.15,.06,.14), (10,[(14,.16,.135,.26),(18,.16,.06,.39)]),
             (134,[(139,.25,.145,.35),(144,.32,.06,.30)]),
             (170,[(176,.26,.16,.20),(182,.19,.06,.08)])],
    'Right': [(-.15,.06,-.14),(32,[(36,-.145,.138,-.04),(41,-.135,.06,.015)]),
              (93,[(99,-.08,.223,.325),(104,-.025,.357,.756),(109,-.002,.647,1.246),
                   (111,-.002,.64,1.238),(117,-.025,.337,.744),(123,-.112,.16,.24),
                   (126,-.14,.06,.06)]),
              (145,[(150,.00,.158,.00),(155,.026,.06,-.13)]),
              (162,[(166,-.04,.126,-.16),(170,-.11,.06,-.20)])]}
# Hand vectors are world-space, mirrored in X, upper arm then forearm.
GUARD = [.44,-.87,.46,-.35,.8,.75]
PUNCH = [.03,-.05,1,-.14,.02,1]
HOOK = [.85,-.1,.54,-.8,.05,.63]
HIGH = [.52,-.72,.55,-.31,.59,.84]
LOW = [.92,-.7,.04,.02,.05,1]
ARMS = {
    'Left': [(0,GUARD),(14,GUARD),(20,PUNCH),(21,PUNCH),(26,HIGH),(40,GUARD),
             (50,HIGH),(61,HIGH),(68,GUARD),(76,HIGH),(86,GUARD),(97,HIGH),
             (109,LOW),(122,GUARD),(137,GUARD),(143,PUNCH),(144,PUNCH),
             (151,HIGH),(163,HIGH),(174,GUARD),(192,GUARD)],
    'Right': [(0,HIGH),(21,HIGH),(26,[.49,-.87,.27,-.34,.68,.94]),(32,PUNCH),(33,PUNCH),(41,GUARD),
              (55,HIGH),(63,LOW),(68,HOOK),(74,[.18,.02,1,-1,.16,.28]),
              (78,[.06,.02,1,-1,.18,.18]),(86,GUARD),(98,LOW),(110,HIGH),
              (125,GUARD),(143,HIGH),(151,[.56,-1,.10,-.31,.18,1]),
              (157,[.23,-.49,.97,-.26,.83,.71]),(162,[.12,.29,1,-.31,.94,.58]),
              (171,HIGH),(192,HIGH)]}
HITS = {20:'jab',32:'cross',74:'hook',109:'front_kick',143:'step_jab',162:'uppercut'}


def combination():
    time = np.arange(BODY[-1][0]+1)
    def curve(rows):
        keys = np.array(rows, dtype=float)
        return PchipInterpolator(keys[:,0], keys[:,1:])(time)
    track = curve(BODY)
    root = track[:,:3]
    hip, chest, lean, tilt = track[:,3:].T
    angles = np.zeros((len(time),len(BONES),3))
    def put(bone, rotation):
        angles[:,BONES.index(bone)] = np.degrees(np.unwrap(rotation.as_euler('ZXY'),axis=0))
    def turn(y,x,z):
        return R.from_euler('YXZ',np.column_stack((y,x,z)),degrees=True)
    pelvis = turn(hip,lean*.15,tilt*.25)
    torso = turn(chest,lean,tilt)
    spine = turn(.52*hip+.48*chest,.56*lean,.55*tilt)
    neck = turn(.46*chest,.62*lean,.5*tilt)
    put('Hips',pelvis)
    put('Spine',pelvis.inv()*spine)
    put('Chest',spine.inv()*torso)
    put('Neck',torso.inv()*neck)
    put('Head',neck.inv()*turn(.08*chest,lean*.19+3,tilt*.15))
    contacts = []
    for side,s in [('Left',1),('Right',-1)]:
        arm = curve([(f,*v) for f,v in ARMS[side]])
        # The hips initiate. Delay elbow extension and compress the last
        # part of the reach without changing the planted foot timeline.
        strikes = [20,143] if s==1 else [32,74,162]
        for f in strikes:
            start = f-6
            u = np.clip((time-start)/6,0,1)
            for j in range(6):
                phase = u**((2.32 if f==32 else 2.66) if j<3 else 2.22)
                arm[:,j] = np.interp(time+6*(phase-u),time,arm[:,j])
        arm[:,::3] *= s
        reach = np.clip((arm[:,2]-.5)*2,0,1)
        shoulder = turn(-s*reach*13,reach*0,s*reach*7)
        put(side+'Shoulder',shoulder)
        axis = [s,0,0]
        upper = swing(axis,(torso*shoulder).inv().apply(arm[:,:3]))
        put(side+'Arm',upper)
        fore = swing(axis,(torso*shoulder*upper).inv().apply(arm[:,3:]))
        put(side+'ForeArm',fore)
        put(side+'Hand',R.from_euler('X',-s*reach[:,None]*14,degrees=True))

        # Brace each hand ahead of the strike, then ease back into guard.
        pulse = np.max([np.exp(-((time-f+1)/5)**4) for f in strikes],axis=0)
        for name,q in fist(side,.84+.16*pulse).items():
            put(name,q)

        pos,*steps = STEPS[side]
        ankle = np.tile(pos,(len(time),1))
        start = 0
        for end,knots in steps:
            contacts.append(dict(side=side,first=start+1,last=end+1))
            start = knots[-1][0]
            # Zero velocity at both planted boundaries.
            path = curve([(end-1,*pos),(end,*pos),*knots,(start+1,*knots[-1][1:])])
            ankle[end:start+1] = path[end:start+1]
            pos = knots[-1][1:]
            ankle[start:] = pos
        contacts.append(dict(side=side,first=start+1,last=len(time)))
        a = root+pelvis.apply([s*.095,0,0])
        ray = ankle-a
        distance = np.linalg.norm(ray,axis=1,keepdims=True)
        direction = ray/distance
        bend = np.column_stack((time*0,direction[:,2],-direction[:,1]))
        bend /= np.linalg.norm(bend,axis=1,keepdims=True)
        half = np.minimum(distance*.5,.4298)
        mid = direction*half
        offset = bend*np.sqrt(.43**2-half**2)
        down = [0,-1,0]
        thigh = swing(down,pelvis.inv().apply(mid+offset))
        shin = swing(down,thigh.inv().apply(pelvis.inv().apply(mid-offset)))
        put(side+'UpLeg',thigh)
        put(side+'Leg',shin)
        pitch = np.zeros(len(time))
        if side=='Right':
            pitch = curve([(0,0),(93,0),(101,13),(109,-46),(111,-46),(119,12),(126,0),(192,0)])[:,0]
        put(side+'Foot',(pelvis*thigh*shin).inv()*R.from_euler('X',pitch[:,None],degrees=True))
    return root,angles,contacts


if __name__=='__main__':
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=False)
    root,angles,contacts = combination()
    write_bvh(folder/'motion.bvh',root,angles,30,EXTENDED)
    settings = dict(dynamic=True,foot_lock=True,combat=True,contacts=contacts,
                    speed_events=[dict(frame=f+1,move=name) for f,name in HITS.items()])
    (folder/'quality.json').write_text(json.dumps(settings,indent=2),encoding='utf8')
