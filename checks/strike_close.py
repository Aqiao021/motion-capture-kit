"""Alternate camera for the strike demo, with brief contact sparks on the replay."""
import json
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

folder = Path(bpy.data.filepath).parent
scene = bpy.context.scene
cam = scene.camera
rng = random.Random(57)
hits = json.loads((folder/'impacts.json').read_text())
metal = bpy.data.materials.new('Hot')
metal.diffuse_color = (1,.77,.23,1)
streaks = []
for i in range(17):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1)
    obj = bpy.context.object
    obj.data.materials.append(metal)
    angle = rng.uniform(0,math.tau)
    direction = Vector((rng.uniform(-.4,.4),math.cos(angle),math.sin(angle))).normalized()
    obj.rotation_euler = direction.to_track_quat('Z','Y').to_euler()
    streaks.append((obj,direction,rng.uniform(.045,.127)))
for f in range(1,scene.frame_end+1):
    scene.frame_set(f)
    hit = min(hits,key=lambda h:abs(h['frame']-f))
    t = f-hit['frame']
    x,y,z = hit['point']
    for obj,d,v in streaks:
        obj.hide_render = not 0<=t<4
        if not obj.hide_render:
            obj.location = Vector((x,-z,y))+d*v*(1+t)+Vector((0,0,-.014*t*t))
            obj.scale = (.004,.004,v*.59*(1-t/4))
    lift = math.exp(-((f-99)/9)**2)
    target = Vector((0,-.49/(1+math.exp((109-f)/3)),.93+.27*lift))
    eye = Vector((-5,2.8*math.cos(f*.028),.34))
    cam.location = target+eye
    cam.rotation_euler = (-eye).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale = 3.93+.96*lift
    scene.render.filepath = str(folder/'close'/('%04d.jpg'%f))
    bpy.ops.render.render(write_still=True)
