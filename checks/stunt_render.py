"""Render the paired BVHs with two original, rigid-skinned practice suits."""
import bpy, sys, math, json
from mathutils import Vector
from pathlib import Path
from math import pi, sin, cos

folder = Path(sys.argv[-1]).resolve()
clash = folder.name=='clash'
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.fps = 30
s.frame_start,s.frame_end = 1,91 if clash else 130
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
rigs = []
for i,name in enumerate('AB'):
    bpy.ops.import_anim.bvh(filepath=str(folder/(name+'.bvh')),axis_forward='-Z',axis_up='Y',
                            frame_start=1,rotate_mode='QUATERNION',global_scale=1.)
    arm = bpy.context.object
    arm.name = name
    arm.animation_data.action.name = folder.name+'_'+name
    color = mat('Cobalt',(.035,.30,.62)) if i else mat('Vermilion',(.89,.115,.048))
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
        shell(lower,(.127*sign,0,0),(.106,.066,.066),color,.62,0,-sign*.15)
        shell(lower,(.194*sign,0,0),(.019,.067,.067),light,.45,0)
        shell(hand,(0,0,0),(.061,.058,.057),dark,.65)
        if clash and ((i==0 and sign==-1) or (i==1 and sign==1)):
            shell(hand,(0,.036,0),(.023,.167,.023),black,.53)
            shell(hand,(0,.131,0),(.069,.014,.047),alloy,.46)
            shell(hand,(0,.468,0),(.021,.338,.034),color,.42)
            shell(hand,(-.02,.49,0),(.004,.282,.009),led,.43)
            shell(hand,(0,.782,0),(.022,.024,.035),light,.51)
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

def inspect():
    from mathutils.bvhtree import BVHTree
    import numpy as np
    data = []
    for arm,suit in rigs:
        faces = [tuple(poly.vertices) for poly in suit.data.polygons]
        names = [suit.vertex_groups[suit.data.vertices[vs[0]].groups[0].group].name for vs in faces]
        data.append((suit,faces,names))
    contacts = {}
    gaps = {}
    labels = np.array([data[0][0].vertex_groups[v.groups[0].group].name for v in data[0][0].data.vertices])
    low = [[],[]]
    for f in range(1,s.frame_end+1):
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
            if i==0:
                red = pts
            trees.append(BVHTree.FromPolygons(pts.tolist(),faces))
        if not clash and 19 <= f <= 50:
            for limb in ('LeftHand','RightHand','RightLeg'):
                dist = min(trees[1].find_nearest(v)[3] for v in red[labels==limb])
                gaps.setdefault(limb,[]).append((dist,f))
        for pair in {(data[0][2][a],data[1][2][b]) for a,b in trees[0].overlap(trees[1])}:
            contacts.setdefault('/'.join(pair),[]).append(f)
    print('NEAREST',{k:min(v) for k,v in gaps.items()})
    print('CONTACTS',contacts)
    print('GROUND',min(low[0]),min(low[1]))
    print('BELOW',[(y,f,k) for row in low for y,f,k in row if y<-.002][:15])
    (folder/'surfaces.json').write_text(json.dumps(dict(gaps=gaps,overlap=contacts,ground=low),indent=2))
    s.frame_set(1)


inspect()
s.frame_set(1)
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(mat('Mat',(.62,.693,.766)))
ink = mat('Court',(.225,.31,.40))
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
c.data.ortho_scale = 4.72 if clash else 4.11
c.rotation_euler = (Vector((0,0 if clash else -.38,1.04 if clash else .785))-c.location).to_track_quat('-Z','Y').to_euler()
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
if '--sample' in sys.argv:
    frames = (1,12,23,32,45,52,58,62,69,78) if clash else (1,20,38,46,51,57,64,78,95,107)
    for j,f in enumerate(frames):
        s.frame_set(f)
        s.render.filepath = str(folder/('pose%d.jpg'%j))
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'Lab.blend'))
    bpy.ops.export_scene.gltf(filepath=str(folder/'Lab.glb'),export_format='GLB',
        export_animations=True,export_animation_mode='ACTIVE_ACTIONS',export_frame_range=True,
        export_force_sampling=True)
    s.render.filepath = str(folder/'view')+'/'
    bpy.ops.render.render(animation=True)
