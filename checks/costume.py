"""Dress the blade rig with a fitted two-tone practice uniform and Ink head parts."""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

V = Vector
pi = math.pi


def dye(name,color):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color,1)
    return result


def bind(obj,arm,weights):
    obj.parent = arm
    for bone,indices in weights.items():
        g = obj.vertex_groups.new(name=bone)
        g.add(indices,1.,'REPLACE')
    obj.modifiers.new('Skin','ARMATURE').object = arm


def face(arm,parts,i):
    for key,template in parts.items():
        me = template.data.copy()
        ob = bpy.data.objects.new(arm.name+'.'+key,me)
        bpy.context.scene.collection.objects.link(ob)
        origin = arm.data.bones['Head'].head_local
        # Rest-space assets in metres, front faces -Y.
        offset = V((0,.002,1.252))
        me.transform(Matrix.Translation(origin+V((0,0,-.021)))@
                     Matrix.Scale(1.055,4)@Matrix.Translation(-offset)@template.matrix_world)
        ob.vertex_groups.clear()
        bind(ob,arm,{'Head':list(range(len(me.vertices)))})
        mat = me.materials[0].copy()
        me.materials[0] = mat
        nodes = mat.node_tree.nodes
        node = next(n for n in nodes if n.type=='TEX_IMAGE')
        image = node.image
        if i and key.startswith(('Hair','Fringe','Sidelock')):
            image = image.copy()
            pixels = np.empty(len(image.pixels),dtype='f')
            image.pixels.foreach_get(pixels)
            rgb = pixels.reshape(-1,4)[:,:3]
            value = rgb.mean(1)**.46
            rgb[:] = np.minimum(1,np.array([.105,.158,.227])+value[:,None]*[1.28,1.44,1.55])
            image.pixels.foreach_set(pixels)
            image.update()
            image.pack()
        nodes.clear()
        node = nodes.new('ShaderNodeTexImage')
        node.image = image
        sh = nodes.new('ShaderNodeBsdfPrincipled')
        out = nodes.new('ShaderNodeOutputMaterial')
        mat.node_tree.links.new(node.outputs['Color'],sh.inputs['Base Color'])
        mat.node_tree.links.new(sh.outputs[0],out.inputs['Surface'])
        nodes.active = node


def streamers(arm,i):
    """Tapered ponytail and split coat tails on the six-link simulated chains."""
    colors = [dye('Hair tips',(.51,.77,.92) if i else (.025,.018,.041)),
              dye('Highlight',(.84,.94,1) if i else (.117,.081,.167)),
              dye('Coat',(.105,.30,.54) if i else (.51,.032,.024)),
              dye('Seam',(.98,.57,.18)),dye('Reverse',(.046,.056,.105))]
    vertices,polys,slots,weights = [],[],[],{}
    for prefix in ('Plume','SashL','SashR'):
        hair = prefix=='Plume'
        for lock in ([-1,0,1] if hair else [0]):
            origin = arm.data.bones[prefix+'0'].head_local
            for row in range(7):
                w = (.025 if hair else .050)*([.65,1,1,.93,.78,.56,.04][row] if hair else [.74,.85,.98,1,.96,.9,.8][row])
                start = len(vertices)
                for k in range(12):
                    a = k*pi/6
                    x = w*math.cos(a)+lock*(.014+.004*row)
                    y = (.020 if hair else .008)*math.sin(a)
                    z = -row*(.054 if hair else .055)
                    if hair:
                        z += abs(lock)*.008*row
                    elif row==6:
                        z += .036*abs(math.cos(a))
                    weights.setdefault(prefix+str(min(5,row)),[]).append(len(vertices))
                    vertices.append(origin+V((x,y,z)))
                    if row:
                        u,v = start+k,start+(k+1)%12
                        polys.append((u,v,v-12,u-12))
                        slots.append((1 if k in (2,8) else 0) if hair else
                                     (3 if k in (0,5,6,11) or row==5 else 2 if k<6 else 4))
    mesh = bpy.data.meshes.new('Tails')
    mesh.from_pydata(vertices,[],polys)
    for mat in colors:
        mesh.materials.append(mat)
    for p,idx in zip(mesh.polygons,slots):
        p.material_index = idx
        p.use_smooth = True
    obj = bpy.data.objects.new('Tails'+arm.name,mesh)
    bpy.context.scene.collection.objects.link(obj)
    bind(obj,arm,weights)


def clothes(arm,i,flow=False):
    suit = bpy.data.objects['Suit'+arm.name]
    bm = bmesh.new()
    bm.from_mesh(suit.data)
    layer = bm.verts.layers.deform.active
    def keep(v):
        name = suit.vertex_groups[next(iter(v[layer].keys()))].name
        return 'Hand' in name or 'Foot' in name or (not flow and name.startswith('Sash'))
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not keep(v)],context='VERTS')
    bm.to_mesh(suit.data)
    bm.free()
    navy = dye('Ink',(.021,.027,.055))
    shade = dye('Shade',(.048,.058,.101))
    shell = dye('Jacket',(.15,.38,.59) if i else (.61,.053,.039))
    lining = dye('Facing',(.59,.77,.92) if i else (.98,.34,.12))
    snow = dye('Silk',(.90,.86,.79))
    brass = dye('Thread',(.99,.57,.16))
    skin = dye('Neck',(.91,.585,.478))
    palette = [navy,shade,shell,lining,snow,brass,skin]
    verts,faces,ids,groups = [],[],[],{}
    def tube(rows,axis=2,sign=1,center=0,fold=0):
        n = 32
        start = len(verts)
        for j,(bone,d,w,h,mat) in enumerate(rows):
            for k in range(n):
                a = k*2*pi/n
                r = 1+fold*math.cos(8*a)
                u,v = w*math.cos(a)*r,h*math.sin(a)*r
                groups.setdefault(bone,[]).append(len(verts))
                xyz = (center+u,v,d) if axis==2 else (sign*d,u,.49+v)
                verts.append(xyz)
                if j:
                    p = start+(j-1)*n+k
                    q = start+(j-1)*n+(k+1)%n
                    face = (p,q,q+n,p+n)
                    faces.append(face if axis==2 or sign==1 else face[::-1])
                    ids.append(palette.index(mat))
    tube([('Hips',-.091,.118,.088,navy),('Hips',-.036,.16,.109,navy),
          ('Hips',.02,.165,.117,shell),('Hips',.04,.152,.11,brass),
          ('Hips',.066,.143,.10,navy),('Hips',.135,.126,.094,navy),
          ('Spine',.147,.127,.096,brass),('Spine',.171,.125,.09,shell),
          ('Spine',.243,.142,.095,shell),('Chest',.327,.163,.117,shell),
          ('Chest',.4,.175,.112,shell),('Chest',.47,.187,.09,shell),
          ('Chest',.511,.16,.077,shell),('Chest',.535,.076,.067,lining),
          ('Neck',.554,.062,.059,snow),('Neck',.59,.05,.049,navy),
          ('Neck',.596,.045,.044,brass),('Neck',.68,.048,.047,skin)])
    for side,s in [('Left',1),('Right',-1)]:
        a,b,c = [side+k for k in ('Arm','ForeArm','Hand')]
        tube([(a,.118,.046,.045,shell),(a,.16,.076,.061,shell),
              (a,.213,.079,.068,shell),(a,.272,.069,.067,shell),
              (a,.31,.072,.071,lining),(a,.321,.073,.073,brass),
              (a,.405,.084,.082,shell),(a,.45,.089,.088,shell),
              (a,.459,.09,.089,brass),(a,.47,.09,.087,navy),
              (b,.49,.061,.06,lining),(b,.523,.055,.054,shade),
              (b,.587,.05,.048,navy),(b,.596,.05,.047,brass),
              (b,.66,.042,.04,shade),(b,.678,.04,.037,navy),
              (b,.686,.039,.036,brass),(b,.733,.028,.027,navy),
              (c,.757,.022,.018,navy)],0,s,fold=.035)
        a,b = [side+k for k in ('UpLeg','Leg')]
        tube([(b,-.881,.045,.049,navy),(b,-.784,.048,.046,navy),
              (b,-.771,.05,.048,brass),(b,-.688,.059,.057,shade),
              (b,-.656,.061,.059,navy),(b,-.543,.061,.064,navy),
              (b,-.531,.065,.065,brass),(b,-.49,.063,.062,shade),
              (b,-.446,.061,.062,navy),(a,-.4,.063,.062,shade),
              (a,-.352,.072,.069,shade),(a,-.22,.079,.078,navy),
              (a,-.204,.093,.092,lining),(a,-.192,.097,.098,brass),
              (a,-.135,.093,.094,shell),(a,-.055,.087,.092,shell),
              ('Hips',.011,.08,.088,shell)],center=s*.095,fold=.022)
    me = bpy.data.meshes.new('Wrap')
    me.from_pydata(verts,[],faces)
    for m in palette:
        me.materials.append(m)
    for p,j in zip(me.polygons,ids):
        p.material_index = j
        p.use_smooth = True
    ob = bpy.data.objects.new('Wrap'+arm.name,me)
    bpy.context.scene.collection.objects.link(ob)
    bind(ob,arm,groups)


def outfit(path,flow=False,actors='AB'):
    names = ['Face','Hair.L','Hair.R','Eye.L','Eye.R','Sidelock.L','Fringe.L']
    with bpy.data.libraries.load(str(path),link=False) as (src,dst):
        if not set(names)<=set(src.objects):
            raise ValueError('Ink rest meshes required')
        dst.objects = names.copy()
    parts = dict(zip(names,dst.objects))
    for i,key in enumerate(actors):
        arm = bpy.data.objects[key]
        clothes(arm,i,flow)
        if i==2:
            wrap = bpy.data.objects['Wrap'+key]
            for mat in wrap.data.materials:
                if mat.name.startswith('Jacket'):
                    mat.diffuse_color = (.075,.335,.275,1)
                elif mat.name.startswith('Facing'):
                    mat.diffuse_color = (.56,.84,.62,1)
        if flow:
            streamers(arm,i)
        face(arm,parts,i)
    bpy.context.scene.display.shading.color_type = 'TEXTURE'
