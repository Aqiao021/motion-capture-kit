"""Coordinated 30 Hz sword rehearsal for the compact Hair/Coat combat rigs."""
from pathlib import Path
import json, struct
import numpy as np
from scipy.spatial.transform import Rotation as R
from scipy.interpolate import PchipInterpolator
from checks.stunt import hinge
from skeleton import swing, unit
from checks.encircle_export import write

T = np.arange(151)
UP = np.array([0.,1.,0.])
LENGTH = .565
# incoming actor, receiver, event (zero-based)
BEATS = [(21,1,0,'bind'), (36,0,1,'bind'), (56,2,0,'bind'),
         (70,0,2,'hit'), (94,1,0,'bind'), (105,0,1,'bind'),
         (118,1,0,'bind'), (130,0,1,'hit')]


def curve(rows):
    x = np.array(rows,float)
    return PchipInterpolator(x[:,0],x[:,1:],axis=0)(T).squeeze()


def ease(t,n):
    u = np.clip((T-t)/n,0,1)
    return u*u*(3-2*u)


def beat(t,a,b):
    return ease(t-a,a)-ease(t,b)


def lag(signal,limit):
    # Underdamped response to acceleration with two half-steps per sample.
    out = []
    x = v = 0.
    for target in signal:
        for _ in range(2):
            v += (.115*(target-x)-.23*v)
            x += v
        out.append(limit*np.tanh(x/limit))
    return np.array(out)


def read(path):
    raw = Path(path).read_bytes()
    size = struct.unpack_from('<I',raw,12)[0]
    g = json.loads(raw[20:20+size])
    rest = {}
    for i in g['skins'][0]['joints']:
        node = g['nodes'][i]
        if ('matrix' in node or not np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1])
                or not np.allclose(node.get('scale',[1]*3),1)):
            raise ValueError('Expected aligned combat rig at rest')
        rest[node['name']] = np.array(node['translation'])
    return g,bytearray(raw[28+size:]),rest


def body(i,d):
    yaw = [curve([(0,-24),(31,-41),(39,-29),(51,39),(70,43),(80,14),
                  (92,-45),(108,-32),(119,-47),(132,-36),(150,-19)]),
           T*0.+141,T*0.-141][i]
    face = R.from_euler('Y',yaw[:,None],degrees=True)
    forward = face.apply([0,0,1])
    right = face.apply([-1,0,0])
    advance = T*0.
    tilt = 6+2*np.sin(T*.25+i)
    twist = 5*np.sin(T*.19+i)
    sink = .008*np.sin(T*.32+i)
    recoil = T*0.
    for t,a,b,kind in BEATS:
        if i==a:
            advance += .057*beat(t,6,8)-.026*beat(t-6,6,4)
            tilt += 11*beat(t,6,7)
            twist += 23*beat(t,5,6)-20*beat(t-6,5,5)
        if i==b:
            hit = kind=='hit'
            w = beat(t+3,3,13 if hit else 7)
            recoil += w*(1 if hit else .28)
            tilt -= (34 if hit else 12)*w
            twist -= (23 if hit else 13)*w
            sink += (.067 if hit else .022)*beat(t+6,5,11)
    travel = [.12*ease(6,15)+.09*ease(54,15)+.09*ease(114,16),
              .33*ease(2,17)-.24*ease(39,12)+.24*ease(75,17)-.34*ease(131,15),
              .45*ease(28,26)-.39*ease(71,17)][i]
    base = forward[:1]*([0,-1.47,-1.66][i]+travel[:,None])
    if i==0:
        base = np.column_stack((-.08*ease(6,15)+.18*ease(39,15)-.22*ease(77,16),T*0.,travel*.55))
    root = base+forward*(advance-.074*recoil)[:,None]+(.438-sink)[:,None]*UP
    hip = face*R.from_euler('Y',(.2*twist)[:,None],degrees=True)
    chest = face*R.from_euler('YXZ',np.c_[twist,tilt,6*np.sin(T*.28+i)],degrees=True)
    q = {'Hips':hip,'Spine':hip.inv()*chest,'Head':chest.inv()*face}
    feet = {}
    steps = [[(5,21),(37,55),(62,72),(76,94),(117,132)],
             [(1,20),(38,52),(74,93),(130,148)],[(27,55),(70,90)]][i]
    for j,s in enumerate(('R','L')):
        target = base+face.apply([(.089 if j else -.089),.057,(-.098 if j else .098)])
        p = np.tile(target[0],(len(T),1))
        angle = yaw[0]+T*0.
        for k,(a,b) in enumerate(steps):
            mid = (a+b)//2
            start,end = (a,mid) if j==k%2 else (mid,b)
            w = ease(start,end-start)
            p += w[:,None]*(target[b]-p[start])+(.058*4*w*(1-w))[:,None]*UP
            angle += w*(yaw[b]-angle[start])
        feet[s] = p, R.from_euler('Y',angle[:,None],degrees=True)
        off = hip.apply(d['Thigh_'+s])
        span = sum(np.linalg.norm(d[n+s]) for n in ('Knee_','Foot_'))-.001
        dist = np.sum((p-root-off)[:,[0,2]]**2,1)
        root[:,1] = np.minimum(root[:,1],p[:,1]-off[:,1]+np.sqrt(np.maximum(0,span**2-dist)))
    errors = []
    for s,(p,shoe) in feet.items():
        top = root+hip.apply(d['Thigh_'+s])
        end = limb(d,q,hip,top,p,forward+(.26 if s=='R' else -.26)*right,s,False,shoe)
        support = (p[:,1]<.05701)
        errors.extend(np.linalg.norm(np.diff(end,axis=0),axis=1)[support[1:]&support[:-1]])
    spine = root+hip.apply(d['Spine'])
    accel = np.gradient(np.gradient(spine,axis=0),axis=0)*900
    for name,strength in [('Hair',1.),('Coat',.68)]:
        pitch = lag((accel*forward).sum(1)*1.3+np.gradient(tilt)*3,23)*strength
        sway = lag(-np.gradient(yaw+twist)*3+(accel*right).sum(1),27)*strength
        q[name] = R.from_euler('XZ',np.c_[pitch,sway],degrees=True)
    return dict(root=root,q=q,face=face,chest=chest,spine=spine,slip=max(errors)*1000,
                shoulder=spine+chest.apply(d['Arm_R']),forward=forward,right=right)


def limb(d,q,parent,top,goal,pole,s,arm,orientation):
    a,b,c = [k+'_'+s for k in (('Arm','Elbow','Hand') if arm else ('Thigh','Knee','Foot'))]
    mid,end = hinge(top,goal,pole,np.linalg.norm(d[b]),np.linalg.norm(d[c]))
    q[a] = swing(d[b],parent.inv().apply(mid-top))
    upper = parent*q[a]
    q[b] = swing(d[c],upper.inv().apply(end-mid))
    q[c] = (upper*q[b]).inv()*orientation
    return top+upper.apply(d[b])+(upper*q[b]).apply(d[c])


def solve(rest):
    actors = [body(i,d) for i,d in enumerate(rest)]
    for i,(o,d) in enumerate(zip(actors,rest)):
        f,r,top = o['forward'],o['right'],o['shoulder']
        grip = top+.16*f+.046*r-.112*UP
        axis = .46*f+.79*UP-.21*r
        for t,a,b,kind in BEATS:
            if i not in (a,b):
                continue
            other = actors[b if i==a else a]
            wind = beat(t-5,4,5) if i==a else T*0.
            grip += wind[:,None]*(.11*UP-.13*f+.045*r)
            axis += wind[:,None]*(.4*r-.92*f)
            if kind=='bind':
                # Both hands aim at one point on the finite blades, from opposite sides.
                target = (top+other['shoulder'])*.5+(.084+.035*np.sin(t)+.019*beat(t+1,2,3)[:,None])*UP
                w = (ease(t-5,5)-ease(t+2,5))[:,None]
                aim = top+.18*f+.043*r+(.062 if i==a else -.094)*UP
            elif i==a:
                target = other['spine']+other['chest'].apply([0,.128,.067])
                aim = target-unit(target-top,UP)*LENGTH
                w = beat(t,5,5)[:,None]
            else:
                continue
            grip += w*(aim-grip)
            axis += w*(unit(target-aim,UP)-axis)
        blade = unit(axis,UP)
        # Independent sword socket rotates about the grip as the wrist rolls.
        rot = o['face']*swing([0,0,1],o['face'].inv().apply(blade))
        o['hand'] = limb(d,o['q'],o['chest'],top,grip,r-.9*UP-.45*f,'R',True,rot)
        o['tip'] = o['hand']+LENGTH*blade
        left = o['spine']+o['chest'].apply(d['Arm_L'])
        limb(d,o['q'],o['chest'],left,left-.12*r-.105*UP+(.12+.055*np.sin(T*.26))[:,None]*f,
             -r-UP-f,'L',True,o['face'])
    return actors

def audit(actors):
    events = []
    for t,a,b,k in BEATS:
        x,y = actors[a],actors[b]
        for j in range(t,t+(3 if k=='bind' else 1)):
            if k=='hit':
                p = y['spine'][j]+y['chest'][j].apply([0,.128,.067])
                gap = np.linalg.norm(x['tip'][j]-p)
            else:
                u,v = (o['tip'][j]-o['hand'][j] for o in (x,y))
                diff = y['hand'][j]-x['hand'][j]
                m = np.stack((u,-v),axis=1)
                st = np.linalg.lstsq(m,diff,rcond=None)[0]
                if min(st)<.14 or max(st)>1:
                    raise ValueError(f'Outside blade at {j}')
                gap = np.linalg.norm(m@st-diff)
            events.append(dict(frame=j+1,action=k,source=a,target=b,gap_mm=gap*1000))
    report = dict(fps=30,events=events,stance_mm=[o['slip'] for o in actors])
    if max(e['gap_mm'] for e in events)>2 or max(report['stance_mm'])>1:
        raise ValueError(report)
    return report


def repair_palm(g,buf):
    """Mirror the matching hand's weights only on the known misbound palm island."""
    from scipy.spatial import cKDTree
    parts = g['meshes'][0]['primitives']
    if len(parts)!=27:
        return
    names = [g['nodes'][n]['name'] for n in g['skins'][0]['joints']]
    def view(part,key):
        acc = g['accessors'][parts[part]['attributes'][key]]
        v = g['bufferViews'][acc['bufferView']]
        dim = int(acc['type'][-1])
        dtype = {5121:'u1',5123:'<u2',5126:'<f4'}[acc['componentType']]
        if 'byteStride' in v:
            raise ValueError('Expected packed palm attributes')
        return np.frombuffer(buf,dtype,acc['count']*dim,v.get('byteOffset',0)+acc.get('byteOffset',0)).reshape(-1,dim)
    left = view(24,'POSITION')
    if not np.allclose(left.mean(0),[.24,.508,.099],atol=.003):
        return
    j,w = view(24,'JOINTS_0'),view(24,'WEIGHTS_0')
    if w[j==names.index('Hips')].sum()<.5*len(j):
        return
    distance,index = cKDTree(view(17,'POSITION')).query(left*[-1,1,1])
    if distance.max()>.015:
        raise ValueError('Unmatched palm topology')
    mirror = np.array([names.index(n[:-2]+'_L') if n.endswith('_R') else i for i,n in enumerate(names)])
    j[:] = mirror[view(17,'JOINTS_0')[index]]
    w[:] = view(17,'WEIGHTS_0')[index]


def export(source,o,path):
    g,buf,_ = read(source)
    repair_palm(g,buf)
    def data(values,kind,indices=False):
        values = np.array(values,dtype='<u2' if indices else '<f4')
        g['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=values.nbytes))
        buf.extend(values.tobytes())
        buf.extend(bytes(-len(buf)%4))
        g['accessors'].append(dict(bufferView=len(g['bufferViews'])-1,componentType=5123 if indices else 5126,
            count=len(values),type=kind,min=np.atleast_1d(values.min(0)).tolist(),max=np.atleast_1d(values.max(0)).tolist()))
        return len(g['accessors'])-1
    nodes = {n['name']:i for i,n in enumerate(g['nodes'])}
    primitives = []
    for w,h,a,b,color in [(.011,.011,-.084,.078,[.09,.035,.018]),(.066,.009,.068,.079,[.96,.48,.06]),
                          (.011,.004,.079,LENGTH,[.65,.91,1.])]:
        pos = [(x,y,z) for z in (a,b) for x,y in [(-w,-h),(w,-h),(w,h),(-w,h)]]
        faces = [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        idx = [i for a,b,c,d in faces for i in (a,b,c,a,c,d)]
        g['materials'].append(dict(pbrMetallicRoughness=dict(baseColorFactor=color+[1],metallicFactor=.32,
            roughnessFactor=.35),emissiveFactor=[v*.32 for v in color]))
        primitives.append(dict(attributes=dict(POSITION=data(pos,'VEC3')),indices=data(idx,'SCALAR',True),
                               material=len(g['materials'])-1))
    g['nodes'][nodes['Hand_R']].setdefault('children',[]).append(len(g['nodes']))
    g['nodes'].append(dict(name='Jian',mesh=len(g['meshes'])))
    g['meshes'].append(dict(name='Jian',primitives=primitives))
    time = data(T/30,'SCALAR')
    channels,samplers = [],[]
    for name,q in [('Hips',None),*o['q'].items()]:
        field = 'translation' if q is None else 'rotation'
        value = o['root'] if q is None else q.as_quat()
        if q is not None:
            value[1:] *= np.cumprod(np.where((value[1:]*value[:-1]).sum(1)<0,-1,1))[:,None]
        channels.append(dict(sampler=len(samplers),target=dict(node=nodes[name],path=field)))
        samplers.append(dict(input=time,output=data(value,'VEC3' if q is None else 'VEC4'),interpolation='LINEAR'))
    g['animations'] = [dict(name='Crossguard',channels=channels,samplers=samplers)]
    g['buffers'][0]['byteLength'] = len(buf)
    write(path,g,buf)


def replay(path):
    g,buf,d = read(path)
    action = g['animations'][0]
    tracks = {}
    for channel in action['channels']:
        a = g['accessors'][action['samplers'][channel['sampler']]['output']]
        view = g['bufferViews'][a['bufferView']]
        value = np.frombuffer(buf,dtype='<f4',count=view['byteLength']//4,offset=view['byteOffset']).reshape(len(T),-1)
        target = channel['target']
        tracks[g['nodes'][target['node']]['name'],target['path']] = value
    p,q = {},{}
    def visit(i):
        name = g['nodes'][i]['name']
        if name=='Hips':
            p[name] = tracks[name,'translation']
            q[name] = R.from_quat(tracks[name,'rotation'])
        for j in g['nodes'][i].get('children',[]):
            child = g['nodes'][j]['name']
            if child in d:
                p[child] = p[name]+q[name].apply(d[child])
                q[child] = q[name]*R.from_quat(tracks[child,'rotation'])
                visit(j)
    visit(next(i for i,n in enumerate(g['nodes']) if n['name']=='Hips'))
    errors = []
    for foot in ('Foot_R','Foot_L'):
        u = p[foot]
        planted = u[:,1]<.05701
        errors.extend(np.linalg.norm(np.diff(u,axis=0),axis=1)[planted[1:]&planted[:-1]])
    return dict(hand=p['Hand_R'],tip=p['Hand_R']+q['Hand_R'].apply([0,0,LENGTH]),
                spine=p['Spine'],chest=q['Spine'],slip=max(errors)*1000)


def build(files,folder):
    if len(files)!=3:
        raise ValueError('Select three combat rigs')
    actors = solve([read(f)[2] for f in files])
    audit(actors)
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=False)
    paths = [folder/(name+'.glb') for name in 'ABC']
    for f,o,path in zip(files,actors,paths):
        export(f,o,path)
    report = audit([replay(p) for p in paths])
    (folder/'contacts.json').write_text(json.dumps(report,indent=2))
    return folder


if __name__=='__main__':
    import sys
    build(sys.argv[1:4],sys.argv[4])
