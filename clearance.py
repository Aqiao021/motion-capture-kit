"""Bake hair clearance against the evaluated costume in the moving torso frame."""
import numpy as np
import bpy
from mathutils import Vector


def positions(obj, graph=None):
    mesh = obj.evaluated_get(graph) if graph else obj
    xyz = np.empty(3*len(mesh.data.vertices),dtype='f')
    mesh.data.vertices.foreach_get('co',xyz)
    m = np.asarray(mesh.matrix_world)
    return xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]


def envelope(points, obstacles, axis, step=.009):
    """Local depth grid dilated by one cell to cover gaps between samples."""
    uv = [j for j in range(3) if j!=axis]
    origin = np.minimum(points[:,uv].min(0),obstacles[:,uv].min(0))
    def cells(p):
        return np.floor((p[:,uv]-origin)/step).astype(int)+1
    a,b = cells(points),cells(obstacles)
    shape = np.maximum(a.max(0),b.max(0))+2
    if shape.max()>2048:
        raise ValueError("Unexpected garment dimensions")
    grid = np.full(shape,-np.inf)
    np.maximum.at(grid,tuple(b.T),obstacles[:,axis])
    depth = np.maximum.reduce([grid[a[:,0]+i,a[:,1]+j] for i in (-1,0,1) for j in (-1,0,1)])
    return np.maximum(0.,depth+.004-points[:,axis])


def anticipate(track,fps):
    # Look ahead into imminent contact and release more gradually afterwards.
    result = track.copy()
    for i in range(len(result)-2,-1,-1):
        result[i] = max(result[i],result[i+1]-.30/fps)
    for i in range(1,len(result)):
        result[i] = max(result[i],result[i-1]-.19/fps)
    return result


def fit_clearance(arm,profile,fps):
    scene = bpy.context.scene
    robe = profile=="robe"
    world = arm.matrix_world.copy()
    inv = world.inverted()
    spine = arm.pose.bones['Spine' if robe else 'UpperChest']
    rest = world@spine.bone.matrix_local
    frames = range(scene.frame_start,scene.frame_end+1)
    groups = []
    if robe:
        obj = scene.objects['Fighter']
        mat = np.zeros(len(obj.data.vertices),int)
        for p in obj.data.polygons:
            mat[list(p.vertices)] = p.material_index
        hair = mat==0
        obstacle = np.isin(mat,[2,3,4,5,6,19,20,21,22])
        # A reaching forearm can project onto the collar in plan view
        # despite being far in front of the fringe. Use only the shoulder
        # portion of the sleeve to lift the short side locks.
        shoulder = np.isin(mat,[2,3,4,5]) & (positions(obj)[:,2]>.598)
        coll = obj
    else:
        coll = scene.objects['Pullover']
        obstacle = slice(None)
    for side,sign in [('L',1),('R',-1)]:
        if not robe:
            obj = scene.objects['Hair.'+side]
            hair = np.ones(len(obj.data.vertices),bool)
        x,y,z = positions(obj).T
        # Keep the scalp attached. Fade into two distinct escape directions
        # for the fringe and the long hair behind each shoulder.
        for front in (True,False):
            active = hair & ((y<-.025)==front) & (x*sign>=0) if robe else hair & ((y<.016)==front)
            falloff = np.clip(((.802 if robe else 1.30)-z)/(.074 if robe else .087),0,1)
            ids = np.flatnonzero(active & (falloff>.001))
            if not len(ids):
                continue
            direction = np.eye(3)[2]
            if robe:
                direction = np.array([-.64*sign,0.,.768375]) if front else np.eye(3)[1]
            groups.append((obj,ids,falloff[ids],direction,side+('F' if front else 'B')))
    tracks = [[] for _ in groups]
    rotations = []
    for frame in frames:
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        delta = world@spine.matrix@rest.inverted()
        rotations.append(delta.to_3x3())
        inverse = np.array(delta.inverted())
        local = {}
        for mesh in {coll,*(g[0] for g in groups)}:
            local[mesh] = positions(mesh,graph)@inverse[:3,:3].T+inverse[:3,3]
        body = local[coll][obstacle]
        for track,(mesh,ids,w,d,label) in zip(tracks,groups):
            use = w>.37
            pts = local[mesh][ids[use]]
            fringe = robe and label.endswith("F")
            if fringe:
                # Sweep the tips diagonally toward the centre of the chest
                # instead of compressing the lock along its full length.
                basis = np.column_stack(([d[2],0.,-d[0]],[0.,1.,0.],d))
                needed = envelope(pts@basis,local[coll][shoulder]@basis,2)
            else:
                needed = envelope(pts,body,int(d.argmax()))
            limit = .056 if fringe else (.112 if robe else .085)
            track.append(min(limit,float(np.max(needed/w[use],initial=0))))
    scene.frame_set(scene.frame_start)
    # Duplicate each existing influence as a translating child. Existing hair
    # rotations still drive the roots and the inertial movement of the ends.
    plans,parents = [],{}
    for obj,ids,w,d,label in groups:
        for i,weight in zip(ids,w):
            vertex = obj.data.vertices[int(i)]
            entries = []
            for g in vertex.groups:
                name = obj.vertex_groups[g.group].name
                if name not in arm.data.bones or not g.weight:
                    continue
                child = 'Clear.'+label+'.'+name
                parents[child] = (name,label)
                entries.extend([(name,g.weight*(1-weight)),(child,g.weight*weight)])
            if entries:
                plans.append((obj,int(i),sorted(entries,key=lambda q:-q[1])[:4]))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for key,(parent,label) in parents.items():
            base = arm.data.edit_bones[parent]
            b = arm.data.edit_bones.new(key)
            b.head,b.tail,b.roll,b.parent = base.head,base.tail,base.roll,base
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj,i,entries in plans:
        for j in [g.group for g in obj.data.vertices[i].groups]:
            obj.vertex_groups[j].remove([i])
        total = sum(w for _,w in entries)
        for name,w in entries:
            if w>0:
                group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
                group.add([i],float(w/total),'REPLACE')
    motions = {label:(Vector(d),anticipate(track,fps))
               for track,(_,_,_,d,label) in zip(tracks,groups)}
    for i,frame in enumerate(frames):
        scene.frame_set(frame)
        for key,(parent,label) in parents.items():
            direction,amount = motions[label]
            b = arm.pose.bones[key]
            basis = (world@arm.pose.bones[parent].matrix).to_3x3()
            b.location = basis.inverted()@(rotations[i]@direction)*float(amount[i])
            b.keyframe_insert(data_path='location',frame=frame,group=key)
    scene.frame_set(scene.frame_start)
    return {k:round(max(v)*1000,2) for k,(_,v) in motions.items()}
