"""Blender: render & audit the three moving fighters. Use the original game time."""
from pathlib import Path
import json,sys,math
import bpy
import numpy as np
from mathutils import Vector as V

sys.path.insert(0,str(Path(__file__).resolve().parent))
import director as D
from costume import outfit
import cinema_check

s = D.scene
out = D.dest
cast = 'ABC'
model = sys.argv[-2]
if model!='stock':
    outfit(Path(model).resolve(),flow=True,actors=cast)
moves = json.loads((D.source/'moves.json').read_text())
s.frame_set(1)
D.stage()
objects = [bpy.data.objects[k] for k in cast]
# Frame all three from the evaluated root trajectories, with smoothed camera travel.
positions = []
for f in range(1,s.frame_end+1):
    s.frame_set(f)
    positions.append([tuple(a.matrix_world@a.pose.bones['Hips'].head) for a in objects])
positions = np.array(positions)
if '--audit' in sys.argv:
    cinema_check.check(steps=2,report=out/'contact.json',cast=cast)
    sys.exit(0)
shots = [(0,'Rush',(-6.7,1.5,2.4),(-5.5,-.4,1.45),'AB'),
         (36,'Cross',(-3.1,-2.6,5.7),(-4.2,1.4,4.5),'ABC'),
         (62,'Catch',(-4.4,1.35,1.05),(-4.25,-1.22,.35),'AC'),
         (85,'Turn',(-5.4,-2.1,1.65),(-5.3,2.05,.39),'ABC'),
         (121,'Drive',(-3.8,1.92,4.9),(-5,1.44,2.2),'ABC'),
         (142,'Break',(-4.31,-1.34,.55),(-4.5,.87,.94),'AC'),
         (159,'Return',(-5.3,1.42,3.7),(-5.1,-2,.85),'ABC'),
         (188,'Guard',(-5.1,-2,.85),(-6.3,-1.4,2.3),'ABC')]
cams = []
for j,(first,name,start,end,keys) in enumerate(shots):
    cam = bpy.data.objects.new(name,bpy.data.cameras.new(name))
    s.collection.objects.link(cam)
    cam.rotation_mode = 'QUATERNION'
    cam.data.lens = 30
    s.timeline_markers.new(name,frame=first+1).camera = cam
    stop = shots[j+1][0] if j+1<len(shots) else s.frame_end
    for t in range(first,stop):
        u = (t-first)/(stop-first)
        offset = V(start).lerp(V(end),u*u*(3-2*u))
        window = positions[max(0,t-6):t+7,[cast.index(k) for k in keys]]
        target = V(window.mean((0,1)))
        target.z = .96+.31*math.exp(-((t-106)/9)**2)
        cam.location = target+offset
        cam.rotation_quaternion = (-offset).to_track_quat('-Z','Y')
        cam.keyframe_insert('location',frame=t+1)
        cam.keyframe_insert('rotation_quaternion',frame=t+1)
        cams.append(cam)
s.frame_set(1)
s.camera = cams[0]
s.render.resolution_x,s.render.resolution_y = 1280,640
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 95
s.render.filepath = '//frames/'
if '--sample' not in sys.argv:
    bpy.ops.object.select_all(action='DESELECT')
    for obj in s.objects:
        if obj in objects or obj.parent in objects:
            obj.select_set(True)
    modes = bpy.ops.export_scene.gltf.get_rna_type().properties["export_animation_mode"].enum_items
    bpy.ops.export_scene.gltf(filepath=str(out/'Trio.glb'),export_format='GLB',
        use_selection=True,export_animations=True,export_animation_mode='ACTIVE_ACTIONS' if 'ACTIVE_ACTIONS' in modes.keys() else 'ACTIONS',
        export_frame_range=True,export_force_sampling=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Trio.blend'))
    cinema_check.check(steps=2,report=out/'collisions.json',cast=cast)
sample = [1,18,31,37,47,58,68,74,81,96,102,106,111,116,121,132,146,156,171,185,204]
frames = sample if '--sample' in sys.argv else range(1,s.frame_end+1)
for f in ([] if '--export-only' in sys.argv else frames):
    s.frame_set(f)
    s.camera = cams[f-1]
    s.render.filepath = str(out/'frames'/('%04d.jpg'%f))
    bpy.ops.render.render(write_still=True)
