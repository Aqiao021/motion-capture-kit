"""Blender-only, bake rotations in world rest frames without touching the input file."""
import json
from pathlib import Path
import bpy
from mathutils import Matrix, Quaternion

from rigmap import resolve_map, hierarchy_errors, REQUIRED


def frame(positions):
    x = (positions['LeftUpLeg']-positions['RightUpLeg']).normalized()
    up = (positions['Head']-positions['Hips']).normalized()
    y = up.cross(x).normalized()
    if y.length < .9:
        raise ValueError("退化的骨架参考姿态")
    return Matrix((x,y,x.cross(y))).transposed().to_quaternion()


def positions(rig, names):
    return {k:rig.matrix_world @ rig.data.bones[v].head_local for k,v in names.items()}


def load_target(file):
    before = set(bpy.data.objects)
    if Path(file).suffix.lower()==".glb":
        bpy.ops.import_scene.gltf(filepath=file,import_pack_images=True)
    else:
        bpy.ops.import_scene.fbx(filepath=file,use_anim=False,ignore_leaf_bones=False)
    added = set(bpy.data.objects)-before
    arms = [o for o in added if o.type=='ARMATURE']
    if len(arms)!=1:
        raise ValueError("目标文件需要有且仅有一套骨架")
    target = arms[0]
    return target,added


def bake(source, file, folder, count, fps):
    scene = bpy.context.scene
    names = [b.name for b in source.pose.bones]
    rest = positions(source,{k:k for k in names})
    target,added = load_target(file)
    target.animation_data_clear()
    for b in target.pose.bones:
        b.matrix_basis = Matrix.Identity(4)
    for obj in added:
        if obj.type=="MESH":
            obj.animation_data_clear()
    scene.render.fps = fps
    scene.frame_start,scene.frame_end = 1,count
    scene.frame_set(1)
    from helpers import complete_rig,prop_control
    quality = folder/"quality.json"
    settings = json.loads(quality.read_text(encoding="utf8")) if quality.exists() else {}
    def mapped(keys):
        return resolve_map(keys,target.pose.bones.keys(),settings.get("bone_overrides"))
    mapping = mapped(names)
    generated = []
    if settings.get("complete_rig") and REQUIRED.issubset(mapping):
        from rigmap import LIMB
        all_names = names+[s+k for s in ("Left","Right") for k in LIMB if s+k not in names]
        generated = complete_rig(target,mapped(all_names))
        mapping = mapped(names)
    skin = {}
    if settings.get("finger_skin") and generated and "LeftHandIndex1" in names:
        from skin import fit_hand
        for side in ("Left","Right"):
            skin[side] = fit_hand(target,added,mapping[side+"Hand"],mapping[side+"ForeArm"],side,generated)
    weighted = {k for hand in skin.values() for k in hand.get("bones",[])}
    missing = sorted(REQUIRED-set(mapping))
    def parents(rig):
        return {b.name:b.parent.name if b.parent else None for b in rig.data.bones}
    inverse = {v:k for k,v in mapping.items()}
    invalid = hierarchy_errors(mapping,parents(source),parents(target))
    report = dict(finger_skin=skin,added_unweighted=sorted(set(generated)-weighted),matched=mapping, missing_required=missing, hierarchy_errors=invalid,
                  omitted=sorted(set(names)-set(mapping)))
    (folder/"mapping.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    if missing or invalid:
        raise ValueError("主骨缺失或父子关系不一致，请查看 mapping.json")
    dest = positions(target,mapping)
    align = frame(dest) @ frame(rest).inverted()
    def leg(p):
        lengths = [(p[side+a]-p[side+b]).length for side in ('Left','Right')
                   for a,b in [('UpLeg','Leg'),('Leg','Foot')]]
        if min(lengths)<1e-7:
            raise ValueError("腿部关节重合，请检查骨骼匹配")
        return sum(lengths)/2
    ratio = leg(dest)/leg(rest)
    if not .0001 < ratio < 10000:
        raise ValueError("目标腿长无效")
    bindings = {}
    for k,v in mapping.items():
        b = target.pose.bones[v]
        b.rotation_mode = "QUATERNION"
        src_rest = (source.matrix_world @ source.data.bones[k].matrix_local).to_quaternion()
        dst_rest = (target.matrix_world @ b.bone.matrix_local).to_quaternion()
        # Align individual limb segments so an A-pose receives a T-pose motion.
        correction = Quaternion()
        children = [c.name for c in source.data.bones[k].children if c.name in mapping]
        if k.endswith("Hand") and k+"Middle1" in mapping:
            children = [k+"Middle1"]
        if settings.get("dynamic") and k.endswith("Hand") and not children:
            # A 21-joint track lacks finger bases. Carry the rest forearm axis
            # into the wrist instead of applying a T-pose directly to an A-pose.
            fore = k[:-4]+"ForeArm"
            correction = (dest[k]-dest[fore]).rotation_difference(align@(rest[k]-rest[fore]))
        if k.startswith(("Left","Right")) and len(children)==1:
            c = children[0]
            u = dest[c]-dest[k]
            direction = align @ (rest[c]-rest[k])
            if u.length>1e-7 and direction.length>1e-7:
                correction = u.rotation_difference(direction)
        # One direction alone leaves palm roll unconstrained. Carry the
        # knuckle plane into the BVH frame, including terminal phalanges.
        hand = k.split("Hand")[0]+"Hand"
        if "Hand" in k and all(hand+d in mapping for d in ("","Middle1","Index1","Pinky1")):
            def palm(points):
                x = (points[hand+"Middle1"]-points[hand]).normalized()
                z = points[hand+"Index1"]-points[hand+"Pinky1"]
                y = z.cross(x).normalized()
                if y.length<.9:
                    return None
                return Matrix((x,y,x.cross(y))).transposed().to_quaternion()
            src_palm,dst_palm = palm(rest),palm(dest)
            if src_palm and dst_palm:
                correction = align @ src_palm @ dst_palm.inverted()
                if k!=hand:
                    axis = (dest[hand+"Middle1"]-dest[hand]).normalized()
                    if len(children)==1:
                        link = dest[children[0]]-dest[k]
                    else:
                        link = target.matrix_world.to_3x3()@(b.bone.tail_local-b.bone.head_local)
                    if link.length>1e-6 and link.normalized().dot(axis)>.45:
                        correction = correction @ link.rotation_difference(axis)
        parent = next((inverse[a.name] for a in b.parent_recursive if a.name in inverse),None)
        bindings[k] = (b,src_rest,dst_rest,correction,parent)
    hips = target.pose.bones[mapping["Hips"]]
    hip_inv = (target.matrix_world @ hips.bone.matrix_local).inverted().to_3x3()
    # Anatomical offset for the source T pose, measured in source world units.
    support = min(p.z for k,p in rest.items() if k.endswith(("Foot","ToeBase")))
    origin = rest['Hips'].copy()
    origin.z -= support
    rotations,shifts = [],[]
    for f in range(1,count+1):
        scene.frame_set(f)
        delta = {}
        for k,(b,s0,d0,corr,parent) in bindings.items():
            src = (source.matrix_world @ source.pose.bones[k].matrix).to_quaternion()
            delta[k] = align @ src @ s0.inverted() @ align.inverted() @ corr
        hip = source.matrix_world @ source.pose.bones["Hips"].head
        rotations.append(delta)
        shifts.append((align @ (hip-origin))*ratio)
    from ground import correct
    metrics = correct(dest,shifts,rotations,settings,fps)
    (folder/"ground.json").write_text(json.dumps(metrics,indent=2),encoding="utf8")
    game_file = folder/"game.json"
    game = json.loads(game_file.read_text(encoding="utf8")) if game_file.exists() else dict(
        fps=fps,frames=count,duration_to_last_key_s=(count-1)/fps,
        events=settings.get("speed_events",[]),contacts=settings.get("contacts",[]))
    game["target_contacts"] = metrics["segments"]
    game["target_mode"] = metrics["mode"]
    game["balance_shift_mm"] = metrics.get("max_balance_shift_mm",0.)
    game_file.write_text(json.dumps(game,indent=2),encoding="utf8")
    previous = {}
    for f,(delta,shift) in enumerate(zip(rotations,shifts),1):
        for k,(b,s0,d0,corr,parent) in bindings.items():
            q = d0.inverted() @ delta.get(parent,Quaternion()).inverted() @ delta[k] @ d0
            q.normalize()
            if k in previous and previous[k].dot(q)<0:
                q.negate()
            previous[k] = q
            b.rotation_quaternion = q
            b.keyframe_insert(data_path="rotation_quaternion",frame=f,group=b.name)
        hips.location = hip_inv @ shift
        hips.keyframe_insert(data_path="location",frame=f,group=hips.name)
    target.animation_data.action.name = "Retarget"
    source_action = source.animation_data.action
    bpy.data.objects.remove(source,do_unlink=True)
    # Older glTF exporters can attach the orphaned BVH clip to a target
    # sharing its bone names. Its translations are not in target space.
    if source_action and source_action.users==0:
        bpy.data.actions.remove(source_action)
    scene.frame_set(1)
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    if settings.get("drape") or settings.get("dynamic"):
        from garment import bake_clothing
        report["garment"] = bake_clothing(target,added,mapping,fps,settings.get("fabric","auto"),settings.get("dynamic",False))
        (folder/"mapping.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    from surface import inspect_character
    inspection = inspect_character(scene,target,folder)
    previous_hit = None
    for hit in inspection["review_frames"]:
        if previous_hit!=hit-1:
            scene.timeline_markers.new("Cloth review",frame=hit)
        previous_hit = hit
    game["clothing"] = dict(status=inspection["status"],review_frames=inspection["review_frames"],
                            fabric=report.get("garment",{}).get("fabric"))
    game_file.write_text(json.dumps(game,indent=2),encoding="utf8")
    prop_control(target,mapping,settings.get("prop",{}),ratio)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/"character.blend"))
    bpy.ops.export_scene.fbx(filepath=str(folder/"character.fbx"),object_types={"ARMATURE","MESH"},
                            add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,
                            bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0,
                            axis_forward="-Z",axis_up="Y")
    bpy.ops.object.select_all(action="DESELECT")
    for obj in added:
        if obj.type in {"ARMATURE","MESH"}:
            obj.select_set(True)
    modes = bpy.ops.export_scene.gltf.get_rna_type().properties["export_animation_mode"].enum_items
    result = bpy.ops.export_scene.gltf(filepath=str(folder/"character.glb"),export_format="GLB",
            use_selection=True,export_animations=True,export_frame_range=True,
            export_force_sampling=True,export_animation_mode="ACTIVE_ACTIONS" if "ACTIVE_ACTIONS" in modes.keys() else "ACTIONS")
    if "FINISHED" not in result:
        raise RuntimeError("GLB 导出失败")
    print("Mapped",len(mapping),"of",len(names),"to",target.name,"scale",ratio)
