"""One shared prop, staged close exchange and fall. Metres, 30 Hz, zero-based keys."""
import sys
import json
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from checks.strike import T, path, hinge, swing, fist, build, SIDES

JOIN, DROP = 57,81
# Both hands follow the same rigid handle during the struggle.
def weapon():
    x,y,z,p = path([(0,-.29,1.13,.75,132),(10,-.33,1.32,.83,108),
        (16,-.25,1.58,.64,91),(21,-.19,1.22,.22,161),(24,-.21,1.16,.17,169),
        (31,-.39,.87,.35,198),(36,-.37,1.05,.48,172),(41,-.35,1.4,.16,124),
        (46,-.32,1.19,.21,150),(51,-.28,1.23,.12,128),(57,-.25,1.27,.02,104),
        (62,-.32,1.1,-.08,85),(67,-.22,1.34,.09,112),(70,-.24,1.3,.08,108),
        (76,-.36,1.04,-.07,79),(81,-.30,1.19,-.09,64),(86,-.47,1.38,-.32,55),
        (93,-.52,.93,-.55,-14),(99,-.47,.86,-.51,-25),(104,-.255,1.09,-.29,5),
        (107,-.267,1.32,-.07,34),(111,-.38,1.42,-.16,66),(119,-.39,1.14,-.3,26),
        (132,-.47,.85,-.31,-16),(141,-.46,.91,-.28,-12)])
    # Local +Z is blade direction.
    return np.column_stack((x,y,z)),R.from_euler('X',-p[:,None],degrees=True)*R.from_euler('Z',90,degrees=True)


def blend(a,b):
    t = np.clip((T-a)/(b-a),0,1)
    return t*t*(3-2*t)


def legs(actor,j):
    starts = [[(.12,-.86),(-.16,-1.35)],[(-.14,.83),(.16,1.37)]]
    steps = [[[(10,18,.59,-.66),(32,39,.29,-.31),(85,92,.21,-.56),(100,106,.18,-.26)],
              [(19,28,.19,-.98),(43,50,-.16,-.73),(81,88,-.21,-1.06),(108,115,-.15,-.83)]],
             [[(14,20,-.15,.43),(40,46,-.16,.25),(86,93,-.18,.47),(114,122,-.31,.99),(125,132,-.34,.90)],
              [(24,31,.17,1.01),(48,54,.18,.79),(88,98,.23,1.18),(108,115,.34,1.34),(120,134,.23,1.11)]]]
    x,z = starts[actor][j]
    pos = np.tile([x,.065,z],(len(T),1))
    for a,b,xx,zz in steps[actor][j]:
        pos += blend(a,b)[:,None]*[xx-x,0,zz-z]
        pos[:,1] += .1*np.sin(np.pi*np.clip((T-a)/(b-a),0,1))**2
        x,z = xx,zz
    if actor:
        # One heel plants through the collapse, the other leg kicks up on impact.
        if j == 0:
            pos[:,1] += .04*blend(121,126)+.20*(blend(123,128)-blend(128,135))
        else:
            pos[:,1] += .034*blend(122,130)-.10*np.sin(np.pi*np.clip((T-120)/14,0,1))**2
    return pos


BODY = [
 [(0,0,.77,-1.12,8,-14,0),(9,-.035,.65,-1.1,17,-24,-5),
  (13,.035,.59,-1.04,9,-4,-12),(17,.245,.66,-.99,5,55,-19),
  (20,.415,.635,-.935,14,79,-11),(23,.46,.535,-.84,23,72,1),
  (26,.416,.55,-.775,25,45,10),
  (31,.27,.68,-.77,21,8,8),(39,.15,.68,-.59,14,30,6),
  (43,.17,.59,-.55,-6,11,-14),(51,.04,.71,-.54,19,29,6),
  (57,0,.69,-.51,14,24,4),(62,-.045,.57,-.58,21,46,12),
  (67,.025,.715,-.46,19,16,-5),(71,.036,.7,-.47,20,20,-6),
  (76,-.06,.56,-.54,25,37,13),(81,-.04,.62,-.57,17,40,11),
  (88,0,.74,-.76,1,-19,-8),(96,0,.62,-.83,15,-36,-14),
  (103,0,.71,-.69,18,2,-6),(107,-.04,.59,-.645,26,39,9),
  (112,0,.66,-.53,21,32,8),(124,0,.73,-.58,11,4,2),(141,0,.76,-.57,7,-14,-2)],
 [(0,0,.77,1.12,9,9,0),(13,0,.67,1.14,14,28,8),(21,0,.65,.8,26,-29,-11),
  (26,0,.67,.74,23,-32,-10),(34,0,.74,.75,11,21,7),(42,0,.64,.63,21,-24,-8),
  (49,0,.69,.57,14,11,2),(57,0,.715,.50,16,-18,-7),(62,.04,.61,.44,23,-30,-8),
  (67,0,.72,.55,9,-14,6),(73,0,.68,.54,13,-8,2),(78,0,.58,.43,29,-31,-10),
  (82,0,.64,.44,26,-28,-6),(88,.02,.72,.65,-9,17,12),
  (98,0,.69,.81,15,-11,-4),(106,0,.69,.72,16,-13,-6),
  (109,.035,.665,.78,-13,20,7),(112,.09,.70,.95,-31,33,12),
  (116,.16,.62,1.20,-19,22,16),(119,.19,.49,1.36,-7,7,19),
  (122,.18,.305,1.51,-23,-12,23),(124,.14,.153,1.60,-43,-19,18),
  (126,.092,.165,1.65,-65,-14,11),(128,.04,.142,1.68,-85,-6,4),
  (130,.005,.158,1.69,-80,0,-3),(133,-.007,.136,1.70,-84,4,-5),
  (137,.006,.133,1.708,-86,3,-3),(141,.012,.132,1.71,-85,2,-2)]]


def motion(actor):
    x,y,z,p,yaw,r = path(BODY[actor])
    face = R.from_euler('Y',180*actor,degrees=True)
    fall = blend(111,128) if actor else T*0
    def rot(a,b,c):
        return face*R.from_euler('YXZ',np.column_stack((yaw*a,p*b,r*c)),degrees=True)
    hip,spine,chest = rot(.58,.27+.73*fall,.35),rot(.78,.61+.39*fall,.63),rot(1,1,1)
    neck,head = rot(.5,.44+.56*fall,.45),rot(.15,.25+.71*fall,.15)
    if not actor:
        # Let the ribs clear the attack first. Keep the gaze on the opponent.
        slip = blend(10,18)-blend(19,30)
        hip = rot(.58-.31*slip,.27,.35)
        spine = rot(.78-.11*slip,.61,.63)
        head = face*R.from_euler('YXZ',np.column_stack((yaw*.15-31*slip,
                    p*.25+9*slip,r*.15-7*slip)),degrees=True)
    else:
        # Keep the chin off the floor as the shoulders catch up to the hips.
        tuck = 27*(blend(112,122)-blend(126,135))+6*(blend(130,133)-blend(133,141))
        head = head*R.from_euler('X',tuck[:,None],degrees=True)
        neck = neck*R.from_euler('X',.53*tuck[:,None],degrees=True)
    root = np.column_stack((x,y,z))
    q = dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
             Neck=chest.inv()*neck,Head=neck.inv()*head)
    for j,(_,s) in enumerate(SIDES):
        off = hip.apply([s*.095,0,0])
        target = legs(actor,j)
        dist = ((target-root-off)[:,[0,2]]**2).sum(1)
        root[:,1] = np.minimum(root[:,1],target[:,1]-off[:,1]+np.sqrt(np.maximum(0,.859**2-dist)))
    center = root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    handle,orient = weapon()
    for j,(side,s) in enumerate(SIDES):
        top = root+hip.apply([s*.095,0,0])
        ankle = legs(actor,j)
        pole = face.apply(np.column_stack((s*.21+0*T,fall*1.6,1-.95*fall)))
        knee,end = hinge(top,ankle,pole,.43,.43)
        thigh = hip*swing([0,-1,0],hip.inv().apply(knee-top))
        shin = thigh*swing([0,-1,0],thigh.inv().apply(end-knee))
        q[side+'UpLeg'],q[side+'Leg'] = hip.inv()*thigh,thigh.inv()*shin
        if actor:
            lift = blend(119,127) if not j else blend(122,132)
            foot = R.from_euler('YX',np.column_stack((s*lift*29,(-76 if not j else -42)*lift)),degrees=True)
        else:
            pivot = (blend(10,18)-blend(32,39)) if not j else (blend(19,27)-blend(43,50))
            foot = R.from_euler('Y',(pivot*(42 if not j else 16))[:,None],degrees=True)
        q[side+'Foot'] = shin.inv()*face*foot
        q[side+'ToeBase'] = R.identity(len(T))
        shoulder = center+chest.apply([s*.195,.15,0])
        q[side+'Shoulder'] = R.identity(len(T))
        weapon_arm = actor!=j
        w = 0*T
        reach = (.29-.2*fall)
        rest = shoulder+face.apply(np.column_stack((s*(.13+.33*fall),(.04+.105*np.cos(T*.23+j))*(1-fall)+.04*fall,reach)))
        if weapon_arm:
            w = 1-blend(DROP,DROP+6) if actor else blend(47,JOIN)
            offset = .0 if actor else -.14
            goal = handle+orient.apply([-s*.054,.03,offset])
            rest[:,0] -= .12
            if not actor:
                rest[:,1] -= .41*(blend(37,49)-blend(55,59))
                rest[:,0] -= .16*(blend(37,49)-blend(55,59))
            target = rest+(goal-rest)*w[:,None]
            if not actor:
                target[:,2] -= .105*(blend(48,54)-blend(54,57))
        else:
            touch = blend(29,39)-blend(42,48)+blend(51,56)-blend(75,80)
            target = rest+(np.column_stack((.105+0*T,1.07+.045*np.sin(.4*T),(.146 if actor else -.146)+.04*np.sin(.35*T)))-rest)*touch[:,None]
        if actor:
            # Separate balance reach, brace and delayed recovery of the free arm.
            points = ([(108,-.25,1.12,.4),(113,-.53,1.42,.91),(118,-.45,.91,1.51),
                       (124,-.385,.138,1.84),(128,-.47,.12,1.93),(134,-.54,.11,1.98),(141,-.55,.103,2.01)]
                      if j == 0 else
                      [(108,.26,1.16,.36),(114,.59,1.29,.94),(119,.67,1.12,1.28),
                       (124,.54,.87,1.69),(129,.32,.50,1.98),(134,.41,.28,2.13),(141,.49,.17,2.12)])
            target += (np.array(path(points)).T-target)*blend(107,114)[:,None]
        else:
            guard = blend(10,17)-blend(21,31)
            target += guard[:,None]*([.07,.09,-.15] if j else [-.16,-.15,.085])
        pole = face.apply(np.column_stack((s*(.97+fall),-.86+1.76*fall,-.36+T*0)))
        elbow,wrist = hinge(shoulder,target,pole,.29,.25)
        axis = [s,0,0]
        upper = chest*swing(axis,chest.inv().apply(elbow-shoulder))
        fore = upper*swing(axis,upper.inv().apply(wrist-elbow))
        q[side+'Arm'],q[side+'ForeArm'] = chest.inv()*upper,upper.inv()*fore
        q[side+'Hand'] = R.from_rotvec((fore.inv()*orient).as_rotvec()*w[:,None])
        pressure = .35+.3*np.sin(.22*T+j)**2
        if weapon_arm:
            pressure = .8-.7*blend(77,83) if actor else .6-.53*blend(45,54)+.74*blend(54,59)
        q.update(fist(side,pressure*(1-.75*fall)))
        if weapon_arm:
            grip = wrist+(fore*q[side+'Hand']).apply([s*.054,-.03,0])
    return root,q,grip


if __name__=='__main__':
    out = Path(sys.argv[1])
    grips = build(out,motion,[],turning=True)
    handle,rot = weapon()
    errors = [np.linalg.norm(grips[0]-(handle+rot.apply([0,0,-.14])),axis=1)[JOIN:],
              np.linalg.norm(grips[1]-handle,axis=1)[:DROP+1]]
    print('Max hand error',[(a.max(),a.argmax()) for a in errors])
    (out/'clinch.flag').touch()
    (out/'weight.json').write_text('{}')
    (out/'disarm.json').write_text(json.dumps(dict(shared=True,catch=JOIN+1,release=DROP+1,counter=108,
        before='B.LeftHand',after='A.RightHand',offset=-.14)))
