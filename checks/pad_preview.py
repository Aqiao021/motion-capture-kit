"""Blender preview of the opening one-two against a spring-loaded focus pad."""
import bpy
import json
import sys
from math import pi
from pathlib import Path
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from impact import respond

folder = Path(sys.argv[-1]).resolve()
if '--blend' in sys.argv:
    bpy.ops.wm.open_mainfile(filepath=str(folder/'character.blend'),load_ui=False,use_scripts=False)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    bpy.ops.import_scene.gltf(filepath=str(folder/'character.glb'))
s = bpy.context.scene
arm, = [o for o in s.objects if o.type=='ARMATURE']
names = json.loads((folder/'mapping.json').read_text(encoding='utf8'))['matched']
s.frame_start,s.frame_end = 1,48
s.frame_set(1)
# Measure in evaluated world space. The bind mesh's object bounds may
# be local to the glTF armature and are not reliable for sizing the pad.
graph = bpy.context.evaluated_depsgraph_get()
height = max((o.matrix_world@v.co).z for orig in s.objects if orig.type=='MESH'
             for o in [orig.evaluated_get(graph)] for v in o.data.vertices)
scale = height/1.55
groups = {}
for side in ('Left','Right'):
    keys = {v for k,v in names.items() if k.startswith(side+'Hand')}
    groups[side] = []
    for obj in s.objects:
        if obj.type!='MESH':
            continue
        ids = {g.index for g in obj.vertex_groups if g.name in keys}
        verts = [v.index for v in obj.data.vertices if sum(g.weight for g in v.groups if g.group in ids)>.55]
        if verts:
            groups[side].append((obj,verts))
samples = []
for f in range(1,49):
    s.frame_set(f)
    graph = bpy.context.evaluated_depsgraph_get()
    frame = {}
    for side,items in groups.items():
        frame[side] = []
        for obj,ids in items:
            mesh = obj.evaluated_get(graph)
            mat = mesh.matrix_world
            frame[side].extend(mat@mesh.data.vertices[i].co for i in ids)
        if not frame[side]:
            raise ValueError("No skinned vertices for "+side)
    samples.append(frame)
# Calibrate once from the surfaces of the two fully extended fists.
# Retain a fixed target for all frames, including the recovery.
def centre(points):
    return sum(points,Vector())/len(points)
anchors = [centre(samples[20]['Left']),centre(samples[32]['Right'])]
cx,_,cz = centre(anchors)
r = max(.17*scale,max(abs(v.x-cx) for v in anchors)+.10*scale)
plane = min(-v.y for v in anchors)-.028*scale
fronts = []
for frame in samples:
    row = {}
    for side,points in frame.items():
        inside = [-v.y for v in points if (v.x-cx)**2+(v.z-cz)**2<=r*r]
        if inside:
            row[side] = max(inside)
    fronts.append(row)
print('CALIBRATION',height,anchors,plane,r,flush=True)
for n in (1,21,33):
    s.frame_set(n)
    print('BONES',n,[(k,tuple(round(t,3) for t in arm.matrix_world@arm.pose.bones[names[k]].head))
          for k in ('Hips','LeftFoot','LeftHand','RightHand')],flush=True)
if '--measure' in sys.argv or '--compare' in sys.argv:
    import numpy as np
    track = []
    for f in range(1,194):
        s.frame_set(f)
        track.append([tuple(arm.matrix_world@arm.pose.bones[key].head) for key in names.values()])
    path = folder/'glb_track.npy'
    if '--measure' in sys.argv:
        np.save(path,track)
        sys.exit(0)
    error = np.linalg.norm(np.load(path)-np.array(track),axis=2).max()
    print('ROUNDTRIP mm',error*1000,flush=True)
    if not error<.001:
        raise ValueError('Mismatched GLB joint positions')
    s.frame_set(1)
travel,hits = respond(fronts,30,plane)
report = dict(events=hits,plane_m=plane,max_travel_m=max(travel),travel_m=travel)
(folder/'impact.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print('CONTACT',hits,'MAX',max(travel))


def paint(rgb):
    m = bpy.data.materials.new('Pad')
    m.diffuse_color = (*rgb,1)
    obj = bpy.context.object
    obj.data.materials.append(m)
    return obj


navy = (.024,.047,.086)
orange = (.93,.21,.046)
steel = (.17,.25,.35)
parts = []
for radius,depth,offset,color in [(r,.10,.05,navy),(r*.99,.014,.076,orange),
                                  (r*.82,.003,.0015,steel),(r*.61,.002,.001,navy),
                                  (r*.28,.001,.0005,orange),(.036,.31,.25,steel)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=depth,
        location=(cx,-plane-offset,cz),rotation=(pi/2,0,0))
    obj = paint(color)
    if depth>.02:
        edge = obj.modifiers.new('Rounded rim','BEVEL')
        edge.width,edge.segments = .009,4
    parts.append((obj,obj.location.y))
for obj,y in parts:
    for f,x in enumerate(travel,1):
        obj.location.y = y-x
        obj.keyframe_insert('location',frame=f)
for radius,depth,z,color in [(.044,cz,cz/2,navy),(.225,.056,.028,navy),
                             (.056,.12,cz,orange),(.059,.19,.13,steel)]:
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=depth,
                                      location=(cx,-plane-.387,z))
    paint(color)
bpy.ops.mesh.primitive_plane_add(size=200)
paint((.76,.84,.94))
bpy.ops.object.camera_add(location=(-4,.78,1.53))
s.camera = c = bpy.context.object
c.rotation_euler = (Vector((0,-.38,height*.49))-c.location).to_track_quat('-Z','Y').to_euler()
c.data.type = 'ORTHO'
c.data.ortho_scale = 3.24*scale
s.render.engine = 'BLENDER_WORKBENCH'
s.display.shading.light = 'STUDIO'
s.display.shading.color_type = 'TEXTURE'
if bpy.app.version >= (5,0,0):
    s.display.shading.studio_light = 'paint.sl'
s.display.render_aa = '5'
s.view_settings.view_transform = 'Standard'
s.view_settings.exposure = .48
s.render.resolution_x,s.render.resolution_y = 1280,720
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 97
if '--fixture' in sys.argv:
    # Colour the procedural fixture only. Imported character materials stay intact.
    s.display.shading.color_type = 'MATERIAL'
    for obj in s.objects:
        if obj.type!='MESH' or not any(m.type=='ARMATURE' for m in obj.modifiers):
            continue
        obj.data.materials.clear()
        for color in [navy,(.12,.38,.48),orange,(.9,.86,.74)]:
            mat = bpy.data.materials.new('Test rig')
            mat.diffuse_color = (*color,1)
            obj.data.materials.append(mat)
        for face in obj.data.polygons:
            v = obj.data.vertices[face.vertices[0]]
            group = obj.vertex_groups[max(v.groups,key=lambda g:g.weight).group].name
            face.material_index = (3 if 'Hand' in group else 1 if group.startswith('Left')
                                   else 2 if group.startswith('Right') else 0)
        edge = obj.modifiers.new('Round edges','BEVEL')
        edge.width,edge.segments = .004,3
s.render.filepath = str(folder/'pad')+'/'
bpy.ops.render.render(animation=True)

c.location = (-4,1.48,cz+.85)
c.rotation_euler = (Vector((cx,-plane+.21,cz)) - c.location).to_track_quat('-Z','Y').to_euler()
c.data.ortho_scale = 1.52*scale
s.render.filepath = str(folder/'close')+'/'
bpy.ops.render.render(animation=True)
