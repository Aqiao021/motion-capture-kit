"""Editable camera tracks and rendered angles for the short-weapon practice stages."""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Quaternion

scene = bpy.context.scene
source = Path(bpy.data.filepath).parent
dest = Path(sys.argv[-1]).resolve()
dest.mkdir(parents=True,exist_ok=True)
fps = scene.render.fps
assert fps in (30,120)
events = json.loads((source/'impacts.json').read_text()) if bpy.data.filepath else []
evade = (source/'evasion.json').exists()
rng = random.Random(112)
sin,cos,pi = math.sin,math.cos,math.pi
V = Vector


def material(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb,1)
    return m


def mesh(name, verts, faces, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.materials.append(mat)
    obj = bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    return obj


def box(name, pos, size, mat):
    x,y,z = size
    vertices = [(a*x,b*y,c*z) for c in (-1,1) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    ob = mesh(name,vertices,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat)
    ob.location = pos
    return ob


def stage():
    # A raised wood platform with a distant ring of layered mountain silhouettes.
    bpy.data.objects['Plane'].hide_render = True
    bpy.data.objects['Plane'].hide_set(True)
    woods = [material('Timber'+str(i),(.14+i*.008,.135+i*.007,.141+i*.006)) for i in range(5)]
    dark = material('Iron',(.026,.038,.051))
    gold = material('Brass',(.75,.395,.137))
    red = material('Lacquer',(.28,.039,.018))
    paper = material('Silk',(.97,.55,.173))
    box('Foundation',(0,0,-.19),(5.1,5.1,.13),dark)
    for i in range(-20,21):
        box('Floor',(i*.245,0,-.037),(.1215,5.03,.0369),rng.choice(woods))
    for j in range(4):
        rot = j*pi/2
        def rail(x,y,z,dx,dy,dz,m):
            ob = box('Balustrade',(x*cos(rot)-y*sin(rot),x*sin(rot)+y*cos(rot),z),(dx,dy,dz),m)
            ob.rotation_euler.z = rot
        for u in range(-4,5):
            tall = abs(u)==4
            rail(4.94,u,.335,.061,.061,.335,red)
            rail(4.94,u,.678,.076,.076,.025,gold)
            if tall:
                rail(4.94,u,1.35,.04,.04,.65,dark)
                rail(4.94,u,1.9,.136,.136,.22,paper)
                for z in (1.66,2.14):
                    rail(4.94,u,z,.165,.165,.031,dark)
                rail(4.94,u,1.26,.03,.03,.29,red)
        for z in (.18,.544):
            rail(4.94,0,z,.042,4.95,.03,dark)
    for layer,color in enumerate([(.065,.118,.157),(.175,.268,.319),(.34,.41,.462),(.53,.484,.469)]):
        points,faces = [],[]
        count = 480
        r = 13+layer*10
        for j in range(count):
            t = j*2*pi/count
            peak = (.095+.056*layer+.067*sin(t*7+layer*11)+.044*cos(t*19+3*layer)
                    +.018*sin(t*39+layer)+rng.uniform(-.012,.012))
            points.extend([(r*cos(t),r*sin(t),z) for z in (-12,peak*r)])
            n = 2*((j+1)%count)
            faces.append((2*j,2*j+1,n+1,n))
        mesh('Ridge',points,faces,material('Mist',color))
    scene.world.color = (.78,.605,.47)
    mesh('Sun',[(54,-26+4.3*cos(i*pi/64),19+4.3*sin(i*pi/64)) for i in range(128)],
         [tuple(reversed(range(128)))],material('Sun',(1,.31,.105)))
    # Decorative bronze inlay, interrupted at each compass point.
    for j in range(8):
        a = j*pi/4
        ob = box('Inlay',(2.12*cos(a),2.12*sin(a),.0008),(.051,.051,.0006),gold)
        ob.rotation_euler.z = a+pi/4
    for i in range(110):
        x,y = rng.uniform(-4.7,4.7),rng.uniform(-4.7,4.7)
        if math.hypot(x,y)>2.15:
            leaf = mesh('Petal',[(0,-.035,0),(.014,0,.002),(0,.033,0),(-.012,0,.004)],
                        [(0,1,2,3)],gold if i%3 else red)
            leaf.location = x,y,.001
            leaf.rotation_euler.z = rng.uniform(0,2*pi)
    scene.camera.data.clip_end = 140
    scene.display.shading.shadow_intensity = .42
    scene.view_settings.exposure = .46


def clamp(a):
    return min(1,max(0,a))


def smooth(a):
    u = clamp(a)
    return u*u*(3-2*u)


def cam_pose(name,t):
    # Camera stays on the same side of the action line during automatic cuts.
    u = t/141
    boom = math.exp(-((t-(79 if evade else 97))/16)**4)
    finish = smooth((t-106)/19)
    focus = V((.07*boom,-.08-.44*finish,.92))
    if not evade:
        focus.z += .29*boom
    roll = 0
    if name=='Master':
        eye = V((-5.6,-1.46,3.28))
        focus = V((0,-.17,.90))
        lens = 47
    elif name=='Low':
        eye = V((-3.61,1.35-2.67*u,.30-focus.z))
        focus.z += .065
        lens = 31
    elif name=='Crane':
        eye = V((-1.3-.92*cos(2*pi*u),.20,5.45))
        roll = .10*sin(2*pi*u)
        lens = 43
    elif name=='Shoulder':
        eye = V((-1.49-.25*sin(2*pi*u),2.68+.35*cos(2*pi*u),.62))
        focus.z += .25
        lens = 33
    elif name=='Arc':
        angle = 1.08-2.16*smooth(u)
        eye = V((-4.1*cos(angle),4.1*sin(angle),.5+1.42*sin(pi*u)))
        lens = 34
    elif name=='Reverse':
        eye = V((3.94,-1.86+3.64*u,.39))
        lens = 34
    elif name=='Impact':
        # Aim at a softly moving path between consecutive contact positions.
        weights = [math.exp(-((t-(e['frame']-1))/10)**2) for e in events]
        w = sum(weights)
        target = sum((V((x,-z,y))*v for (x,y,z),v in zip([e['point'] for e in events],weights)),V())
        focus = (focus*.27+target)/(.27+w)
        eye = V((-3.25,-.9+1.77*u,.51-.8*u))
        lens = 38+10*min(w,1)
        for event in events:
            dt = t-event['frame']+1
            if 0<=dt<5:
                a = math.exp(-.85*dt)*min(1.,event['before_mps']/20)
                focus.z += .046*cos(3.7*dt)*a
                roll += .017*cos(3.2*dt)*a
    else:
        raise ValueError(name)
    if not evade:
        if name in ('Master','Impact'):
            focus.z += .20*boom
            lens *= 1-.24*boom
        if name=='Impact':
            lens *= .91
        if name=='Low':
            lens = 27
    rot = (-eye).to_track_quat('-Z','Y')@Quaternion((0,0,1),roll)
    return focus+eye,rot,lens


def frame(t):
    return min(scene.frame_end,1+round(t*fps/30))


def key_cameras():
    cams = {}
    for name in ('Master','Low','Crane','Shoulder','Arc','Reverse','Impact'):
        data = bpy.data.cameras.new(name)
        data.clip_end = 140
        cam = bpy.data.objects.new(name,data)
        scene.collection.objects.link(cam)
        cam.rotation_mode = 'QUATERNION'
        cams[name] = cam
        for i in range(0,283,2 if fps==30 else 1):
            t = i/2
            cam.location,cam.rotation_quaternion,data.lens = cam_pose(name,t)
            cam.keyframe_insert('location',frame=frame(t))
            cam.keyframe_insert('rotation_quaternion',frame=frame(t))
            data.keyframe_insert('lens',frame=frame(t))
    return cams


def contacts():
    warm = material('Flare',(1,.72,.24))
    white = material('Core',(1,.92,.68))
    for event in events:
        x,y,z = event['point']
        center = V((x,-z,y))
        t = event['frame']-1
        for j in range(16):
            a = rng.uniform(0,2*pi)
            d = V((rng.uniform(-.7,.7),cos(a),sin(a))).normalized()
            size = rng.uniform(.035,.105)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1)
            spark = bpy.context.object
            spark.name = 'Contact'
            spark.data.materials.append(white if j%4==0 else warm)
            spark.rotation_euler = d.to_track_quat('Z','Y').to_euler()
            for k,v in [(-1,0),(0,1),(1,.8),(3,.36),(5,0)]:
                spark.location = center+d*size*(k+1)-V((0,0,.009*k*k))
                spark.scale = (.006*v,.005*v,size*v*.65)
                spark.keyframe_insert('location',frame=frame(t+k))
                spark.keyframe_insert('scale',frame=frame(t+k))


if __name__=='__main__':
    stage()
    contacts()
    cams = key_cameras()
    cuts = ([(0,'Shoulder'),(17,'Low'),(37,'Impact'),(67,'Crane'),(94,'Impact'),(116,'Master')]
            if evade else [(0,'Arc'),(17,'Impact'),(30,'Low'),(52,'Shoulder'),(72,'Master'),(100,'Impact'),(110,'Arc')])
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.quality = 95
    scene.render.filepath = '//frames/'
    scene.camera = cams[cuts[0][1]]
    scene.frame_set(1)
    if '--sample' not in sys.argv:
        for t,name in cuts:
            marker = scene.timeline_markers.new(name,frame=frame(t))
            marker.camera = cams[name]
        bpy.ops.wm.save_as_mainfile(filepath=str(dest/'Director.blend'))
        for m in list(scene.timeline_markers):
            scene.timeline_markers.remove(m)
        (dest/'cuts.json').write_text(json.dumps(cuts))
    for name,cam in cams.items():
        if '--only' in sys.argv and name!=sys.argv[sys.argv.index('--only')+1]:
            continue
        for i in ([0,24,54,92,118,158,202,218,246] if '--sample' in sys.argv else range(284)):
            if '--edit-only' in sys.argv and name!=next(n for start,n in reversed(cuts) if i>=2*start):
                continue
            scene.frame_set(frame(i//2 if fps==30 else i/2))
            scene.camera = cam
            scene.render.filepath = str(dest/name/('%04d.jpg'%(i+1)))
            bpy.ops.render.render(write_still=True)
