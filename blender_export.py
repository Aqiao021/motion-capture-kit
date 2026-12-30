"""Run in a factory-startup background Blender process only."""
from pathlib import Path
import sys
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from helpers import prop_control

import bpy

if not bpy.app.background or "--factory-startup" not in sys.argv:
    raise RuntimeError("请从动作提取器启动独立的 Blender 后台进程")
filename, fps, *target = sys.argv[sys.argv.index("--")+1:]
path = Path(filename).resolve()
if path.with_suffix(".blend").exists() or path.with_suffix(".fbx").exists():
    raise FileExistsError("输出已存在，请使用新目录")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = int(fps)
scene.frame_start = 1
frames = int(next(line for line in path.read_text().splitlines() if line.startswith("Frames:")).split()[1])
scene.frame_end = frames
bpy.ops.import_anim.bvh(filepath=str(path),axis_forward="-Z",axis_up="Y",
                        frame_start=1, rotate_mode="QUATERNION",global_scale=1.0)
rig = bpy.context.object
if not rig or rig.type!="ARMATURE" or len(rig.pose.bones) not in (21,51) or not rig.animation_data.action:
    raise RuntimeError("导入后缺少动作或骨架")
action = rig.animation_data.action
assert tuple(action.frame_range)==(1,frames), tuple(action.frame_range)
rig.name = "Capture"
rig.data.display_type = "STICK"
rig.show_in_front = True
action.name = "Capture"
scene.frame_set(1)
quality = path.parent/"quality.json"
control = None
if quality.exists():
    prop = json.loads(quality.read_text(encoding="utf8")).get("prop",{})
    control = prop_control(rig,{b.name:b.name for b in rig.pose.bones},prop)
bpy.ops.wm.save_as_mainfile(filepath=str(path.with_suffix(".blend")))
bpy.ops.export_scene.fbx(filepath=str(path.with_suffix(".fbx")),object_types={"ARMATURE"},
                         add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,
                         bake_anim_use_nla_strips=False,bake_anim_simplify_factor=0,
                         axis_forward="-Z",axis_up="Y")
for ext in (".fbx",".blend"):
    if path.with_suffix(ext).stat().st_size<1024:
        raise RuntimeError("导出异常 "+ext)
print("Verified",len(rig.pose.bones),"bones",frames,"frames")
if target:
    if control:
        bpy.data.objects.remove(control,do_unlink=True)
    from retarget import bake
    bake(rig,target[0],path.parent,frames,int(fps))
