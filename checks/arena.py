"""Blender: inspect and render two baked GLBs on the same timeline."""
import sys,json,math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

d = Path(sys.argv[-1]).resolve()
meta = json.loads((d/'duel.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
actors = []
for i,name in enumerate('AB'):
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(d/name/'character.glb'))
    objects = set(scene.objects)-before
    meshes = {o.name.removesuffix('.001'):o for o in objects if o.type=='MESH' and any(m.type=='ARMATURE' for m in o.modifiers)}
    rig, = [o for o in objects if o.type=='ARMATURE']
    root = bpy.data.objects.new('Fighter '+name,None)
    scene.collection.objects.link(root)
    for o in objects:
        if not o.parent:
            o.parent = root
    root.rotation_euler.z = i*math.pi
    actors.append((root,rig,meshes))
skeleton = actors[0][1]
bones = skeleton.data.bones
def head(k):
    return skeleton.matrix_world@bones[k].head_local
scale = ((head('UpperLeg.L')-head('LowerLeg.L')).length+(head('LowerLeg.L')-head('Foot.L')).length)/.86
spacing = meta['spacing']*scale
for i,(root,rig,meshes) in enumerate(actors):
    root.location.y = (.5-i)*spacing
scene.frame_start,scene.frame_end = 1,169
scene.frame_set(1)
if '--audit' in sys.argv:
    def cloud(mesh,graph):
        o = mesh.evaluated_get(graph)
        xyz = np.empty(len(o.data.vertices)*3,'f')
        o.data.vertices.foreach_get('co',xyz)
        m = np.array(o.matrix_world)
        return xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    from mathutils.bvhtree import BVHTree
    results = []
    contacts = []
    for cue in meta['attempts']:
        a = cue['attacker']
        b = 1-a
        side = cue['side'][0]
        t = cue['frame']
        row = []
        targets = ('Sleeve.R','Palm.R','Fingers.R') if cue['guard'] else ('Pullover','Sleep mode')
        for f in range(t-4,t+5):
            scene.frame_set(f)
            graph = bpy.context.evaluated_depsgraph_get()
            glove = np.concatenate([cloud(m,graph) for k,m in actors[a][2].items()
                                    if k.endswith('.'+side) and k.startswith(('Palm','Fingers','Thumb','Little','Ring'))])
            hits = {}
            for key in targets:
                if key not in actors[b][2]:
                    continue
                obj = actors[b][2][key]
                xyz = cloud(obj,graph)
                faces = [tuple(p.vertices) for p in obj.data.polygons]
                tree = BVHTree.FromPolygons(xyz.tolist(),faces)
                gap = min(tree.find_nearest(p)[3] for p in glove.tolist())
                hits[key] = round(1000*gap,2)
            row.append([f,hits])
        results.append(row)
        gap,frame,part = min((v,f,k) for f,h in row for k,v in h.items())
        contacts.append(dict(cue,nearest_frame=frame,target=part,gap_mm=gap,
                             within_tolerance=gap<=6 and abs(frame-t)<=2))
        print('GAP',t,[(f,min(h.items(),key=lambda p:p[1],default=None)) for f,h in row])
    print('SCALE',scale,spacing)
    (d/'contacts.json').write_text(json.dumps(contacts,indent=2))
    (d/'gap.json').write_text(json.dumps(results))
    sys.exit(0)
if '--pairs' in sys.argv:
    from mathutils.bvhtree import BVHTree
    collisions = {}
    faces = {}
    for f in range(1,170):
        scene.frame_set(f)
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
        for k,(lo,hi,o) in actors_data[0].items():
            for j,(l,h,p) in actors_data[1].items():
                if np.all(lo<=h) and np.all(l<=hi):
                    overlaps = tree(o).overlap(tree(p))
                    if overlaps:
                        collisions.setdefault(k+' / '+j,[]).append((f,len(overlaps)))
    (d/'collisions.json').write_text(json.dumps(collisions,indent=2))
    print('PAIRS',[(k,len(v),v[0],v[-1]) for k,v in collisions.items()])
    sys.exit(0)
def material(name,color):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    return m


# Give the second instance a distinct training jacket without editing its file.
for k,o in actors[1][2].items():
    if k in ('Pullover','Sleeve.L','Sleeve.R','KnitLining'):
        o.data.materials.clear()
        o.data.materials.append(material('Marine',(.12,.32,.46)))
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(material('Studio',(.72,.79,.86)))
for radius,width in [(1.15,.007),(1.18,.0025),(.29,.002)]:
    bpy.ops.mesh.primitive_torus_add(major_radius=radius,minor_radius=width,major_segments=128,location=(0,0,.0001))
    bpy.context.object.data.materials.append(material('Ring',(.28,.39,.52)))
for y in (-.52,.52):
    bpy.ops.mesh.primitive_cube_add(location=(0,y,.0001),scale=(.42,.009,.0001))
    bpy.context.object.data.materials.append(material('Line',(.69,.28,.19) if y>0 else (.06,.28,.43)))
bpy.ops.object.camera_add(location=(-5,1.07,1.91))
scene.camera = c = bpy.context.object
c.rotation_euler = (Vector((0,-.14,.755))-c.location).to_track_quat('-Z','Y').to_euler()
c.data.type = 'ORTHO'
c.data.ortho_scale = 3.26
scene.render.engine = 'BLENDER_WORKBENCH'
s = scene.display.shading
s.light = 'STUDIO'
s.color_type = 'TEXTURE'
s.studio_light = 'paint.sl'
scene.display.render_aa = '5'
scene.view_settings.exposure = .48
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 97
scene.render.filepath = str(d/'take')+'/'
if '--sample' in sys.argv:
    for f in (1,24,38,44,77,85,112,125,132,147):
        scene.frame_set(f)
        scene.render.filepath = str(d/('still%03d.jpg'%f))
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(d/'Duel.blend'))
    bpy.ops.export_scene.gltf(filepath=str(d/'Duel.glb'),export_format="GLB",
        export_animations=True,export_animation_mode="ACTIVE_ACTIONS",export_force_sampling=True,
        export_frame_range=True)
    if '--export' not in sys.argv:
        bpy.ops.render.render(animation=True)
        c.location = (-4,-1.75,1.65)
        c.rotation_euler = (Vector((0,-.08,1.02))-c.location).to_track_quat('-Z','Y').to_euler()
        c.data.ortho_scale = 2.31
        scene.render.filepath = str(d/'close')+'/'
        bpy.ops.render.render(animation=True)
