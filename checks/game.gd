# Headless integration check for the generated mannequin, using Godot 4.
extends SceneTree

func _initialize():
    call_deferred("test_clip")

func fail(reason):
    printerr(reason)
    quit(1)

func test_clip():
    var doc = GLTFDocument.new()
    var state = GLTFState.new()
    if doc.append_from_file(OS.get_cmdline_user_args()[0], state) != OK:
        return fail("Cannot parse GLB")
    var actor = doc.generate_scene(state)
    if not actor:
        return fail("Missing scene")
    root.add_child(actor)
    var players = actor.find_children("*", "AnimationPlayer", true, false)
    var skeletons = actor.find_children("*", "Skeleton3D", true, false)
    var meshes = actor.find_children("*", "MeshInstance3D", true, false)
    if players.is_empty() or skeletons.is_empty() or meshes.is_empty() or not meshes[0].skin:
        return fail("Missing animation, skeleton or skin")
    var player = players[0]
    var rig = skeletons[0]
    var clip = ""
    for key in player.get_animation_list():
        if key != "RESET" and player.get_animation(key).length > 1.9:
            clip = key
    if clip == "":
        return fail("No two-second clip")
    var hip = rig.find_bone("Hips")
    var feet = [rig.find_bone("LeftFoot"),rig.find_bone("RightFoot")]
    if hip < 0 or feet.min() < 0:
        return fail("Missing bone names")
    player.play(clip)
    var heights = []
    var first = []
    var drift = 0.0
    for i in range(61):
        player.seek(i/30.0,true)
        rig.force_update_all_bone_transforms()
        heights.append(rig.get_bone_global_pose(hip).origin.y)
        for j in range(2):
            var p = rig.get_bone_global_pose(feet[j]).origin
            if not p.is_finite():
                return fail("Invalid joint position")
            if i == 0:
                first.append(p)
            drift = max(drift,p.distance_to(first[j]))
    print("Godot playback: ",clip," hip excursion ",heights.max()-heights.min()," foot drift ",drift)
    if heights.max()-heights.min() < .15 or drift > .005:
        return fail("Motion outside tolerance")
    quit(0)
