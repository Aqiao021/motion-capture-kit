"""Blender helpers. Add controls only to the imported copy, never change vertex weights."""
import bpy
from mathutils import Vector


def complete_rig(target,mapping):
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.mode_set(mode="EDIT")
    created = []
    try:
        bones = target.data.edit_bones
        def add(name,parent,origin,end):
            bone = bones.new(name)
            bone.head,bone.tail,bone.parent = origin,end,parent
            bone.use_deform = False
            created.append(bone.name)
            return bone
        for side in ("Left","Right"):
            wrist = bones[mapping[side+"Hand"]]
            elbow = bones[mapping[side+"ForeArm"]]
            foot = bones[mapping[side+"Foot"]]
            shin = bones[mapping[side+"Leg"]]
            down = (foot.head-shin.head).normalized()
            across = (bones[mapping["LeftUpLeg"]].head-bones[mapping["RightUpLeg"]].head).normalized()
            front = down.cross(across).normalized()
            length = (foot.head-shin.head).length
            if side+"ToeBase" not in mapping and front.length>.8:
                start = foot.head + length*(front*.35+down*.14)
                add(side+"ToeBase",foot,start,start+length*.16*front)
            if wrist.children:
                continue
            arm = wrist.head-elbow.head
            axis = arm.normalized()
            spread = (front-axis*front.dot(axis)).normalized()
            if spread.length<.8:
                spread = axis.orthogonal().normalized()
            for digit,z,scale in zip(("Thumb","Index","Middle","Ring","Pinky"),
                                     (.15,.10,.025,-.05,-.12),(.82,1,1.07,1,.83)):
                start = wrist.head+arm.length*(axis*(.14 if digit=="Thumb" else .31)+spread*z)
                parent = wrist
                for n,size in enumerate((.13,.095,.07),1):
                    end = start+axis*arm.length*size*scale
                    parent = add(side+"Hand"+digit+str(n),parent,start,end)
                    start = end
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return created


def prop_control(rig, mapping, track, scale=1):
    if not track.get("valid"):
        return None
    scene = bpy.context.scene
    control = bpy.data.objects.new("PropDirection",None)
    scene.collection.objects.link(control)
    control.empty_display_type = "SINGLE_ARROW"
    control.empty_display_size = .75*scale
    control.rotation_mode = "QUATERNION"
    hands = track.get("hands")
    import math
    previous = None
    for i,angle in enumerate(track["frames"],1):
        scene.frame_set(i)
        name = (hands[i-1] if hands else None) or track["hand"]
        control.location = rig.matrix_world @ rig.pose.bones[mapping[name]].head
        control.scale = (1,1,1) if angle is not None else (0,0,0)
        if angle is not None:
            q = Vector((math.cos(angle),0,math.sin(angle))).to_track_quat("Z","Y")
            if previous and q.dot(previous)<0:
                q.negate()
            control.rotation_quaternion = q
            previous = q
            control.keyframe_insert(data_path="rotation_quaternion",frame=i)
        control.keyframe_insert(data_path="location",frame=i)
        control.keyframe_insert(data_path="scale",frame=i)
    if hands:
        action = control.animation_data.action
        curves = (action.fcurves if hasattr(action,"fcurves") else
                  action.layers[0].strips[0].channelbags[0].fcurves)
        for curve in curves:
            for key in curve.keyframe_points:
                if curve.data_path=="scale":
                    key.interpolation = "CONSTANT"
    scene.frame_set(1)
    return control
