"""Blender preview for a Wuxia.zip extracted into a dedicated directory."""
import json
from math import pi
import bpy
from mathutils import Vector


def render(scene,cam,folder,clip,mat):
    key=clip['id']
    single=len(clip['actors'])==1
    cam.location=(-5.7,-3.5,2.6) if single else (-6,1.42,2.12)
    if key=='dodge':
        cam.location=(-4.6,3.15,5.2)
    cam.data.ortho_scale=6.1 if single else 5.0
    target=Vector((0,.23,1.29) if single else (0,0,1.02))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
    scene.display.shading.show_cavity=False
    silver=mat('Frost',(.74,.91,1))
    gold=mat('Guard',(.95,.52,.06))
    grip=mat('Grip',(.061,.07,.12))
    for actor in clip['actors']:
        rod=json.loads((folder/actor['track']).read_text())['weapon']
        if not rod:
            continue
        length=(Vector(rod[0][1])-Vector(rod[0][0])).length
        bpy.ops.object.empty_add()
        pivot=bpy.context.object
        pivot.rotation_mode='QUATERNION'
        for z,r,top,h,m in [(length*.5,.026,.011,length,silver),(length+.04,.011,0,.08,silver),
                            (-.08,.02,.02,.16,grip),(-.16,.026,.026,.024,gold)]:
            bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=r,radius2=top,depth=h,location=(0,0,z))
            obj=bpy.context.object
            obj.parent=pivot
            obj.data.materials.append(m)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8)
        guard=bpy.context.object
        guard.parent=pivot
        guard.scale=(.088,.045,.018)
        guard.data.materials.append(gold)
        for f,(a,b) in enumerate(rod,1):
            a,b=[Vector((x,-z,y)) for x,y,z in (a,b)]
            pivot.location=a
            pivot.rotation_quaternion=(b-a).to_track_quat('Z','Y')
            for prop in ('location','rotation_quaternion'):
                pivot.keyframe_insert(data_path=prop,frame=f)
    if key=='finish':
        for delay in (0,3):
            bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.015,major_segments=80,rotation=(pi/2,0,0))
            ring=bpy.context.object
            ring.data.materials.append(gold if delay else silver)
            for frame,scale,z in [(26,0,0),(28,.15,.13),(32,.47,.48),(37,.77,.82),(38,0,.87)]:
                ring.location=(0,-z,1.14)
                ring.scale=(scale,)*3
                for prop in ('location','scale'):
                    ring.keyframe_insert(data_path=prop,frame=frame+delay+1)
    if 'skill' in clip:
        from pathlib import Path
        import runpy
        legend=runpy.run_path(str(Path(__file__).with_name('legend_render.py')))['legend']
        legend(scene,cam,clip,json.loads((folder/clip['skill']).read_text()),
               json.loads((folder/clip['actors'][0]['track']).read_text()),mat)
    scene.render.filepath=str(folder/key)+'/'
    bpy.ops.render.render(animation=True)
