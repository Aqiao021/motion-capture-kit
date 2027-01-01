"""Measure the closest approach along the attack axis with evaluated Blender meshes."""
import sys
import json
from pathlib import Path

import bpy
import numpy as np

scene = bpy.context.scene
out = Path(sys.argv[-1])
# Offset one opponent for the entire beat, generated *before* the final foot IK.
# start, end (zero based inclusive), opponent, horizontal direction in source XZ
windows = [(20,39,'B',0,1),(62,83,'C',0,1),(103,115,'B',0,-1),
           (140,158,'C',0,1),(175,188,'B',.78,-.625)]


def vertices(actor,graph):
    o = scene.objects['Suit'+actor].evaluated_get(graph)
    xyz = np.empty(len(o.data.vertices)*3,'f')
    o.data.vertices.foreach_get('co',xyz)
    m = np.array(o.matrix_world)
    return xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]


def gap(a,b):
    # Bin the two silhouette coordinates. Include the eight adjacent bins to
    # account for spaces between sampled vertices on the rendered surface.
    cell = .015
    origin = np.minimum(a.min(0),b.min(0))
    size = (np.maximum(a.max(0),b.max(0))-origin)/cell
    width = int(size[0])+5
    depth = np.full(width*(int(size[1])+5),-np.inf)
    def bins(p):
        x,y = np.floor((p[:,:2]-origin[:2])/cell).astype(int).T
        return (y+2)*width+x+2
    np.maximum.at(depth,bins(a),a[:,2])
    ids = bins(b)
    return min(float(np.min(b[:,2]-depth[ids+i+j*width])) for i in (-1,0,1) for j in (-1,0,1))


adjustments = []
for start,end,op,x,z in windows:
    axis = np.array([x,-z,0.])
    axis /= np.linalg.norm(axis)
    mat = np.stack([[axis[1],-axis[0],0.],[0.,0.,1.],axis],axis=1)
    distances = []
    for tick in range(start*2,end*2+1):
        scene.frame_set(1+tick//2,subframe=(tick%2)*.5)
        graph = bpy.context.evaluated_depsgraph_get()
        distances.append(gap(vertices('A',graph)@mat,vertices(op,graph)@mat))
    d = min(distances)
    if not np.isfinite(d):
        raise ValueError('No common silhouette')
    shift = float(np.clip(.015-d,-.22,.45))
    print('SPACING',op,start,end,round(d,4),round(shift,4))
    adjustments.append(dict(actor=op,start=start,end=end,delta=[shift*axis[0],-shift*axis[1]],
                            closest_frame=start+1+distances.index(d)/2,original_gap_m=d))
out.write_text(json.dumps(adjustments,indent=2))
