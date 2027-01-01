"""Blender 5.3: build the Ink five-beat duel from a 30 fps blade --chain Lab."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector as V, Quaternion
from math import exp, cos, sin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import director as D
import cinema_check
from costume import outfit

s = D.scene
out = D.dest
arms = [bpy.data.objects[n] for n in 'AB']
weight = (D.source/'weight.json').exists()
exchange_file = D.source/'disarm.json'
exchange = json.loads(exchange_file.read_text()) if exchange_file.exists() else None
shared = exchange and exchange.get("shared")
expected = [] if shared else [18,27,37,88] if exchange else [18,27,37,88,105] if weight else [23,33,65,78,103]
assert D.fps == 30 and [e['frame'] for e in D.events] == expected
if sys.argv[-2] != 'stock':
    outfit(Path(sys.argv[-2]).resolve(),flow=weight)

# Zero-based edit positions, one-based input poses. Monotone Hermite ramp.
knots = [(0,1),(29,9),(39,18),(43,22),(47,23),(61,24.4),(69,30),(71,32),(74,33),
         (83,34.6),(90,39),(99,41),(111,42.9),(130,55),(137,62),
         (140,65),(155,66.5),(164,75),(166,77),(170,78),(184,79.5),(198,86),
         (220,94),(241,99),(244,102),(251,103),(275,104.8),(289,112),
         (312,123),(340,142)]
if weight:
    knots = [(0,1),(14,9),(19,16),(21,18),(27,19),(35,27),(45,37),
             (48,40),(57,44),(67,49),(73,52),(84,60),(87,63),(92,68),
             (111,72),(124,75),(130,81),(134,85),(137,88),(145,89),
             (157,99),(161,104),(164,105),(173,107),(181,115),
             (192,126),(201,131),(225,142)]
if exchange:
    knots = [(0,1),(13,10),(21,18),(25,19),(33,27),(43,37),(49,41),
             (61,49),(67,52),(81,64),(96,72),(107,81),(114,88),(120,89),
             (131,95),(149,102),(159,109),(170,112),(178,119),(181,122),
             (190,125),(202,136),(219,142)]
if shared:
    knots = [(0,1),(16,12),(23,21),(32,25),(43,36),(49,43),(62,54),
             (72,58),(83,63),(92,68),(102,73),(109,78),(123,82),
             (133,87),(146,98),(151,105),(156,108),(165,110),
             (176,121),(183,125),(194,129),(215,142)]
lead = exchange.get("lead",0) if shared else 0
if lead:
    knots = [(0,1),(17,17),(21,23),(30,28),(43,41),(47,48),(57,54),(67,64),(71,70),(82,76)] + [(a+96,b+lead) for a,b in knots]
master = weight and '--master' in sys.argv
if master:
    knots = [(0,1),(141+lead,142+lead)]
x,y = np.array(knots).T
v = np.diff(y)/np.diff(x)
m = np.r_[v[0],2*v[:-1]*v[1:]/(v[:-1]+v[1:]),v[-1]]
n = int(x[-1])+1
j = np.searchsorted(x[1:],np.arange(n))
h = x[j+1]-x[j]
u = (np.arange(n)-x[j])/h
time = y[j]+(y[j+1]-y[j])*u*u*(3-2*u)+h*u*(1-u)*((1-u)*m[j]-u*m[j+1])
assert np.all(np.diff(time)>0)
def at(t):
    return int(np.argmin(abs(time-(t+lead))))+1

hits = [at(e['frame']) for e in D.events]
def prepare_interpolation(arm):
    """Track quaternion signs before adding intermediate frames for fast passes."""
    import numpy as np
    curves = arm.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    quat = {}
    for curve in curves:
        for k in curve.keyframe_points:
            k.interpolation = 'LINEAR'
        if curve.data_path.endswith('rotation_quaternion'):
            quat.setdefault(curve.data_path,[]).append(curve)
        curve.update()
    for group in quat.values():
        prev = None
        for keys in zip(*(c.keyframe_points for c in group)):
            value = np.array([k.co.y for k in keys])
            if prev is not None and value@prev<0:
                value *= -1
                for key,v in zip(keys,value):
                    key.co.y = float(v)
            prev = value
        for curve in group:
            curve.update()



sword = None
if exchange:
    from transfer import bake
    sword = bake(arms,exchange)
    arms.append(sword)
for arm in arms:
    prepare_interpolation(arm)

if '--sample' not in sys.argv and not master:
    cinema_check.check(10,out/'source_check.json')
    s.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in s.objects:
        if ob in arms or ob.parent in arms:
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(out/'Duel.glb'),export_format='GLB',
        use_selection=True,export_animations=True,export_animation_mode='ACTIVE_ACTIONS',
        export_frame_range=True,export_force_sampling=True)

def edge(i):
    if i and sword:
        return [sword.matrix_world @ V((0,-d,0)) for d in (.12,.805)]
    arm = arms[i]
    b = arm.pose.bones[['RightHand','LeftHand'][i]]
    mat = arm.matrix_world @ b.matrix @ b.bone.matrix_local.inverted()
    return [mat @ (b.bone.head_local+V(((2*i-1)*.054,-d,-.03))) for d in (.12,.805)]

# Sample in source time, so the tracer follows the actual curved swing through a ramp.
paths = []
for tick in range(565+4*lead):
    s.frame_set(1+tick//4,subframe=(tick%4)/4)
    paths.append([edge(0),edge(1)])
paths = np.asarray(paths)
for arm in arms:
    for curve in arm.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        values = [curve.evaluate(float(t)) for t in time]
        keys = curve.keyframe_points
        keys.clear()
        keys.add(n)
        keys.foreach_set('co',np.column_stack((np.arange(1,n+1),values)).astype('f').ravel())
        for key in keys:
            key.interpolation = 'LINEAR'
        curve.update()
s.frame_end = n
D.stage()
D.frame = lambda t: at(t+1)
D.contacts()

def trail(i):
    tint = D.material('Wake',(.29,.81,1) if i else (1,.44,.085))
    core = D.material('Edge light',(.86,1,1) if i else (1,.93,.59))
    faces = []
    for k in range(3):
        for a in range(12):
            b = 26*k+a*2
            faces.append((b,b+1,b+3,b+2))
    ob = D.mesh('Sweep'+arms[i].name,[(0,0,0)]*78,faces,tint)
    ob.data.materials.append(core)
    for p in ob.data.polygons:
        p.material_index = int(p.index//12==1)
    ob.shape_key_add(name='Rest')
    keys = ob.data.shape_keys
    keys.use_relative = False
    for f,t in enumerate(time):
        idx = (t-1)*4
        speed = np.linalg.norm(paths[int(idx),i,1]-paths[max(0,int(idx)-4),i,1])*30
        strength = np.clip((speed-2)/10,0,1)
        lag = np.linspace(0,1,13)
        a = np.maximum(0,idx-lag*(2+6*strength))
        k = a.astype(int)
        samples = paths[k,i]+(paths[np.minimum(k+1,len(paths)-1),i]-paths[k,i])*(a-k)[:,None,None]
        s.frame_set(f+1)
        samples[0] = edge(i)
        base,tip = samples[:,0],samples[:,1]
        vs = []
        for shift,width in ((.018,.078),(0,.018),(.17,.014)):
            for l,b,p in zip(lag,base,tip):
                origin = p+(b-p)*shift*(1-l*.6)
                vs.extend([origin,origin+(b-p)*width*strength*(1-l)**1.4])
        key = ob.shape_key_add(name='F%03d'%(f+1),from_mix=False)
        key.interpolation = 'KEY_LINEAR'
        key.data.foreach_set('co',np.array(vs,dtype='f').ravel())
        keys.eval_time = key.frame
        keys.keyframe_insert('eval_time',frame=f+1)

if not shared:
    trail(0)
if not (master and shared):
    trail(1)

# Position offsets relative to subject, target, focal lengths and roll.
shots = [
 (0,'Read',(-1.4,-1.8,.18),(-1.16,-1.45,.05),(0,1.10,1.54),(0,1.05,1.43),53,58,0),
 (29,'Draw',(-3.9,1.8,.45),(-3.3,.46,-.5),(0,0,1.05),(0,-.1,1.35),28,32,-.06),
 (65,'Press',(-1.79,2.67,.54),(-2.4,2,.08),(0,0,1.29),(0,-.29,1.18),34,32,.06),
 (86,'Kick',(-3.7,.6,-.73),(-4.2,-1.08,-.62),(0,-.1,1),(0,-.15,1.01),26,28,-.04),
 (119,'Return',(-2.2,-2.56,.65),(-2.5,-1.16,.26),(0,0,1.24),(0,0,1.39),31,35,.08),
 (159,'Cross',(-1.9,-1.1,3.8),(-1.78,1.04,3.1),(0,0,1.05),(0,0,1.18),34,29,-.11),
 (192,'Rise',(-4.3,1.9,-.79),(-4.45,-.35,-.88),(0,-.12,1.05),(0,-.13,1.25),28,26,.03),
 (239,'Break',(-2.72,-.9,.35),(-2.34,.57,-.31),(0,-.1,1.60),(0,-.25,1.33),30,36,-.045),
 (278,'Settle',(-3.1,-1.7,.2),(-5.27,1.5,1.55),(0,-.34,1.14),(0,-.54,.96),27,34,0)]
if weight:
    shots = [
        (0,'Lunge',(-3.9,-1.8,-.63),(-3.52,.38,-.48),(0,.18,.87),(0,0,1.01),25,26,-.02),
        (29,'Hammer',(-2.86,1.29,.38),(-2.92,.18,.04),(0,0,1.28),(0,0,1.17),29,30,.04),
        (50,'Lock',(-2.33,-1.11,.08),(-1.91,-.42,-.20),(-.1,0,1.32),(-.1,0,1.14),41,41,-.045),
        (75,'Vault',(-4.28,.8,-.62),(-4.5,-1.62,-.87),(0,.13,1.03),(0,.18,1.24),26,25,.018),
        (128,'Brace',(-3.52,-1.4,-.57),(-3.65,.38,-.51),(0,.14,.95),(0,.05,1.02),26,26,-.04),
        (153,'Break',(-2.96,1.39,.73),(-2.86,.3,.12),(0,.03,1.06),(0,-.14,1.28),31,34,.06),
        (176,'Stumble',(-3.89,-.7,.01),(-4.78,1.6,1.01),(0,-.23,.91),(0,-.43,.94),26,32,0)]
if exchange:
    shots = shots[:3]+[
        (69,'Evade',(-4.25,1.2,-.66),(-4.4,-1.45,-.77),(0,0,1.08),(0,0,1.18),26,25,.025),
        (109,'Release',(-3.1,-1.42,.04),(-3.48,.25,-.33),(0,0,1.31),(0,0,1.73),29,24,-.03),
        (132,'Catch',(-3.41,.55,-.2),(-3.1,-.71,.16),(0,.08,1.85),(0,.5,1.58),24,29,.025),
        (165,'Counter',(-3.28,-1.3,-.4),(-3.73,.32,-.38),(0,.1,1.22),(0,-.15,1.04),26,26,-.035),
        (189,'Finish',(-3.81,1.18,.43),(-4.72,-.84,.68),(0,-.28,1),(0,-.44,.98),26,30,0)]
if shared:
    shots = [
        (0,'Approach',(-3.95,1.69,.18),(-3.76,.18,-.3),(0,0,1.1),(0,0,1.05),26,28,-.025),
        (14,'Sidestep',(-2.75,-2.52,2.68),(-2.94,.29,2.07),(.16,.22,.94),(.09,0,1.09),27,30,.025),
        (51,'Contact',(-2.78,-.97,.12),(-2.31,.24,-.16),(0,0,1.35),(-.06,0,1.21),36,37,0),
        (85,'Contest',(-2.65,1.68,.27),(-2.56,.26,-.09),(0,0,1.32),(0,0,1.24),39,36,-.05),
        (126,'Take',(-3.58,-.71,-.62),(-3.81,-1.52,-.57),(0,0,1.01),(0,0,.99),26,26,.04),
        (148,'Turn',(-3.5,.78,.12),(-3.57,.1,.18),(0,-.05,1.06),(0,-.38,1.03),29,29,-.04),
        (172,'Fall',(-3.89,.33,1.38),(-4.33,-1.44,1.96),(0,-.56,.83),(0,-.72,.63),28,30,0)]
if master:
    shots = [(0,'Study',(-5,0,.25),(-5,0,.25),(0,-.18,1.23),(0,-.18,1.23),28,28,0)]
if master and shared:
    shots = [(0,'Study',(-5,0,.35),(-5,0,.35),(0,-.48,1.06),(0,-.48,1.06),30,30,0)]
if lead and not master:
    shots = [
        (0,'Circle',(-3.8,1.6,2.6),(-3.9,.5,1.65),(-.7,-.5,1),(-.23,-.26,1),27,29,0),
        (27,'Pursuit',(-3.46,-1.9,.36),(-3.4,1.1,.1),(.05,-.1,1),(.5,.16,.94),26,25,.025),
        (56,'Slip',(-2.4,1.85,3.12),(-3.8,.9,1.28),(.55,.32,.84),(.05,0,.98),23,26,-.02)
    ]+[(a+96,*rest) for a,*rest in shots]
cams = []
for k,(start,name,a,b,c,d,L,R,roll) in enumerate(shots):
    cam = bpy.data.objects.new(name,bpy.data.cameras.new(name))
    s.collection.objects.link(cam)
    cam.rotation_mode = 'QUATERNION'
    s.timeline_markers.new(name,frame=start+1).camera = cam
    end = shots[k+1][0] if k+1<len(shots) else n
    for f in range(start,end):
        w = (f-start)/(end-start)
        w = .45*w+.55*w*w*(3-2*w)
        pulse = sum(exp(-.53*(f+1-h))*cos(2.4*(f+1-h)) for h in hits+([at(42),at(63),at(108),at(129)] if shared else [at(81),at(109),at(122)] if exchange else [at(81),at(126)] if weight else [at(41)]) if h<=f+1)
        if master:
            pulse = 0.
        target = V(c).lerp(V(d),w)+V((0,.012,.032))*pulse
        eye = V(a).lerp(V(b),w)*(1+.024*pulse)
        cam.location = target+eye
        cam.rotation_quaternion = (-eye).to_track_quat('-Z','Y')@Quaternion((0,0,1),roll+.015*pulse)
        cam.data.lens = L+(R-L)*w
        cam.keyframe_insert('location',frame=f+1)
        cam.keyframe_insert('rotation_quaternion',frame=f+1)
        cam.data.keyframe_insert('lens',frame=f+1)
        cams.append(cam)

(out/'timeline.json').write_text(json.dumps(dict(fps=30,source=time.tolist(),hits=hits,
    **(dict(shared=True,lead=lead,landings=[at(i) for i in (22,42,63,78,108,125,129)],
            bind=[at(58),at(82)],catch=at(58),release=at(82),counter=at(108)) if shared else dict(landings=[at(81),at(109),at(122)],bind=[at(37),at(52)],release=at(89),catch=at(109),counter=at(122)) if exchange else dict(landings=[at(81),at(126)],bind=[at(37),at(52)]) if weight else dict(kick=at(41))),
    shots=[[r[0]+1,r[1]] for r in shots]),indent=2))
s.render.resolution_x = 1440
s.render.resolution_y = 640
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 96
s.render.filepath = '//frames/'
s.frame_set(1)
s.camera = cams[0]
if '--sample' not in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Cinema.blend'))
    cinema_check.check()
sample = ([1,16,22,36,46,56,68,82,92,102,112,120,129,134,138,165,181,194,220] if weight else
          [1,28,33,46,48,70,75,100,139,141,168,171,218,250,252,324])
if exchange:
    sample = [22,44,59,95,114,120,125,131,137,145,153,160,166,173,179,182,190,200,219]
if shared:
    sample = [1,24,36,50,62,73,83,94,109,123,137,150,157,168,176,181,185,194,201,215]
if master:
    sample = [1,18,37,51,63,72,81,88,105,115,126,142]
for f in (sample if '--sample' in sys.argv else range(1,n+1)):
    s.frame_set(f)
    s.camera = cams[f-1]
    s.render.filepath = str(out/'frames'/('%04d.jpg'%f))
    bpy.ops.render.render(write_still=True)
