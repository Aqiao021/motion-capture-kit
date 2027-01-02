"""Stage meshes driven by the same game tracks as the skeleton preview."""
import bpy
from mathutils import Vector
from math import pi


def vec(p):
    x,y,z=p
    return Vector((x,-z,y))


def visible(obj,a,b):
    for f,hide in [(a-1,True),(a,False),(b,False),(b+1,True)]:
        obj.hide_render=hide
        obj.keyframe_insert('hide_render',frame=f+1)


def segment(track,material,width,start,end,kind='point'):
    if kind=='deck':
        bpy.ops.mesh.primitive_cube_add(size=1)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=width,radius2=0 if kind=='point' else width,depth=1)
    obj=bpy.context.object
    obj.data.materials.append(material)
    obj.rotation_mode='QUATERNION'
    visible(obj,start,end)
    for i in range(start,end+1):
        a,b=map(vec,track[i])
        obj.location=(a+b)/2
        obj.rotation_quaternion=(b-a).to_track_quat('Z','Y')
        obj.scale=(.24,.032,(b-a).length) if kind=='deck' else (1,1,(b-a).length)
        for prop in ('location','rotation_quaternion','scale'):
            obj.keyframe_insert(prop,frame=i+1)


def legend(scene,cam,clip,fx,track,mat):
    key=clip['id']
    cyan=mat('Jade edge',(.02,.63,.81))
    gold=mat('Sunlit edge',(1,.53,.045))
    dark=mat('Indigo sheath',(.04,.08,.15))
    sizes={'myriad':8.6,'ride':7.6,'echo':6.1,'draw':5.8,'ward':6.6,'catch':4.15}
    cam.data.ortho_scale=sizes[key]
    cam.location={'myriad':(-4,-5,2.6),'ward':(-5,-4,3.1),'ride':(-7,-3,2.94),
                  'catch':(-4,2.9,3.6),'draw':(-5,1.2,3.9),'echo':(-6,-2,3.25)}[key]
    tgt=Vector((0,-.28,{'myriad':1.87,'ride':1.58,'catch':.94}.get(key,1.12)))
    cam.rotation_euler=(tgt-cam.location).to_track_quat('-Z','Y').to_euler()
    for j,blade in enumerate(fx['blades']):
        points=blade['points']
        segment(points,cyan if j%2 else gold,.042,blade['first'],blade['last'])
        guards=[]
        for a,b in points:
            a,b=Vector(a),Vector(b)
            d=(b-a).normalized().cross(Vector((0,1,0))).normalized()*.084
            guards.append((a-d,a+d))
        segment(guards,dark,.014,blade['first'],blade['last'],'guard')
    if key=='ride':
        segment(track['weapon'],cyan,0,0,clip['frames']-1,'deck')
    if key=='draw':
        segment(fx['sheath'],dark,.04,0,clip['frames']-1,'tube')
    if key=='ward':
        for j in range(5):
            bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.012,major_segments=80,minor_segments=6)
            ring=bpy.context.object
            ring.data.materials.append(cyan if j%2 else gold)
            visible(ring,18,95)
            for i,r in enumerate(fx['shield']['radius']):
                ring.scale=(r,)*3
                ring.location=vec(fx['shield']['center'][i])
                ring.rotation_euler=(.49+j*pi/5,i*.036,j*1.26+i*.035)
                ring.keyframe_insert('scale',frame=i+1)
                ring.keyframe_insert('rotation_euler',frame=i+1)
    if key in ('draw','echo'):
        # A short tapered ribbon between successive blade positions.
        weapon=track['weapon']
        for window in fx['windows']:
            for i in range(window['first'],window['last']+1):
                quad=[]
                for j in (i-1,i):
                    a,b=map(vec,weapon[j])
                    quad.extend([a.lerp(b,.91),b])
                data=bpy.data.meshes.new('Cut')
                data.from_pydata(quad,[],[(0,1,3),(3,2,0)])
                data.materials.append(cyan)
                obj=bpy.data.objects.new('Edge trace',data)
                scene.collection.objects.link(obj)
                visible(obj,i,i+2)
    if key=='echo':
        suit=next(o for o in scene.objects if o.type=='MESH' and o.parent and o.parent.type=='ARMATURE')
        for j,echo in enumerate(fx['echoes']):
            scene.frame_set(echo['frame']+1)
            evaluated=suit.evaluated_get(bpy.context.evaluated_depsgraph_get())
            data=bpy.data.meshes.new_from_object(evaluated)
            data.materials.clear()
            data.materials.append(cyan if j%2 else mat('Fade',(.24,.46,.58)))
            ghost=bpy.data.objects.new('Afterimage',data)
            scene.collection.objects.link(ghost)
            ghost.matrix_world=suit.matrix_world.copy()
            visible(ghost,echo['frame']+2,echo['until'])
    scene.frame_set(1)
