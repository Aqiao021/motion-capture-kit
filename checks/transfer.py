"""Bake a single transferable weapon in world space, independent of both skeletons."""
from mathutils import Vector as V
import director as D


def bake(arms,exchange):
    scene = D.scene
    start,end = exchange['release'],exchange['catch']
    shared = exchange.get("shared",False)
    tail = -.25 if shared else -.15
    vs,fs,slots = [],[],[]
    for material,rows in enumerate([
            [(tail,.016,.016),(.115,.016,.016)],
            [(tail-.01,.024,.02),(tail+.025,.024,.02)],
            [(.094,.075,.02),(.125,.075,.02)],
            [(.12,.032,.009),(.63,.026,.009),(.745,.016,.009),(.805,.00015,.00015)]]):
        for j,(d,w,h) in enumerate(rows):
            k = len(vs)
            vs.extend([(w,-d,0),(0,-d,h),(-w,-d,0),(0,-d,-h)])
            if j:
                for i in range(4):
                    a,b = k+i,k+(i+1)%4
                    fs.append((a-4,b-4,b,a))
                    slots.append(1 if material in (1,2) else 2+i%2 if material==3 else 0)
    obj = D.mesh('CapturedSword',vs,fs,D.material('Wrap',(.025,.052,.085)))
    for name,rgb in [('Brass',(1,.54,.08)),('Silver',(.86,.95,1)),('Blue steel',(.21,.53,.78))]:
        obj.data.materials.append(D.material(name,rgb))
    for face,m in zip(obj.data.polygons,slots):
        face.material_index = m
    obj.rotation_mode = 'QUATERNION'

    def grip(i,f):
        scene.frame_set(f)
        arm = arms[i]
        right = shared and i==0
        b = arm.pose.bones['RightHand' if right else 'LeftHand']
        mat = arm.matrix_world @ b.matrix @ b.bone.matrix_local.inverted()
        return mat @ (b.bone.head_local+V((-.054 if right else .054,exchange['offset'] if right else 0,-.03))),mat.to_quaternion()

    a,p = grip(1,start)
    b,q = grip(0,end)
    prev = None
    center = V((0,-.19,0))
    for f in range(1,scene.frame_end+1):
        if start<f<end:
            u = (f-start)/(end-start)
            # Swing the blade through the vertical, while independently rolling its grip.
            axis = V((0,-1,0))
            swing = (p@axis).rotation_difference(q@axis)
            twist = (swing@p).rotation_difference(q)
            identity = type(p)()
            rot = identity.slerp(swing,u)@p@identity.slerp(twist,u)
            pos = (a+p@center).lerp(b+q@center,u)-rot@center
            pos.z += 4.905*((end-start)/30)**2*u*(1-u)
        else:
            pos,rot = grip(int(f<=start),f)
        if prev and prev.dot(rot)<0:
            rot.negate()
        obj.location,obj.rotation_quaternion = pos,rot
        obj.keyframe_insert('location',frame=f)
        obj.keyframe_insert('rotation_quaternion',frame=f)
        prev = rot.copy()
    scene.frame_set(1)
    return obj
