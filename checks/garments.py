"""Blender surface intersection audit for the two supported garment profiles."""
import json
import sys
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from garment import profile_for

scene = bpy.context.scene
arm, = [obj for obj in scene.objects if obj.type=='ARMATURE']
profile = profile_for(arm,scene.objects)
if not profile:
    raise ValueError('Unsupported garment topology')

if profile=='pleated':
    regions = {k:(k,None) for k in ('Pleats','Leg.L','Leg.R','Pullover','Palm.L','Palm.R')}
    tests = [('Pleats','Leg.L'),('Pleats','Leg.R'),('Pullover','Leg.L'),('Pullover','Leg.R'),
             ('Pleats','Pullover'),('Palm.L','Palm.R')]
else:
    regions = {name:('Fighter',ids) for name,ids in {
        'skirt':(1,8),'legs':(7,12),'sleeve.R':(2,4,20,22),'sleeve.L':(3,5,19,21),
        'hand.L':(14,),'hand.R':(16,)}.items()}
    tests = [('skirt','legs'),('sleeve.R','sleeve.L'),('sleeve.R','legs'),('sleeve.L','legs'),
             ('hand.L','hand.R')]

# Evaluate the actual skinned positions, caching topology but never posed geometry.
geometry = {}
for key,(name,ids) in regions.items():
    mesh = scene.objects[name].data
    faces = [tuple(t.vertices) for t in mesh.loop_triangles if ids is None or t.material_index in ids]
    if not faces:
        raise ValueError('No faces for '+key)
    indices,local = np.unique(np.asarray(faces).ravel(),return_inverse=True)
    geometry[key] = name,indices,local.reshape(-1,3).tolist()

pairs = {a+' / '+b:[] for a,b in tests}
floor = []
for frame in range(scene.frame_start,scene.frame_end+1):
    scene.frame_set(frame)
    graph = bpy.context.evaluated_depsgraph_get()
    trees,coords = {},{}
    for key,(name,indices,faces) in geometry.items():
        if name not in coords:
            o = scene.objects[name].evaluated_get(graph)
            points = np.empty(3*len(o.data.vertices),dtype='f')
            o.data.vertices.foreach_get('co',points)
            m = np.array(o.matrix_world)
            coords[name] = points.reshape(-1,3)@m[:3,:3].T+m[:3,3]
        region = coords[name][indices]
        if key in ('skirt','Pleats'):
            floor.append(float(region[:,2].min()))
        trees[key] = BVHTree.FromPolygons(region.tolist(),faces,all_triangles=True)
    for a,b in tests:
        hits = trees[a].overlap(trees[b])
        if hits:
            pairs[a+' / '+b].append([frame,len(hits)])

report = dict(profile=profile,frames=len(floor),minimum_hem_m=min(floor),
              intersecting_frames={k:len(v) for k,v in pairs.items()},frame_and_pair_count=pairs)
print('CLOTH',report['intersecting_frames'],'floor',report['minimum_hem_m'])
Path(bpy.data.filepath).with_name('intersections.json').write_text(json.dumps(report,indent=2),encoding='utf8')
