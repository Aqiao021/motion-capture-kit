"""Check cross-actor surface intersections in the saved cinematic edit."""
from pathlib import Path
import bpy
import json
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def check(steps=1,report=None,cast='AB'):
    scene = bpy.context.scene
    d = Path(bpy.data.filepath).parent
    actors = [(key,None,{o.name:o for o in scene.objects if o.type=='MESH' and
               o.parent and o.parent.name==key}) for key in cast]
    assert all(len(a[2])>=1 for a in actors)
    collisions = {}
    faces = {}
    for tick in range((scene.frame_end-1)*steps+1):
        f = 1+tick/steps
        scene.frame_set(1+tick//steps,subframe=(tick%steps)/steps)
        graph = bpy.context.evaluated_depsgraph_get()
        actors_data = []
        for root,rig,meshes in actors:
            boxes = {}
            for k,o in meshes.items():
                mesh = o.evaluated_get(graph)
                bounds = np.array([mesh.matrix_world@Vector(p) for p in mesh.bound_box])
                boxes[k] = (bounds.min(0),bounds.max(0),mesh)
            actors_data.append(boxes)
        cache = {}
        def tree(o):
            if o.name not in cache:
                if o.name not in faces:
                    faces[o.name] = [tuple(p.vertices) for p in o.data.polygons]
                xyz = np.empty(len(o.data.vertices)*3,'f')
                o.data.vertices.foreach_get('co',xyz)
                m = np.array(o.matrix_world)
                p = xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
                cache[o.name] = BVHTree.FromPolygons(p.tolist(),faces[o.name])
            return cache[o.name]
        if 'CapturedSword' in scene.objects:
            blade = scene.objects['CapturedSword'].evaluated_get(graph)
            bounds = np.array([blade.matrix_world@Vector(p) for p in blade.bound_box])
            for actor in actors_data:
                for k,(lo,hi,o) in actor.items():
                    if np.all(lo<=bounds.max(0)) and np.all(hi>=bounds.min(0)):
                        # The first 12 faces are the gripped hilt and guard.
                        hits = [(a,b) for a,b in tree(blade).overlap(tree(o)) if a>=12]
                        if hits:
                            collisions.setdefault('Blade / '+k,[]).append((f,len(hits)))
        from itertools import combinations
        for first,second in combinations(actors_data,2):
            for k,(lo,hi,o) in first.items():
                for j,(l,h,p) in second.items():
                    if np.all(lo<=h) and np.all(l<=hi):
                        overlaps = tree(o).overlap(tree(p))
                        if overlaps:
                            collisions.setdefault(k+' / '+j,[]).append((f,len(overlaps)))
    (report or d/'collisions.json').write_text(json.dumps(dict(samples=tick+1, fps=steps*scene.render.fps, overlaps=collisions),indent=2))
    print('PAIRS',[(k,len(v),v[0],v[-1]) for k,v in collisions.items()])
    assert not collisions, collisions


if __name__ == '__main__':
    check()
