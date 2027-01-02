"""Render the paired BVHs with two original, rigid-skinned practice suits."""
import bpy, sys, math, json
from mathutils import Vector
from pathlib import Path
from math import pi, sin, cos

folder = Path(sys.argv[-1]).resolve()
strike = '--strike' in sys.argv
relay = '--relay' in sys.argv or strike
clash = folder.name=='clash'
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.fps = 30
s.frame_start,s.frame_end = 1,142 if strike else 282 if relay else 91 if clash else 130
actors = 'AB'
catalog = '--catalog' in sys.argv
if catalog:
    clip_id=sys.argv[sys.argv.index('--catalog')+1]
    clip=next(c for c in json.loads((folder/'manifest.json').read_text(encoding='utf8'))['clips'] if c['id']==clip_id)
    actors=actors[:len(clip['actors'])]
    s.frame_end=clip['frames']
if strike and (folder/'moves.json').exists():
    moves = json.loads((folder/'moves.json').read_text())
    s.frame_end = moves['frames']
    actors = moves.get('actors','AB')
s.world = bpy.data.worlds.new('Studio')
s.world.color = (.54,.60,.69)


def mat(name,rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb,1)
    shader = next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = (*rgb,1)
    shader.inputs['Roughness'].default_value = .48
    return m


black = mat('Rubber',(.018,.026,.046))
dark = mat('Carbon',(.048,.07,.103))
light = mat('Porcelain',(.81,.86,.9))
alloy = mat('Titanium',(.25,.313,.39))
glass = mat('Visor',(.008,.02,.032))
yellow = mat('Marker',(1,.65,.101))
evade = strike and (folder/'evasion.json').exists()
def prepare_interpolation(arm):
    """Track quaternion signs before adding quarter frames for fast passes."""
    import numpy as np
    curves = arm.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
    quat = {}
    for curve in curves:
        for k in curve.keyframe_points:
            k.co.x = 1+4*(k.co.x-1)
            k.interpolation = 'LINEAR'
        if curve.data_path.endswith('rotation_quaternion'):
            quat.setdefault(curve.data_path,[]).append(curve)
        curve.update()
    for group in quat.values():
        prev = None
        for keys in zip(*(c.keyframe_points for c in group)):
            value = np.array([k.co.y for k in keys])
            if prev is not None and value@prev<0:
                value *= -1
                for key,v in zip(keys,value):
                    key.co.y = float(v)
            prev = value
        for curve in group:
            curve.update()


def support_keys():
    """Compensate for interpolation below the floor between source frames."""
    import numpy as np
    for arm,suit in rigs:
        pelvis = arm.pose.bones['Hips']
        world = arm.matrix_world.to_3x3()@pelvis.bone.matrix_local.to_3x3()
        up = world.inverted()@Vector((0,0,1))
        ids = np.array([v.index for v in suit.data.vertices
                        if suit.vertex_groups[v.groups[0].group].name.endswith('Foot')])
        edits = []
        for frame in range(1,s.frame_end+1):
            if (frame-1)%4==0:
                continue
            s.frame_set(frame)
            o = suit.evaluated_get(bpy.context.evaluated_depsgraph_get())
            xyz = np.empty(len(o.data.vertices)*3,dtype='f')
            o.data.vertices.foreach_get('co',xyz)
            floor = (xyz.reshape(-1,3)[ids]@np.array(o.matrix_world[2][:3])).min()+o.matrix_world[2][3]
            edits.append((frame,pelvis.location.copy()+up*max(0.,-float(floor))))
        for frame,location in edits:
            pelvis.location = location
            pelvis.keyframe_insert(data_path='location',frame=frame)
    s.frame_set(1)


rigs = []
for i,name in enumerate(actors):
    bpy.ops.import_anim.bvh(filepath=str(folder/((clip_id+'_' if catalog else '')+name+'.bvh')),axis_forward='-Z',axis_up='Y',
                            frame_start=1,rotate_mode='QUATERNION',global_scale=1.)
    arm = bpy.context.object
    arm.name = name
    if evade:
        prepare_interpolation(arm)
    arm.animation_data.action.name = folder.name+'_'+name
    color = mat('Cobalt',(.035,.30,.62)) if i else mat('Vermilion',(.89,.115,.048))
    if i==2:
        color = mat('Jade',(.04,.46,.28))
    led = mat('Lens',(.072,.92,1)) if i else yellow
    # Model in source space. Build a single weighted mesh per actor.
    vertices,faces,weights,materials,indices = [],[],{},[],[]
    def convert(p):
        return Vector((p[0],-p[2],p[1]))
    def shell(bone,offset,size,m,power=1.,axis=1,taper=0.):
        idx = len(vertices)
        center = arm.data.bones[bone].head_local+convert(offset)
        def signed(v):
            return math.copysign(abs(v)**power,v)
        rings,steps = 10,20
        for j in range(rings+1):
            t = pi*(j/rings-.5)
            for k in range(steps):
                angle = k*2*pi/steps
                xyz = [signed(cos(t)*cos(angle)),signed(sin(t)),signed(cos(t)*sin(angle))]
                xyz[1],xyz[axis] = xyz[axis],xyz[1]
                for c in range(3):
                    if c!=axis:
                        xyz[c] *= (1+taper*xyz[axis])
                vertices.append(center+convert([a*b for a,b in zip(xyz,size)]))
        weights.setdefault(bone,[]).extend(range(idx,len(vertices)))
        if m not in materials:
            materials.append(m)
        for j in range(rings):
            for k in range(steps):
                a = idx+j*steps+k
                b = idx+j*steps+(k+1)%steps
                face = (a,a+steps,b+steps,b)
                faces.append(face if axis==1 else face[::-1])
                indices.append(materials.index(m))

    shell('Hips',(0,.012,0),(.151,.108,.097),black,.63)
    shell('Hips',(0,.08,0),(.151,.028,.101),alloy,.49)
    shell('Hips',(0,.082,.103),(.048,.021,.009),color,.35)
    shell('Spine',(0,-.023,0),(.122,.113,.088),dark,.68)
    for j in range(3):
        shell('Spine',(0,-.038+.051*j,.082),(.089,.023,.019),black,.55)
    shell('Chest',(0,-.014,0),(.185,.172,.107),dark,.75,taper=.16)
    shell('Chest',(0,.039,.014),(.195,.108,.107),color,.62,taper=.13)
    shell('Chest',(0,.09,.116),(.103,.014,.012),light,.44)
    shell('Chest',(0,.086,-.096),(.091,.029,.009),black,.39)
    shell('Chest',(0,.086,-.105),(.063,.008,.005),led,.36)
    shell('Neck',(0,.008,0),(.069,.098,.07),black,.74)
    shell('Head',(0,.043,0),(.115,.139,.122),light,.74)
    shell('Head',(0,.048,.075),(.114,.064,.068),glass,.57)
    shell('Head',(0,.058,.138),(.069,.009,.008),led,.46)
    shell('Head',(0,.17,-.005),(.042,.017,.083),color,.62)
    for side,sign in [('Left',1),('Right',-1)]:
        shell('Head',(.108*sign,.041,0),(.024,.047,.048),dark,.64)
        shell('Head',(.127*sign,.041,0),(.011,.029,.031),color,.59)
        upper,lower,foot = [side+k for k in ('UpLeg','Leg','Foot')]
        shell(upper,(0,-.207,0),(.076,.222,.077),dark,.77,taper=.13)
        shell(upper,(0,-.196,0),(.083,.134,.084),light,.6,taper=.10)
        shell(upper,(.076*sign,-.18,.013),(.014,.085,.043),color,.44)
        shell(lower,(0,0,0),(.069,.07,.067),black)
        shell(lower,(0,-.024,.055),(.059,.079,.024),color,.65)
        shell(lower,(0,-.214,0),(.061,.182,.063),dark,.81,taper=.17)
        shell(lower,(0,-.236,.03),(.057,.146,.045),light,.61,taper=.22)
        shell(lower,(0,-.398,0),(.055,.064,.052),black)
        shell(foot,(0,.006,.057),(.071,.056,.136),dark,.54)
        shell(foot,(0,-.047,.062),(.076,.018,.146),black,.39)
        shell(foot,(0,.009,.131),(.072,.033,.071),color,.61)
        upper,lower,hand = [side+k for k in ('Arm','ForeArm','Hand')]
        shell(upper,(0,0,0),(.085,.085,.081),color,.79)
        shell(upper,(.142*sign,0,0),(.151,.057,.058),dark,.8,0)
        shell(upper,(.142*sign,0,0),(.069,.063,.064),light,.53,0)
        shell(lower,(0,0,0),(.063,.061,.061),black)
        shell(lower,(.127*sign,0,0),((.092,.058,.058) if relay else (.106,.066,.066)),color,.62,0,-sign*.15)
        shell(lower,(.194*sign,0,0),((.016,.049,.049) if relay else (.019,.067,.067)),light,.45,0)
        if relay or (catalog and 'skill' in clip):
            shell(lower,(.228*sign,0,0),(.033,.032,.032),black,.76,0)
            shell(hand,(0,0,0),(.023,.018,.022),dark,.78)
            if strike and not (folder/'clinch.flag').exists() and ((i==0 and sign<0) or (i==1 and sign>0 and not (folder/'disarm.json').exists())):
                x = .054*sign
                shell(hand,(x,-.03,.006),(.012,.012,.123),black,.37,2)
                shell(hand,(x,-.03,.11),(.035,.035,.013),yellow,.37,2)
                if ((folder/'kick.json').exists() or (folder/'weight.json').exists()):
                    # Double-edged faceted blade in the grip bone's rest space.
                    shell(hand,(x,-.03,.11),(.058,.018,.016),alloy,.5,2)
                    shell(hand,(x,-.03,-.118),(.021,.02,.026),yellow,.54,2)
                    start = len(vertices)
                    origin = arm.data.bones[hand].head_local
                    for d,w in ((.12,.032),(.63,.026),(.745,.016),(.805,.00015)):
                        for dx,dy in [(w,0),(0,.009),(-w,0),(0,-.009)]:
                            vertices.append(origin+convert((x+dx,-.03+dy,d)))
                    weights[hand].extend(range(start,len(vertices)))
                    for j in range(3):
                        for k in range(4):
                            a = start+j*4+k
                            b = start+j*4+(k+1)%4
                            faces.append((a,b,b+4,a+4))
                            indices.append(materials.index(light if k in (0,2) else alloy))
                else:
                    shell(hand,(x,-.03,.465),(.017,.017,.34),color,.22,2)
                    shell(hand,(x,-.03,.779),(.017,.017,.026),yellow,.25,2)
            shell(hand,(.043*sign,0,0),(.046,.017,.042),dark,.6)
            shell(hand,(.044*sign,.016,0),(.033,.006,.033),color,.55)
            for digit in ('Index','Middle','Ring','Pinky','Thumb'):
                for j,length in enumerate((.035,.025,.02),1):
                    bone = hand+digit+str(j)
                    length *= {'Middle':1.08,'Pinky':.81}.get(digit,1.)
                    shell(bone,(sign*length*.5,0,0),(length*.55,.009,.009),
                          light if j==1 else black,.74,0)
        else:
            shell(hand,(0,0,0),(.061,.058,.057),dark,.65)
        if clash and ((i==0 and sign==-1) or (i==1 and sign==1)):
            shell(hand,(0,.036,0),(.023,.167,.023),black,.53)
            shell(hand,(0,.131,0),(.069,.014,.047),alloy,.46)
            shell(hand,(0,.468,0),(.021,.338,.034),color,.42)
            shell(hand,(-.02,.49,0),(.004,.282,.009),led,.43)
            shell(hand,(0,.782,0),(.022,.024,.035),light,.51)
    if relay:
        for sign in [-1,1]:
            shell('Hips',(sign*.143,.075,-.059),(.034,.023,.04),alloy,.57)
        for prefix in ('SashL','SashR','Plume'):
            hair = prefix=='Plume'
            length = .054 if hair else .055
            for j in range(6):
                bone = prefix+str(j)
                w = (.032 if hair else .033)*(1-.1*j if hair else (.52 if j==0 else 1-.035*j))
                if not hair and ((folder/'kick.json').exists() or (folder/'weight.json').exists()):
                    w *= .70
                shell(bone,(0,-length*.48,0),(.013 if hair else .007,length*.61,w),
                      alloy if hair else (yellow if j==4 else color),.48)
                if not hair:
                    shell(bone,(0,-length*.45,w*.8),(.008,length*.58,.004),light,.48)
    mesh = bpy.data.meshes.new('Suit'+name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    suit = bpy.data.objects.new(mesh.name,mesh)
    s.collection.objects.link(suit)
    for m in materials:
        mesh.materials.append(m)
    for p,j in zip(mesh.polygons,indices):
        p.material_index = j
        p.use_smooth = True
    suit.parent = arm
    for bone,ids in weights.items():
        suit.vertex_groups.new(name=bone).add(ids,1.,'REPLACE')
    suit.modifiers.new('Armature','ARMATURE').object = arm
    rigs.append((arm,suit))

if relay and not strike:
    import numpy as np
    staff = np.load(folder/'staff.npy')
    bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.012,depth=.644,rotation=(0,pi/2,0))
    rod = bpy.context.object
    rod.name = 'Staff'
    rod.data.materials.append(yellow)
    for f,(x,y,z) in enumerate(staff,1):
        rod.location = x,-z,y
        rod.keyframe_insert('location',frame=f)

if evade:
    s.frame_end = 1+4*(s.frame_end-1)
    s.render.fps = 120
    support_keys()


def inspect():
    from mathutils.bvhtree import BVHTree
    import numpy as np
    data = []
    for arm,suit in rigs:
        faces = [tuple(poly.vertices) for poly in suit.data.polygons]
        names = [suit.vertex_groups[suit.data.vertices[vs[0]].groups[0].group].name for vs in faces]
        data.append((suit,faces,names))
    contacts = {}
    extras = {}
    groups = []
    for suit,faces,names in data:
        labels_i = [suit.vertex_groups[v.groups[0].group].name for v in suit.data.vertices]
        groups.append({key:np.array([j for j,k in enumerate(labels_i) if k.startswith(key)])
                       for key in ('LeftHand','RightHand','Plume','SashL','SashR')})
    parts = []
    for suit,faces,names in data:
        def group(k):
            for prefix in ('Plume','SashR','SashL','LeftHand','RightHand'):
                if k.startswith(prefix):
                    return prefix
            return k
        blocks = {}
        for face,k in zip(faces,names):
            blocks.setdefault(group(k),[]).append(face)
        parts.append({k:(np.unique(v),v) for k,v in blocks.items()})
    gaps = {}
    labels = np.array([data[0][0].vertex_groups[v.groups[0].group].name for v in data[0][0].data.vertices])
    low = [[] for _ in actors]
    samples = range(1,s.frame_end+1)
    for f in samples:
        s.frame_set(f)
        graph = bpy.context.evaluated_depsgraph_get()
        trees = []
        for i,(suit,faces,names) in enumerate(data):
            o = suit.evaluated_get(graph)
            pts = np.empty(len(o.data.vertices)*3,dtype='f')
            o.data.vertices.foreach_get('co',pts)
            m = np.array(o.matrix_world)
            pts = pts.reshape(-1,3)@m[:3,:3].T+m[:3,3]
            v = pts[:,2].argmin()
            low[i].append((round(float(pts[v,2]),5),f,suit.vertex_groups[suit.data.vertices[int(v)].groups[0].group].name))
            if relay:
                for key in (() if strike else ('LeftHand','RightHand')):
                    ids = groups[i][key]
                    sample = pts[ids]
                    v = sample-np.array(rod.location)
                    radius = np.hypot(v[:,1],v[:,2])
                    if np.any((abs(v[:,0])<.322)&(radius<.0119)):
                        for bone in set(suit.vertex_groups[suit.data.vertices[int(idx)].groups[0].group].name
                                        for idx in ids[(abs(v[:,0])<.322)&(radius<.0119)]):
                            extras.setdefault(str(i)+bone+'Rod',[]).append(f)
                bounds = {k:(pts[idx].min(0),pts[idx].max(0)) for k,(idx,_) in parts[i].items()}
                cache = {}
                def body(k):
                    if k not in cache:
                        idx,fs = parts[i][k]
                        cache[k] = BVHTree.FromPolygons(pts[idx].tolist(),np.searchsorted(idx,fs).tolist())
                    return cache[k]
                for k in groups[i]:
                    for other in parts[i]:
                        if other==k or other==k.replace('Hand','ForeArm') or (k.startswith('Sash') and other=='Hips') or (k=='Plume' and other=='Head'):
                            continue
                        if np.any(bounds[k][1]<bounds[other][0]) or np.any(bounds[other][1]<bounds[k][0]):
                            continue
                        if body(k).overlap(body(other)):
                            extras.setdefault(str(i)+k+'/'+other,[]).append(f)
            if i==0:
                red = pts
            trees.append(BVHTree.FromPolygons(pts.tolist(),faces))
        if (folder/'kick.json').exists() and 39<=f<=43:
            indices = parts[0]['RightFoot'][0]
            gaps.setdefault('kick',[]).append((min(trees[1].find_nearest(v)[3] for v in red[indices]),f))
        if relay and not strike:
            tool = BVHTree.FromPolygons([rod.matrix_world@v.co for v in rod.data.vertices],
                                        [tuple(p.vertices) for p in rod.data.polygons])
            for idx,tree in enumerate(trees):
                for k in {data[idx][2][a] for a,b in tree.overlap(tool)}:
                    extras.setdefault(str(idx)+k+'/Staff',[]).append(f)
        if not relay and not clash and 19 <= f <= 50:
            for limb in ('LeftHand','RightHand','RightLeg'):
                dist = min(trees[1].find_nearest(v)[3] for v in red[labels==limb])
                gaps.setdefault(limb,[]).append((dist,f))
        for pair in {(data[0][2][a],data[1][2][b]) for a,b in trees[0].overlap(trees[1])}:
            contacts.setdefault('/'.join(pair),[]).append(f)
    print('NEAREST',{k:min(v) for k,v in gaps.items()})
    print('CONTACTS',contacts)
    print('GROUND',min(low[0]),min(low[1]))
    print('BELOW',[(y,f,k) for row in low for y,f,k in row if y<-.002][:15])
    (folder/'surfaces.json').write_text(json.dumps(dict(samples=len(samples),extra=extras,gaps=gaps,overlap=contacts,ground=low),indent=2))
    s.frame_set(1)


if not catalog and '--quick' not in sys.argv:
    inspect()
if '--audit' in sys.argv:
    sys.exit(0)
s.frame_set(1)
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(mat('Mat',(.27,.327,.39) if strike else (.62,.693,.766)))
ink = mat('Court',(.61,.53,.38) if strike else (.225,.31,.40))
for r in (1.887,1.904,.38):
    bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=.004,major_segments=180,minor_segments=6)
    bpy.context.object.data.materials.append(ink)
for j in range(32):
    t = pi*j/16
    bpy.ops.mesh.primitive_cube_add(location=(1.842*cos(t),1.842*sin(t),.0004),scale=(.026,.004,.0003),rotation=(0,0,t))
    bpy.context.object.data.materials.append(ink)
bpy.ops.object.camera_add(location=(-6,1.21,2.35))
s.camera = c = bpy.context.object
c.data.type = 'ORTHO'
c.data.ortho_scale = 5.14 if strike else 4.72 if clash else 4.46 if relay else 4.11
c.rotation_euler = (Vector((0,0 if clash or relay else -.38,1.21 if strike else 1.04 if clash else .855 if relay else .785))-c.location).to_track_quat('-Z','Y').to_euler()
s.render.engine = 'BLENDER_WORKBENCH'
s.display.shading.light = 'STUDIO'
s.display.shading.color_type = 'MATERIAL'
s.display.shading.studio_light = 'paint.sl'
s.display.shading.show_cavity = True
s.display.shading.cavity_type = 'WORLD'
s.display.shading.show_shadows = True
s.display.shading.shadow_intensity = .32
s.display.render_aa = '5'
s.view_settings.view_transform = 'Standard'
s.view_settings.exposure = .45
s.render.resolution_x,s.render.resolution_y = 1280,720
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'JPEG'
s.render.image_settings.quality = 97
if catalog:
    import runpy
    render=runpy.run_path(str(Path(__file__).with_name('arts_render.py')))['render']
    render(s,c,folder,clip,mat)
elif '--sample' in sys.argv:
    frames = (1,12,23,32,45,52,58,62,69,78) if clash else (1,20,38,46,51,57,64,78,95,107)
    if relay:
        frames = (1,18,30,45,55,64,96,140,188,220)
    if evade:
        frames = (13,25,28,33,47,60,81,88,110,125)
    elif strike:
        frames = (11,21,23,35,41,65,69,98,103,111)
    if (folder/'weight.json').exists():
        frames = (18,27,37,44,49,71,81,88,105,126)
    elif (folder/'kick.json').exists():
        frames = (23,32,36,38,40,41,44,48,65,103)
    for j,f in enumerate(frames):
        s.frame_set(1+4*(f-1) if evade else f)
        s.render.filepath = str(folder/('pose%d.jpg'%j))
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'Lab.blend'))
    modes = bpy.ops.export_scene.gltf.get_rna_type().properties["export_animation_mode"].enum_items
    bpy.ops.export_scene.gltf(filepath=str(folder/'Lab.glb'),export_format='GLB',
        export_animations=True,export_animation_mode='ACTIVE_ACTIONS' if 'ACTIVE_ACTIONS' in modes.keys() else 'ACTIONS',export_frame_range=True,
        export_force_sampling=True)
    if evade:
        for f in range(1,s.frame_end+1,4):
            s.frame_set(f)
            s.render.filepath = str(folder/'view'/('%04d.jpg'%((f-1)//4+1)))
            bpy.ops.render.render(write_still=True)
    else:
        s.render.filepath = str(folder/'view')+'/'
        if '--no-preview' not in sys.argv:
            bpy.ops.render.render(animation=True)
