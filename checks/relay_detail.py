"""Film the common grip from above on the first and second exchanges."""
import bpy
from mathutils import Vector
from pathlib import Path

scene = bpy.context.scene
cam = scene.camera
cam.data.ortho_scale = 1.12
rod = bpy.data.objects['Staff']
dest = Path(bpy.data.filepath).parent/'detail'
for n,f in enumerate([*range(12,54),*range(164,206)],1):
    scene.frame_set(f)
    eye = Vector((-1.5,1.35,2.55))
    cam.location = rod.matrix_world.translation+eye
    cam.rotation_euler = (-eye).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath = str(dest/('%04d.jpg'%n))
    bpy.ops.render.render(write_still=True)
