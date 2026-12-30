"""Optional Blender bake for two supported flat-ground costumes. All units in metres."""
from math import atan2, pi, sin
from fabric import Springs
from mathutils import Vector, Matrix, Quaternion
import bpy


def ramp(x):
    x = min(1., max(0., x))
    return x*x*(3-2*x)


def profile_for(arm, objects):
    counts = {o.name:len(o.data.vertices) for o in objects if o.type=='MESH'}
    if all(counts.get(k)==n for k,n in [('Pleats',8210),('Leg.L',4577),('Leg.R',3944),
                                       ('Pullover',9420),('Little ghost',1864),('Ghost',485),('Sleeve.L',4106),('Sleeve.R',4034),('Hair.L',8245),('Hair.R',11619)]):
        if all(k in arm.data.bones for k in ('SkirtFront.L','SkirtFront.R','UpperLeg.L','UpperLeg.R')):
            return 'pleated'
    if counts.get('Fighter')==125057 and all(k in arm.data.bones for k in ('Coat','Elbow_L','Elbow_R','Hair')):
        mesh = bpy.data.objects['Fighter']
        if [s.name for s in mesh.material_slots]==['Part_%02d'%i for i in range(23)]:
            return 'robe'
    return None


def knit_lining(arm, objects, mapping):
    """Bridge the pleated model's open armholes and waist with a skinned underlayer."""
    from math import cos
    # Rest-space elliptical sections (height, half-width, half-depth, forward offset).
    sections = [(.734,.128,.076,0),(.765,.132,.080,0),(.802,.128,.083,.006),
                (.845,.113,.07,.002),(.913,.108,.067,0),(.982,.114,.073,0),
                (1.033,.119,.069,0),(1.072,.115,.057,0),(1.104,.075,.045,0)]
    n = 48
    verts, faces = [], []
    for j,(z,rx,ry,front) in enumerate(sections):
        for i in range(n):
            t = 2*pi*i/n
            verts.append((rx*cos(t),ry*sin(t)-front,z))
            if j:
                a,b = (j-1)*n+i,(j-1)*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
    mesh = bpy.data.meshes.new('KnitLining')
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj = bpy.data.objects.new('KnitLining',mesh)
    bpy.context.scene.collection.objects.link(obj)
    objects.add(obj)
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    obj.modifiers.new('Skin','ARMATURE').object = arm
    for color in [(.018,.015,.027,1),(.245,.15,.19,1)]:
        mat = bpy.data.materials.new('Lining')
        mat.use_nodes = True
        shader = next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        shader.inputs['Base Color'].default_value = color
        shader.inputs['Roughness'].default_value = .86
        mat.diffuse_color = color
        mesh.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
        p.material_index = int(p.index>=3*n)
    for k in ('Hips','Spine','Chest'):
        g = obj.vertex_groups.new(name=mapping[k])
        for i,(x,y,z) in enumerate(verts):
            low = 1-ramp((z-.80)/.14)
            high = ramp((z-.94)/.145)
            weight = {'Hips':low,'Spine':1-low-high,'Chest':high}[k]
            if weight>0:
                g.add([i],weight,'REPLACE')



def bake_clothing(arm, objects, mapping, fps, fabric="auto", dynamic=False):
    profile = profile_for(arm, objects)
    if not profile:
        return {'status':'unsupported'}
    scene = bpy.context.scene
    scene.frame_set(scene.frame_start)
    world = arm.matrix_world.copy()
    inv = world.inverted()
    hip = mapping['Hips']
    bones = {}
    def control(name, parent, point):
        bones[name] = (parent, Vector(point))

    if profile=='pleated':
        for i in range(9):
            for suffix in 'LR':
                control('Drape'+suffix+str(i),hip,(0,.12-.03*i,.795))
        control('Knit',hip,(0,-.12,.8))
    else:
        for i in range(4):
            for suffix in (('L','C','R') if dynamic else ('',)):
                control('Train'+suffix+str(i),hip,(0,.04,.51-.14*i))
        control('Apron',hip,(0,-.10,.53))
        control('Tassel',hip,(0,-.11,.40))
        for side,sign in [('Left',1),('Right',-1)]:
            for i in range(2):
                control(side+'Silk'+str(i),mapping[side+'ForeArm'],(sign*.176,-.05,.51-.10*i))
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for name,(parent,point) in bones.items():
            b = arm.data.edit_bones.new(name)
            b.head = inv@point
            b.tail = inv@(point+Vector((0,0,-.025)))
            b.parent = arm.data.edit_bones[parent]
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')

    def apply_weights(o, weights):
        groups = {}
        transform = o.matrix_world
        for vertex in o.data.vertices:
            x,y,z = transform@vertex.co
            data = weights(x,y,z,vertex.index)
            if not data:
                continue
            residual = max(0.,1-sum(data.values()))
            if residual>1e-5:
                for g in vertex.groups:
                    data[o.vertex_groups[g.group].name] = g.weight*residual
            for idx in [g.group for g in vertex.groups]:
                o.vertex_groups[idx].remove([vertex.index])
            keep = sorted(((w,n) for n,w in data.items() if w>1e-5),reverse=True)[:4]
            total = sum(w for w,_ in keep)
            for w,name in keep:
                if name not in groups:
                    groups[name] = o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
                groups[name].add([vertex.index],w/total,'REPLACE')

    def band(prefix,t,n):
        t = min(n-1., max(0.,t))
        i = min(n-2,int(t))
        return {prefix+str(i):1-(t-i),prefix+str(i+1):t-i}

    if profile=='pleated':
        if dynamic:
            # Spread elbow bending over a sleeve-length interval. A sharp
            # switch at the inner elbow folds distant triangles together.
            for side,suffix in [('Left','L'),('Right','R')]:
                upper,lower = [mapping[side+k] for k in ('Arm','ForeArm')]
                a,b,c = [world@arm.data.bones[mapping[side+k]].head_local
                         for k in ('Arm','ForeArm','Hand')]
                axis = ((b-a).normalized()+(c-b).normalized()).normalized()
                span = (c-a).length*.37
                def sleeve(x,y,z,index):
                    w = ramp(.5+(Vector((x,y,z))-b).dot(axis)/(2*span))
                    cap = ramp((z-.968)/.13)*ramp((.24-abs(x))/.095)*.82
                    return {upper:(1-w)*(1-cap),lower:w*(1-cap),mapping[side+'Shoulder']:cap}
                apply_weights(bpy.data.objects['Sleeve.'+suffix],sleeve)
        def pleat(x,y,z,i):
            w = .5+(ramp(.5+x/.276)-.5)*(.62+.38*ramp((.794-z)/.062))
            return {k:v*t for suffix,t in [('L',w),('R',1-w)]
                    for k,v in band('Drape'+suffix,(.12-y)/.03,9).items()}
        # Tailor the hidden waist seam, tapering the adjustment to zero on exposed legs.
        for key in ('Leg.L','Leg.R','Pullover'):
            o = bpy.data.objects[key]
            inverse = o.matrix_world.inverted()
            for v in o.data.vertices:
                p = o.matrix_world@v.co
                if key=='Pullover':
                    w = ramp((.875-p.z)/.084)
                    p.x *= 1+.127*w
                    p.y *= 1+.14*w
                else:
                    w = ramp((p.z-.668)/.087)
                    p.x *= 1-.165*w
                    p.y *= 1-.145*w
                v.co = inverse@p
        apply_weights(bpy.data.objects['Pleats'],pleat)
        for key in ('Ghost','Little ghost'):
            apply_weights(bpy.data.objects[key],lambda *args:{'DrapeL8':1.})
        def knit(x,y,z,i):
            w = ramp((.903-z)/.11)*ramp((.048-y)/.137)
            if dynamic:
                w = max(w, ramp((.862-z)/.085)*.43*ramp((.105-y)/.115))
            return {'Knit':w} if w>.001 else None
        apply_weights(bpy.data.objects['Pullover'],knit)
    else:
        obj = bpy.data.objects['Fighter']
        mat = {i:p.material_index for p in obj.data.polygons for i in p.vertices}
        def robe(x,y,z,i):
            part = mat.get(i)
            if part in (1,8) and z<.565:
                front = 1. if part==8 else ramp((-.021-y)/.043)
                if dynamic:
                    w = ramp(abs(x)/.155)
                    data = {k:t*v for suffix,t in [('L' if x>0 else 'R',w),('C',1-w)]
                            for k,v in band('Train'+suffix,(.495-z)/.143,4).items()}
                else:
                    data = band('Train',(.495-z)/.143,4)
                bow = ramp((.443-z)/.105) if part==8 else 0
                w = ramp((.565-z)/.068)
                return {**{k:v*(1-front)*w for k,v in data.items()},
                        'Apron':front*(1-bow)*w,'Tassel':front*bow*w}
            if part in (2,3,4,5,19,20,21,22) and z<(.56 if dynamic else .54):
                side = 'Left' if x>0 else 'Right'
                w = ramp((.54-z-.5*max(0,abs(x)-.196))/.117)
                if dynamic:
                    # Keep cuff decorations on the same curve as the sleeve.
                    w = min(1.,max(0.,(.56-z)/.19))
                bottom = ramp((.451-z)/.13)
                return {side+'Silk0':w*(1-bottom),side+'Silk1':w*bottom} if w>.001 else None
        inverse = obj.matrix_world.inverted()
        for v in obj.data.vertices:
            if mat.get(v.index) in (7,12):
                p = obj.matrix_world@v.co
                w = ramp((p.z-.396)/.12)
                p.x *= 1-.15*w
                p.y = -.033+(p.y+.033)*(1-.25*w)
                v.co = inverse@p
        apply_weights(obj,robe)
        hem = [obj.matrix_world@v.co for v in obj.data.vertices if mat.get(v.index)==1 and
               (obj.matrix_world@v.co).z<.068]

    rest = {b.name:world@b.matrix_local for b in arm.data.bones}
    last = {}
    def pose(name):
        return world@arm.pose.bones[name].matrix
    def place(name,transform):
        parent = bones[name][0]
        local = (pose(parent)@rest[parent].inverted()@rest[name]).inverted()@transform@rest[name]
        p = arm.pose.bones[name]
        p.rotation_mode = 'QUATERNION'
        q = local.to_quaternion()
        if name in last and q.dot(last[name])<0:
            q.negate()
        last[name] = q
        p.rotation_quaternion = q
        p.location = local.translation
        for path in ('rotation_quaternion','location'):
            p.keyframe_insert(data_path=path,frame=frame,group=name)

    def pivot(origin,rot,offset=(0,0,0)):
        return Matrix.Translation(origin+Vector(offset))@rot.to_matrix().to_4x4()@Matrix.Translation(-origin)

    if fabric=="auto":
        fabric = "silk" if profile=="robe" else "cotton"
    spring = Springs(fps,fabric)
    if dynamic:
        from secondary import Secondary
        driver = Secondary(profile,fabric,arm,rest,pose,mapping,fps)
    for frame in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(frame)
        hips = pose(hip)@rest[hip].inverted()
        # For the unarmed squat, allow the palms to meet but keep wrists apart.
        axis = hips.to_quaternion()@Vector((1,0,0))
        if dynamic:
            driver.step(frame,hips)
        if profile=='robe' and not dynamic:
            # Broad sleeves need space at the elbows even with both wrists apart.
            for side,sign in [('Left',1),('Right',-1)]:
                key = mapping[side+'Arm']
                p = arm.pose.bones[key]
                delta = (pose(mapping[side+'ForeArm']).translation-pose(key).translation).normalized()
                spread = .115+.445*ramp(-delta.z)
                turn = delta.rotation_difference((delta+sign*axis*spread).normalized())
                q = pose(key).to_quaternion()
                p.rotation_quaternion = p.rotation_quaternion@q.inverted()@turn@q
                p.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=key)
            bpy.context.view_layer.update()
        wrists = [pose(mapping[side+'Hand']).translation for side in ('Left','Right')]
        gap = (wrists[0]-wrists[1]).dot(axis)
        size = .192 if profile=='pleated' else .112
        opening = ramp((size*1.5-gap)/(size*1.35))*(.475 if profile=="pleated" else .40)
        if opening>0 and not dynamic:
            for side,sign in [('Left',1),('Right',-1)]:
                b = arm.pose.bones[mapping[side+'ForeArm']]
                direction = (pose(mapping[side+'Hand']).translation-pose(b.name).translation).normalized()
                turn = direction.rotation_difference((direction+axis*sign*opening).normalized())
                q = pose(b.name).to_quaternion()
                b.rotation_quaternion = b.rotation_quaternion@q.inverted()@turn@q
                b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=b.name)
            bpy.context.view_layer.update()
        def bend(side):
            d = hips.inverted().to_3x3()@(pose(mapping[side+'Leg']).translation-
                                           pose(mapping[side+'UpLeg']).translation)
            return atan2(-d.y,-d.z)
        left,right = bend('Left'),bend('Right')
        angle = min(1.68,max(0.,.75*max(left,right)+.125*(left+right)-.035))
        echo = spring.lag('flex',angle,2.2,.42)
        if profile=='pleated':
            for i in range(9):
                f = ramp((i-2)/5.7)
                a = angle*(.95*f+.055) + echo*(.22-.16*f)
                z = sin(angle)*(.044*f-.009*(1-f))
                center = Vector((0,.12-.03*i,.795))
                for suffix,sign in [('L',1),('R',-1)]:
                    flare = (.052 if sign>0 else .03)*ramp(angle/1.52)*sin(pi*i/8)**2
                    offset = (sign*flare,-.039*sin(angle)*f,z)
                    # A free edge follows its own side's leg, while the shared lift
                    # above still protects both thighs during a bend.
                    knee = left if sign>0 else right
                    ripple = spring.lag(suffix+str(i),knee,2.15+.85*f,.38)
                    swing = a+.12*ripple*(1-.7*f)
                    if dynamic:
                        # Allow the back panels to yield to a trailing thigh.
                        retreat = max(0.,-knee)*ramp((4-i)/4)
                        swing -= .96*retreat
                        swing += .15*ramp((knee-1.)/.6)*f
                    cloth = hips@pivot(center,Quaternion((1,0,0),-swing),offset)
                    if dynamic:
                        shift = driver.offset(2,i,0 if sign>0 else 1)
                        local_shift = hips.to_quaternion().inverted()@shift
                        # Rotate about the waistband to leave the attachment in place.
                        tilt = Quaternion((0,1,0),-local_shift.x*3.5)@Quaternion((1,0,0),local_shift.y*2.4)
                        cloth = cloth@pivot(center,tilt)
                    place('Drape'+suffix+str(i),cloth)
            lift = .034*ramp((max(left,right)-.98)/.4) if dynamic else 0.
            place('Knit',hips@Matrix.Translation((0,-.05*sin(angle),.059*sin(angle)+lift)))
        else:
            # The back hem must trail behind the hips as the available height falls.
            a = angle*.85
            base = Vector((0,-.106,.524))
            front = pivot(base,Quaternion((1,0,0),-a),(0,-.037*sin(a),.038*sin(a)))
            place('Apron',hips@front)
            swing = max(0.,a-.16)+echo*.36
            tip = Vector((0,-.11,.398))
            place('Tassel',hips@front@pivot(tip,Quaternion((1,0,0),swing*.74)))
            pivot_pt = Vector((0,.025,.499))
            height = (hips@pivot_pt).z
            extra = max(0.,.494-height)
            for i in range(4):
                t = i/3
                lag = spring.lag('train'+str(i),angle,3.3-1.7*t,.56)
                offset = (.034*t*lag,extra*.40*t*t,extra*t*t*.31)
                train = hips@pivot(pivot_pt,Quaternion((1,0,0),-.08*angle+.17*lag),offset)
                if i==3 and hem:
                    low = min((train@v).z for v in hem)
                    train = Matrix.Translation((0,0,max(0.,.006-low)))@train
                if dynamic:
                    for suffix,col in [('L',6),('C',3),('R',0)]:
                        shift = driver.offset(i,col)
                        if suffix!="C" and i>0:
                            sign = 1 if suffix=="L" else -1
                            minimum = driver.clearance[sign]*(.35 if i==1 else 1.)
                            shift += axis*sign*max(0.,minimum-sign*shift.dot(axis))
                        if i==3:
                            shift.z = max(0,shift.z)
                        place('Train'+suffix+str(i),Matrix.Translation(shift)@train)
                else:
                    place('Train'+str(i),train)
            for side,sign in [('Left',1),('Right',-1)]:
                key = mapping[side+'ForeArm']
                arm_delta = pose(key)@rest[key].inverted()
                anchor = arm_delta@bones[side+'Silk0'][1]
                away = hips.to_quaternion()@Vector((sign*.38,-.19,0))
                for i in range(2):
                    drift = spring.lag(side+str(i),anchor,3.9-1.1*i,.046)
                    down = Vector((0,0,-1))+away+drift*(2.7+2*i)
                    current = arm_delta.to_quaternion()@Vector((0,0,-1))
                    rot = current.rotation_difference(down.normalized())
                    offset = axis*(sign*(.030-.016*i))
                    place(side+'Silk'+str(i),pivot(anchor,rot,offset)@arm_delta)
    scene.frame_set(scene.frame_start)
    simulation = None
    if dynamic:
        from clearance import fit_clearance
        if profile=='pleated':
            knit_lining(arm,objects,mapping)
        simulation = driver.stats()
        simulation["hair_clearance_mm"] = fit_clearance(arm,profile,fps)
    return {'simulation':simulation,'status':'baked','profile':profile,'controls':list(bones),'fabric':fabric}
