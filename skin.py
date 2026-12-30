"""Optional approximate weights for new finger bones on already skinned hands."""
import bpy
from mathutils import Vector
import numpy as np


def fit_hand(target,meshes,wrist,forearm,side,generated):
    digits = ("Thumb","Index","Middle","Ring","Pinky")
    names = [[side+"Hand"+d+str(i) for i in range(1,4)] for d in digits]
    if not all(n in generated for row in names for n in row):
        return {"status":"keep_existing"}
    origin = target.data.bones[wrist].head_local
    arm = origin-target.data.bones[forearm].head_local
    length = arm.length
    if length<1e-6:
        return {"status":"invalid_forearm"}
    axis = np.array(arm.normalized())
    ids,points = [],[]
    for obj in meshes:
        if obj.type!="MESH" or wrist not in obj.vertex_groups or obj.data.users!=1:
            continue
        if any(n in obj.vertex_groups for row in names for n in row):
            continue
        transform = target.matrix_world.inverted()@obj.matrix_world
        index = obj.vertex_groups[wrist].index
        for v in obj.data.vertices:
            weight = next((g.weight for g in v.groups if g.group==index),0.)
            if weight<.6:
                continue
            rel = transform@v.co-origin
            if rel.length<.82*length and rel.dot(Vector(axis))>-.10*length:
                ids.append((obj,v.index,weight,len([g for g in v.groups if g.weight>.001])))
                points.append(tuple(rel))
    if len(points)<60:
        return {"status":"not_enough_hand_vertices"}
    cloud = np.array(points)
    reach = float(np.percentile(cloud@axis,98))
    if not .14*length<reach<.8*length:
        return {"status":"ambiguous_hand_extent"}
    centered = cloud-np.outer(cloud@axis,axis)
    spread = np.linalg.eigh(np.cov(centered.T))[1][:,-1]
    first = target.data.bones[names[0][0]].head_local-origin
    if np.dot(spread,first)<0:
        spread = -spread
    lo,hi = np.percentile(cloud@spread,[4,96])
    if not .10*length<hi-lo<.68*length:
        return {"status":"ambiguous_hand_width"}
    across = (cloud@spread-lo)/(hi-lo)
    along = cloud@axis/reach
    anchors = np.array([.94,.72,.49,.26,.055])
    # Fit each chain to its own section, with an explicit distal coverage check.
    chains,changes = [],[]
    for j,center in enumerate(anchors):
        band = abs(across-center)<.15
        base = .12 if j==0 else .32
        if (band & (along>base+.18)).sum()<6:
            return {"status":"incomplete_digit_coverage"}
        tip = min(1.08,float(np.percentile(along[band],98)))
        ts = base+(tip-base)*np.array([0,.43,.75,1])
        chain = []
        for t in ts:
            near = band & (abs(along-t)<.14)
            mean = np.mean(cloud[near],axis=0) if near.any() else np.mean(cloud[band],axis=0)
            p = mean+axis*(t*reach-mean@axis)+spread*(lo+center*(hi-lo)-mean@spread)
            chain.append(origin+Vector(p))
        chains.append(chain)
    for i,(obj,vid,w,count) in enumerate(ids):
        if count>2 or not -.09<=across[i]<=1.09:
            continue
        j = int(np.argmin(abs(anchors-across[i])))
        chain = chains[j]
        ts = np.array([(p-origin).dot(arm.normalized())/reach for p in chain])
        if along[i]<ts[0]-.06:
            continue
        transfer = np.clip((along[i]-ts[0]+.06)/.18,0,1)
        fraction = float(transfer*transfer*(3-2*transfer))
        if fraction<.001:
            continue
        x = float(np.interp(along[i],(ts[:-1]+ts[1:])/2,[0,1,2]))
        a = min(1,int(x))
        changes.append((obj,vid,w,j,fraction,a,x-a))
    if len(changes)<30 or len({c[3] for c in changes})<5:
        return {"status":"insufficient_weight_support"}
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for row,chain in zip(names,chains):
            for k,name in enumerate(row):
                bone = target.data.edit_bones[name]
                bone.head,bone.tail = chain[k],chain[k+1]
                bone.use_deform = True
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for obj,vid,w,j,fraction,a,x in changes:
        obj.vertex_groups[wrist].add([vid],w*(1-fraction),"REPLACE")
        for name,share in zip(names[j][a:a+2],[1-x,x]):
            if share<=0:
                continue
            group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
            group.add([vid],w*fraction*share,"REPLACE")
    return dict(status="approximate",vertices=len(changes),bones=sum(names,[]))
