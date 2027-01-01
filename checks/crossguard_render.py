"""Blender --factory-startup -b --python checks/crossguard_render.py -- folder"""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

s = bpy.context.scene
s.render.fps = 30
s.frame_start,s.frame_end = 0,150
dest = Path(sys.argv[-1]).resolve()
sys.path.insert(0,str(Path(__file__).parent))
import director
bpy.data.objects.remove(bpy.data.objects['Cube'],do_unlink=True)
bpy.ops.mesh.primitive_plane_add()
director.stage()
for name in 'ABC':
    bpy.ops.import_scene.gltf(filepath=str(dest/(name+'.glb')))
s.render.engine = 'BLENDER_WORKBENCH'
s.display.shading.color_type = 'TEXTURE'
s.display.shading.studio_light = 'paint.sl'
s.display.shading.show_shadows = True
s.display.render_aa = '5'
s.render.resolution_x,s.render.resolution_y = 1080,608
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 95
cam = s.camera
cam.data.lens = 43
for t in ([21,56,70,130] if '--sample' in sys.argv else range(151)):
    s.frame_set(t)
    if t<42:
        position,target = (-2.2,-1.36+.012*t,1.32),(-.19,-.48,.57)
    elif t<83:
        position,target = (2.15,.74+.019*(t-42),.89),(.21,-.55,.56)
    elif t<111:
        position,target = (-.45,1.95,1.89),(-.07,-.48,.42)
    else:
        position,target = (-2.26,.82+.012*(t-111),.76),(-.31,-.56,.56)
    cam.location = position
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    s.render.filepath = str(dest/'frames'/('%04d.jpg'%t))
    bpy.ops.render.render(write_still=True)
