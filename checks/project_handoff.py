"""Project simulated wrist ground truth for the marked-video regression."""
from pathlib import Path
import bpy
import json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

s = bpy.context.scene
def project(v):
    p = world_to_camera_view(s,s.camera,v)
    return [p.x*960,(1-p.y)*426]

rows = []
for f in range(1,143):
    s.frame_set(f)
    prop = bpy.data.objects['CapturedSword']
    row = dict(grip=project(prop.matrix_world.translation),
               tip=project(prop.matrix_world@Vector((0,-.805,0))))
    for key in 'AB':
        arm = bpy.data.objects[key]
        row[key] = [project(arm.matrix_world@arm.pose.bones[k].head) for k in
                    ['LeftArm','RightArm','LeftHand','RightHand','LeftUpLeg','RightUpLeg']]
    rows.append(row)
Path(bpy.data.filepath).with_name('projection.json').write_text(json.dumps(rows))
