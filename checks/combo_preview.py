"""Blender workbench preview of the exported GLB and its evaluated skeleton."""
import bpy
import json
import math
import sys
from pathlib import Path
from mathutils import Vector, Matrix

folder = Path(sys.argv[-2]).resolve()
step = int(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(folder/'character.glb'))
arm, = [o for o in scene.objects if o.type=='ARMATURE']
mapping = json.loads((folder/'mapping.json').read_text(encoding='utf8'))['matched']
scene.frame_start,scene.frame_end = map(round,arm.animation_data.action.frame_range)
scene.frame_set(1)
size = max((o.matrix_world@Vector(v)).z for o in scene.objects if o.type=='MESH' for v in o.bound_box)
parent = bpy.data.objects.new('Display',None)
scene.collection.objects.link(parent)
for o in list(scene.objects):
    if not o.parent and o!=parent:
        o.parent = parent
parent.scale = (1.7/size,)*3
parent.location.x = -1.22
parent.rotation_euler.z = math.radians(63)
scene.frame_set(1)
transform = Matrix.Translation(Vector((.83,0,0))) @ Matrix.Rotation(math.radians(-13),4,'Z') @ Matrix.Translation(-parent.location)
chains = [['Hips','Spine','Chest','Neck','Head']]
for side in ('Left','Right'):
    chains.extend([['Chest']+[side+k for k in ('Shoulder','Arm','ForeArm','Hand')],
                   ['Hips']+[side+k for k in ('UpLeg','Leg','Foot','ToeBase')]])
links = [(a,b) for chain in chains for a,b in zip(chain,chain[1:])]
names = ['Hips']+[b for a,b in links]


def paint(color):
    material = bpy.data.materials.new('Ink')
    material.diffuse_color = (*color,1)
    bpy.context.object.data.materials.append(material)
    return bpy.context.object


joints, rods = {}, {}
for name in names:
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.095 if name=='Head' else .029)
    joints[name] = paint((.052,.115,.195))
for a,b in links:
    bpy.ops.mesh.primitive_cone_add(vertices=10,radius1=.026,radius2=.012,depth=1)
    rods[b] = paint((.014,.39,.44) if b.startswith('Left') else
                    (.94,.225,.065) if b.startswith('Right') else (.19,.26,.38))
for f in range(scene.frame_start,scene.frame_end+1):
    scene.frame_set(f)
    for n,obj in joints.items():
        obj.location = transform @ arm.matrix_world @ arm.pose.bones[mapping[n]].head
        obj.keyframe_insert('location',frame=f)
    for a,b in links:
        obj = rods[b]
        p,q = joints[a].location,joints[b].location
        obj.location = (p+q)*.5
        obj.scale.z = (q-p).length
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = (q-p).to_track_quat('Z','Y')
        for key in ('location','rotation_quaternion','scale'):
            obj.keyframe_insert(key,frame=f)
bpy.ops.object.camera_add(location=(0,-9,2.38))
scene.camera = c = bpy.context.object
c.rotation_euler = (Vector((0,-.18,.835))-c.location).to_track_quat('-Z','Y').to_euler()
c.data.type = 'ORTHO'
c.data.ortho_scale = 4.17
bpy.ops.mesh.primitive_plane_add(size=100)
paint((.77,.85,.96))
for x in (-1.1,.89):
    for r in (.58,.61):
        bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=.003,major_segments=96,location=(x,-.15,0))
        paint((.28,.42,.58))
scene.render.engine = 'BLENDER_WORKBENCH'
s = scene.display.shading
s.light = 'STUDIO'
s.color_type = 'TEXTURE'
s.studio_light = 'paint.sl'
scene.display.render_aa = '5'
scene.view_settings.exposure = .55
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 97
scene.render.filepath = str(folder/'rig')+'/'
scene.frame_step = step
bpy.ops.render.render(animation=True)
