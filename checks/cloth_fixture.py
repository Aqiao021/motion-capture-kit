"""Headless regression. Frame 2 intersects the leg, frame 3 crosses the floor."""
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from surface import audit,distant_pairs
from clearance import anticipate,envelope
import numpy as np
from mathutils.bvhtree import BVHTree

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
assert report["intersecting_frames"]=={"Skirt / Leg.L":1,"Skirt / self":0}
assert report["frame_and_pair_count"]["Skirt / Leg.L"][0][0]==2
# Two nonadjacent faces intersect only in the deformed pose.
points = np.array([[0.,0,0],[1.,0,0],[0.,1,0],[.25,.25,-.2],[.25,.25,.2],[.4,.25,.2]])
faces = np.array([[0,1,2],[3,4,5]])
tri = points[faces]
tree = BVHTree.FromPolygons(points.tolist(),faces.tolist(),all_triangles=True)
assert distant_pairs(tree,(tri.min(1),tri.max(1)))==0
tri[1,:,2] += .5
assert distant_pairs(tree,(tri.min(1),tri.max(1)))==1
# Clearance begins before a fast contact, without reducing target displacement.
track = anticipate([0.,0.,.015,0.,0.],30)
assert track[1]>0 and track[2]==.015 and track[3]>track[1]
lift = envelope(np.array([[0.,0.,0.],[.1,0.,0.]]),np.array([[.001,0.,.02]]),2)
assert abs(lift[0]-.024)<1e-6 and lift[1]==0
print("PASS: unknown, clear, intersection, fold, hair clearance and floor cases")
