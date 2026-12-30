"""Inspect deformed surfaces after all corrections. Frame IDs are 1-based."""
import json
import re
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


def separated_meshes(scene):
    """Conservative inspection of separate garment and body objects, without editing them."""
    names = {"skirt":("skirt","pleats","dress","裙"), "legs":("thigh","leg","腿"),
             "sleeves":("sleeve","袖"), "coat":("coat","cape","披风","外套")}
    groups = {k:[] for k in names}
    for obj in scene.objects:
        if obj.type!="MESH" or not obj.data.polygons:
            continue
        key = re.sub(r"[^a-z一-龥]","",obj.name.lower())
        matches = [k for k,tags in names.items() if any(key.startswith(tag) for tag in tags)]
        if len(matches)==1:
            groups[matches[0]].append(obj.name)
    tests = [(garment,leg) for role in ("skirt","coat","sleeves")
             for garment in groups[role] for leg in groups["legs"]]
    regions = {name:(name,None) for pair in tests for name in pair}
    return regions,tests,set(groups["skirt"]+groups["coat"])


def audit(scene,profile):
    hems = {"skirt","Pleats"}
    if not profile:
        regions,tests,hems = separated_meshes(scene)
        if not tests:
            return dict(status="unverified",reason="no clothing profile",review_frames=[])
        profile = "separate_meshes"
    elif profile=='pleated':
        regions = {k:(k,None) for k in ('Pleats','Leg.L','Leg.R','Pullover','Palm.L','Palm.R')}
        tests = [('Pleats','Leg.L'),('Pleats','Leg.R'),('Pullover','Leg.L'),('Pullover','Leg.R'),
                 ('Pleats','Pullover'),('Palm.L','Palm.R')]
    else:
        regions = {name:('Fighter',ids) for name,ids in {
            'skirt':(1,8),'legs':(7,12),'sleeve.R':(2,4,20,22),'sleeve.L':(3,5,19,21),
            'hand.L':(14,),'hand.R':(16,)}.items()}
        tests = [('skirt','legs'),('sleeve.R','sleeve.L'),('sleeve.R','legs'),('sleeve.L','legs'),
                 ('hand.L','hand.R')]

    if any(name not in scene.objects for name,_ in regions.values()):
        return dict(status="unverified",reason="missing mesh",review_frames=[])
    # Evaluate the actual skinned positions, caching topology but never posed geometry.
    geometry = {}
    for key,(name,ids) in regions.items():
        mesh = scene.objects[name].data
        faces = [tuple(t.vertices) for t in mesh.loop_triangles if ids is None or t.material_index in ids]
        if not faces:
            return dict(status="unverified",reason="empty region "+key,review_frames=[])
        indices,local = np.unique(np.asarray(faces).ravel(),return_inverse=True)
        geometry[key] = name,indices,local.reshape(-1,3).tolist()

    pairs = {a+' / '+b:[] for a,b in tests}
    floor = {}
    for frame in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        trees,coords = {},{}
        for key,(name,indices,faces) in geometry.items():
            if name not in coords:
                o = scene.objects[name].evaluated_get(graph)
                if (len(o.data.vertices)!=len(scene.objects[name].data.vertices)
                        or len(o.data.polygons)!=len(scene.objects[name].data.polygons)):
                    return dict(status="unverified",reason="topology changed",review_frames=[])
                points = np.empty(3*len(o.data.vertices),dtype='f')
                o.data.vertices.foreach_get('co',points)
                m = np.array(o.matrix_world)
                coords[name] = points.reshape(-1,3)@m[:3,:3].T+m[:3,3]
            region = coords[name][indices]
            if key in hems:
                floor[frame] = min(floor.get(frame,float("inf")),float(region[:,2].min()))
            trees[key] = BVHTree.FromPolygons(region.tolist(),faces,all_triangles=True)
        for a,b in tests:
            hits = trees[a].overlap(trees[b])
            if hits:
                pairs[a+' / '+b].append([frame,len(hits)])

    report = dict(profile=profile,frames=scene.frame_end-scene.frame_start+1,minimum_hem_m=min(floor.values(),default=None),
                  intersecting_frames={k:len(v) for k,v in pairs.items()},frame_and_pair_count=pairs)
    floor_hits = [i for i,z in floor.items() if z<-.001]
    review = sorted(set(floor_hits).union(f for values in pairs.values() for f,_ in values))
    report.update(status="review" if review else "clear",floor_frames=floor_hits,
                  review_frames=review)
    return report


def inspect_character(scene,arm,folder):
    from garment import profile_for
    current = scene.frame_current
    try:
        result = audit(scene,profile_for(arm,scene.objects))
    finally:
        scene.frame_set(current)
    (folder/"intersections.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    return result
