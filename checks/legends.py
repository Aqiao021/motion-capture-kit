"""Original fantasy sword skills. Units in metres, shared Y-up coordinates at 30 Hz."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as R
from checks.stunt import hinge, unit
from grip import fist
from skeleton import swing, forward


def curve(t, *keys):
    data=np.asarray(keys,float)
    return PchipInterpolator(data[:,0],data[:,1:],extrapolate=False)(
        np.clip(t,data[0,0],data[-1,0])).squeeze()


def ease(t,a,b):
    x=np.clip((t-a)/(b-a),0,1)
    return x*x*(3-2*x)


def pose(t,body,right,left,*,blade=None,catch=False,stance=.16):
    """Two-stage spine lead, two-link IK and wrist orientation independent of forearm."""
    n=len(t)
    h,z,yaw,pitch=curve(t,*body).T
    zero=t*0.
    root=np.column_stack((zero,h,z))
    def turn(scale,bend):
        return R.from_euler('YX',np.column_stack((yaw*scale,pitch*bend)),degrees=True)
    hip=turn(.44,.18)
    spine=turn(.73,.62)
    chest=turn(1,1)
    neck=turn(.48,.64)
    q=dict(Hips=hip,Spine=hip.inv()*spine,Chest=spine.inv()*chest,
           Neck=chest.inv()*neck,Head=neck.inv()*turn(.13,.38))
    # Both feet stay in their stance until an explicit root travel curve is added.
    for s in (1,-1):
        dx,dy,dz=hip.apply([s*.095,0,0]).T
        ceiling=.062-dy+np.sqrt(np.maximum(0,.858**2-(dx-s*stance)**2-(z+dz+s*.20)**2))
        root[:,1]=np.minimum(root[:,1],ceiling)
    center=root+hip.apply([0,.16,0])+spine.apply([0,.18,0])
    weapon=None
    for side,s,path in [('Right',-1,right),('Left',1,left)]:
        axis=[s,0,0]
        top=root+hip.apply([s*.095,0,0])
        ankle=np.tile([s*stance,.062,-s*.20],(n,1))
        knee,end=hinge(top,ankle,np.tile([s*.35,0,1.],(n,1)),.43,.43)
        thigh=swing([0,-1,0],hip.inv().apply(knee-top))
        shin=swing([0,-1,0],(hip*thigh).inv().apply(end-knee))
        q[side+'UpLeg']=thigh
        q[side+'Leg']=shin
        q[side+'Foot']=(hip*thigh*shin).inv()
        q[side+'ToeBase']=R.identity(n)
        q[side+'Shoulder']=R.identity(n)
        shoulder=center+chest.apply([s*.195,.15,0])
        target=curve(t,*path)
        elbow,wrist=hinge(shoulder,target,np.tile([s*.83,-1,-.6],(n,1)),.29,.25)
        upper=swing(axis,chest.inv().apply(elbow-shoulder))
        lower=swing(axis,(chest*upper).inv().apply(wrist-elbow))
        q[side+'Arm']=upper
        q[side+'ForeArm']=lower
        fore=chest*upper*lower
        if blade is not None and s<0:
            az,el=curve(t,*blade).T
            sword=R.from_euler('YX',np.column_stack((az,-el)),degrees=True)
            hand=sword*R.from_euler('Z',90,degrees=True)
            base=wrist+hand.apply([-.055,-.02,.105])
            weapon=np.stack((base,base+sword.apply([0,0,.81])),axis=1)
            pressure=zero+.88
        elif catch:
            # Fingers point up; palms close on opposite sides of the same blade.
            hand=R.from_euler('Z',zero[:,None]+90*s,degrees=True)*R.from_euler('X',180,degrees=True)
            pressure=zero+.05
        else:
            hand=fore
            pressure=.16+.45*np.clip((1.22-target[:,1])*3,0,1)
        q[side+'Hand']=fore.inv()*hand
        q.update(fist(side,pressure))
    return root,q,weapon


def move(actor,offset):
    root,q,rod=actor
    return root+offset,q,None if rod is None else rod+offset[:,None,:]


def caster(t):
    return pose(t,[(0,.78,0,-16,6),(17,.61,-.09,-38,19),(41,.82,0,-7,-5),
                   (55,.77,.02,5,4),(64,.63,.18,36,21),(78,.68,.11,19,14),(111,.78,0,-12,6)],
                [(0,-.35,1.04,.3),(17,-.43,.74,.12),(34,-.46,1.47,.07),(47,-.12,1.83,.19),
                 (56,-.19,1.66,.25),(64,-.04,1.27,.84),(82,-.14,1.15,.63),(111,-.35,1.04,.3)],
                [(0,.24,1.25,.32),(17,.09,1.07,.37),(39,.61,1.48,.15),(55,.48,1.25,.34),
                 (64,.58,.91,-.11),(82,.42,1.04,.12),(111,.24,1.25,.32)])


def flight(t):
    a=pose(t,[(0,.73,0,-22,9),(17,.55,-.06,-32,29),(32,.77,.03,-16,6),(55,.68,.09,21,16),
              (75,.75,.01,-16,8),(95,.55,.10,12,31),(113,.76,0,-18,5)],
             [(0,-.36,1,.25),(17,-.48,.7,.02),(34,-.72,1.23,0),(58,-.4,1.32,.52),
              (75,-.72,1.28,.12),(95,-.48,.79,.28),(113,-.34,1,.23)],
             [(0,.25,1.1,.31),(17,.26,1.04,.44),(34,.71,1.22,.08),(58,.67,.98,-.13),
              (75,.36,1.47,.39),(95,.31,1.16,.4),(113,.25,1.1,.31)],stance=.038)
    x=curve(t,(0,0),(23,0),(49,.56),(75,-.48),(97,0))
    offset=np.column_stack((x,curve(t,(0,0),(17,0),(38,1.18),(53,.88),(72,1.34),(96,0)),
                            curve(t,(0,-2.6),(17,-2.6),(53,-.16),(95,2.6))))
    root,q,_=move(a,offset+[0,.054,0])
    deck=offset+[0,.038,0]
    return root,q,np.stack((deck-[0,0,.58],deck+[0,0,.89]),axis=1)


def cuts(t,quick):
    right=[(0,.16,.98,.28),(13,.23,.87,.22),(22,.23,.89,.24),(28,-.47,1.38,.55),
           (34,-.58,1.42,.19),(44,-.44,1.62,.18),(50,.32,1.08,.57),
           (57,.37,.98,.38),(68,-.13,1.75,.13),(74,-.16,.86,.74),(82,-.19,.79,.58),(102,-.34,1,.22)]
    blade=[(0,177,-17),(22,175,-19),(25,70,-5),(28,-23,14),(35,-85,30),
           (44,-92,50),(50,35,-18),(57,76,-22),(68,-15,103),(74,-6,-23),(84,-4,-32),(102,-14,56)]
    body=[(0,.76,0,-28,8),(15,.59,-.08,-53,23),(22,.58,-.07,-54,22),(29,.66,.17,37,13),
          (36,.71,.08,49,8),(44,.64,-.05,56,9),(51,.63,.14,-39,19),(60,.72,0,-43,12),
          (67,.81,-.04,-11,-4),(74,.57,.19,25,29),(84,.61,.1,20,21),(102,.76,0,-6,5)]
    left=[(0,.31,1.04,.14),(22,.32,.94,.15),(30,.39,.93,-.16),(43,.32,1.2,.3),
          (52,.58,1.35,.13),(67,.19,1.52,.37),(74,.51,.83,-.04),(102,.31,1.1,.23)]
    if quick:
        for arr,last in [(right,(-.35,1,.23)),(blade,(-17,55)),(body,(.76,0,-6,6)),(left,(.31,1.13,.23))]:
            arr[:]=[k for k in arr if k[0]<=36]
            arr.extend([(49,*arr[-1][1:]),(68,*last)])
    a=pose(t,body,right,left,blade=blade)
    travel=2.5*ease(t,22,29)-1.25 if quick else sum(1.05*ease(t,f-4,f+2) for f in (28,50,74))-1.57
    # The planted foot must leave the floor before a burst of root travel.
    hops=[(22,29)] if quick else [(f-4,f+2) for f in (28,50,74)]
    lift=sum(.10*np.sin(np.pi*np.clip((t-start)/(end-start),0,1)) for start,end in hops)
    for side,sign in [('Left',1),('Right',-1)]:
        q=a[1]
        key=side+'Leg'
        q[key]=q[key]*R.from_euler('X',(lift*(2.9 if sign==1 else .6))[:,None])
    return move(a,np.column_stack((t*0,lift,travel)))


def catch(t):
    attacker=pose(t,[(0,.76,0,-18,7),(15,.64,-.09,-39,17),(26,.67,.15,18,16),
                    (31,.62,.18,22,18),(50,.65,.15,20,16),(56,.73,-.10,-26,-8),(80,.77,0,-12,6)],
        [(0,-.3,1.12,.31),(15,-.34,1.32,.08),(26,-.02,1.265,.59),(50,-.02,1.265,.59),
         (57,-.46,1.45,.21),(80,-.3,1.12,.31)],
        [(0,.24,1.3,.34),(17,.08,1.32,.39),(28,.56,.87,-.10),(50,.45,1,.12),(80,.24,1.3,.34)],
        blade=[(0,-10,50),(15,14,12),(26,0,0),(50,0,0),(59,-52,64),(80,-10,50)])
    hands=lambda s:[(0,s*.27,1.19,.25),(18,s*.45,1.26,.35),(23,s*.19,1.16,.415),
                    (26,s*.034,1.16,.415),(50,s*.034,1.16,.415),(57,s*.38,1.37,.36),(80,s*.27,1.19,.25)]
    r,q,_=pose(t,[(0,.76,0,5,5),(20,.68,0,0,8),(26,.69,0,0,10),(35,.63,-.06,0,9),
                  (48,.64,-.04,0,8),(54,.74,.09,0,16),(80,.76,0,5,5)],hands(-1),hands(1),catch=True)
    q['Hips']=R.from_euler('Y',180,degrees=True)*q['Hips']
    return [move(attacker,np.tile([0,0,-.83],(len(t),1))), (r*[-1,1,-1]+[0,0,.83],q,None)]


SPECS={
    'myriad':('万剑归宗',112,[(17,'沉身'),(41,'起阵'),(64,'齐发'),(89,'剑阵消散')],[(60,89,'volley')]),
    'ride':('踏剑飞行',114,[(17,'起飞'),(38,'御风'),(72,'掠空'),(96,'落剑')],[(17,96,'flight')]),
    'echo':('残影连斩',103,[(28,'横斩'),(50,'返斩'),(74,'落斩')],[(25,30,'cut'),(47,52,'cut'),(71,76,'cut')]),
    'catch':('空手接白刃',81,[(15,'蓄势'),(26,'合掌接刃'),(50,'震开'),(57,'撤剑')],[(26,50,'catch')]),
    'draw':('拔刀瞬斩',69,[(13,'伏身'),(22,'拔刀'),(28,'瞬斩'),(49,'收势')],[(24,29,'cut')]),
    'ward':('剑气护体',112,[(17,'凝气'),(31,'护体'),(42,'挡剑'),(57,'偏转'),(72,'反震'),(96,'散气')],[(31,88,'guard')])
}


def skills():
    for key,(title,count,events,_) in SPECS.items():
        t=np.arange(count)
        if key=='catch':
            actors=catch(t)
        elif key=='ride':
            actors=[flight(t)]
        elif key in ('echo','draw'):
            actors=[cuts(t,key=='draw')]
        else:
            a=caster(t)
            if key=='ward':
                twist=R.from_euler('Y',(26*np.sin(t*.18)*ease(t,25,34)*(1-ease(t,80,99)))[:,None],degrees=True)
                a[1]['Chest']=a[1]['Chest']*twist
            actors=[a]
        yield key,title,actors,events

def effects(key,count,actors):
    if key not in SPECS:
        return None
    t=np.arange(count)
    fx=dict(version=1,windows=[dict(first=a,last=b,kind=k) for a,b,k in SPECS[key][3]],
            cancelFrom=SPECS[key][3][-1][1]+1,blades=[])
    def sword(origin,axis,length,first,last):
        fx['blades'].append(dict(first=first,last=last,
            points=np.stack((origin,origin+length*unit(axis)),axis=1).round(5).tolist()))
    if key=='myriad':
        for j in range(24):
            u=j%12
            layer=j//12
            a=2*np.pi*(u+.5*layer)/12+.66*ease(t,10,61)
            b=ease(t,12+u,40+u)
            launch=60+layer*6+u%4
            v=ease(t,launch,launch+19)
            radius=(.3+b*(1.05+.43*layer))*(1-.87*ease(v,.45,1))
            x=radius*np.cos(a)
            y=2.14+radius*np.sin(a)-.46*ease(v,.45,1)
            z=-.86-.34*layer+4*v
            origin=np.column_stack((x,y,z))
            direction=np.column_stack((-.34*x,1-b-.38*(y-1.65),.2+b+v))
            sword(origin,direction,.75,12+u,launch+19)
    if key=='ward':
        center=np.tile([0.,1.,0.],(count,1))
        radius=1.04*ease(t,17,31)*(1-ease(t,88,96))
        fx['shield']=dict(center=center.tolist(),radius=radius.round(5).tolist())
        for j,hit in enumerate([42,57,72]):
            entry=unit(np.tile([(-1)**j*.35,.33-j*.21,1.],(count,1)))
            distance=1.04+1.82*(1-ease(t,hit-13,hit))+2*ease(t,hit,hit+13)
            tip=center+distance[:,None]*entry
            away=R.from_euler('Y',((65-j*53)*ease(t,hit,hit+13))[:,None],degrees=True).apply(entry)
            sword(tip+.72*away,-away,.72,hit-13,hit+13)
    if key=='echo':
        fx['echoes']=[dict(frame=f,until=f+10,actor='A') for k in [28,50,74] for f in (k-5,k-2)]
    if key=='ride':
        fx['mount']=dict(actor='A',width=.24,thickness=.032)
    if key=='catch':
        fx['contact']=dict(source='A',target='B',joints=['LeftHand','RightHand'],first=26,last=50)
    if key=='draw':
        root,_,weapon=actors[0]
        sheath=weapon.copy()
        sheath[23:]=weapon[22]+(root[23:]-root[22])[:,None,:]
        fx['sheath']=sheath.round(5).tolist()
    return fx
