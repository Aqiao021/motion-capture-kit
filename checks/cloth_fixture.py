"""Headless regression. Frame 2 intersects the leg, frame 3 crosses the floor."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from surface import audit

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start,scene.frame_end = 1,3
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,1))
bpy.context.object.name = "Leg.L"
assert audit(scene,None)["status"]=="unverified"
bpy.ops.mesh.primitive_cube_add(size=.6)
o = bpy.context.object
o.name = "Skirt"
for frame,pos in enumerate([(1,0,1),(.4,0,1),(1,0,.2)],1):
    o.location = pos
    o.keyframe_insert(data_path="location",frame=frame)
report = audit(scene,None)
assert report["status"]=="review" and report["review_frames"]==[2,3], report
assert report["floor_frames"]==[3]
assert report["intersecting_frames"]=={"Skirt / Leg.L":1}
assert report["frame_and_pair_count"]["Skirt / Leg.L"][0][0]==2
print("PASS: unknown, clear, intersection and floor cases")
