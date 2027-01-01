"""Fixed three-quarter view at 60 fps for inspecting the sidestep."""
from pathlib import Path

import bpy
from mathutils import Vector

scene = bpy.context.scene
cam = scene.camera
dest = Path(bpy.data.filepath).parent/'wide'
cam.location = (-5,-1.6,4.75)
cam.rotation_euler = (Vector((0,-.15,.85))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale = 4.56
for i in range(284):
    scene.frame_set(min(1+i*2,scene.frame_end))
    scene.render.filepath = str(dest/('%04d.jpg'%(i+1)))
    bpy.ops.render.render(write_still=True)
