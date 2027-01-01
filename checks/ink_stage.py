"""Render a captured humanoid GLB with texture-preserving cel shading in Blender."""
from pathlib import Path
import math,sys,random
import bpy
from mathutils import Vector as V

args=sys.argv[sys.argv.index('--')+1:]
src,out=Path(args[0]).resolve(),Path(args[1]).resolve()
out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.fps=30
bpy.ops.import_scene.gltf(filepath=str(src))
s.render.engine='CYCLES' if '--cycles' in args else 'BLENDER_EEVEE'
if hasattr(s,'eevee'):
    s.eevee.taa_render_samples=6
bpy.ops.object.light_add(type='SUN',location=(-2,-3,4))
sun=bpy.context.object
sun.name='Key | warm daylight'
sun.data.energy=3.2
sun.data.angle=.10
sun.rotation_euler=V((.55,.62,-.58)).to_track_quat('-Z','Y').to_euler()

s.cycles.samples=1
s.cycles.use_denoising=False
s.cycles.max_bounces=0
s.cycles.use_adaptive_sampling=False
s.render.resolution_x,s.render.resolution_y=1080,1080
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.view_settings.view_transform='Standard'
s.world=bpy.data.worlds.new('Pale morning')
s.world.color=(.9,.92,1.)
s.world.use_nodes=True
s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.065,.075,.115,1)
s.render.film_transparent=False
s.frame_set(0)
rng=random.Random(183)
sin,cos,pi=math.sin,math.cos,math.pi

def emit(m,color):
    m.use_nodes=True
    n=m.node_tree.nodes
    n.clear()
    output=n.new('ShaderNodeOutputMaterial')
    light=n.new('ShaderNodeEmission')
    light.inputs[0].default_value=(*color,1)
    m.node_tree.links.new(light.outputs[0],output.inputs[0])
    return light

def ink(m):
    image=next((node.image for node in m.node_tree.nodes if node.type=='TEX_IMAGE' and node.image),None)
    if not image:return
    light=emit(m,(1,1,1))
    tree=m.node_tree
    new=tree.nodes.new
    link=tree.links.new
    tex=new('ShaderNodeTexImage')
    tex.image=image
    tone=new('ShaderNodeHueSaturation')
    tone.inputs['Saturation'].default_value=1.12
    tone.inputs['Value'].default_value=1.55
    link(tex.outputs[0],tone.inputs['Color'])
    geometry=new('ShaderNodeNewGeometry')
    dot=new('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    dot.inputs[1].default_value=V((-.53,-.63,.58)).normalized()
    link(geometry.outputs['Normal'],dot.inputs[0])
    ramp=new('ShaderNodeValToRGB')
    steps=ramp.color_ramp.elements
    steps[0].color=(.46,.49,.68,1)
    steps[0].position=.06
    steps[1].color=(1,.96,.93,1)
    steps[1].position=.22
    if s.render.engine=='BLENDER_EEVEE':
        n=new('ShaderNodeBsdfDiffuse')
        n.inputs[0].default_value=(1,1,1,1)
        to_rgb=new('ShaderNodeShaderToRGB')
        bw=new('ShaderNodeRGBToBW')
        link(n.outputs[0],to_rgb.inputs[0]); link(to_rgb.outputs[0],bw.inputs[0])
        link(bw.outputs[0],ramp.inputs[0])
        steps[0].position=.16
        steps[1].position=.32
        steps[0].color=(.61,.62,.78,1)
        n.location=(-240,-400);to_rgb.location=(0,-400);bw.location=(220,-400)
    else:
        link(dot.outputs['Value'],ramp.inputs[0])
    mix=new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1
    link(tone.outputs[0],mix.inputs[1]);link(ramp.outputs[0],mix.inputs[2])
    edge=new('ShaderNodeLayerWeight')
    edge.inputs[0].default_value=.5
    rim=new('ShaderNodeValToRGB')
    rim.color_ramp.elements[0].position=.86
    rim.color_ramp.elements[1].position=.995
    link(edge.outputs['Facing'],rim.inputs[0])
    outline=new('ShaderNodeMixRGB')
    outline.inputs[2].default_value=(.049,.043,.104,1)
    link(rim.outputs[0],outline.inputs[0]);link(mix.outputs[0],outline.inputs[1])
    link(outline.outputs[0],light.inputs[0])
    for i,node in enumerate([tex,tone,geometry,dot,ramp,mix,edge,rim,outline,light,tree.nodes.get('Material Output')]):
        if node:node.location=(i*220,0)
for m in list(bpy.data.materials):
    if m.node_tree:ink(m)

def paint(name,color):
    m=bpy.data.materials.new(name)
    emit(m,color)
    return m

def mesh(name,verts,faces,material):
    data=bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    data.update()
    obj=bpy.data.objects.new(name,data)
    s.collection.objects.link(obj)
    data.materials.append(material)
    return obj

def flat(name,verts,m):
    return mesh(name,verts,[tuple(range(len(verts)))],m)

def ellipse(x,y,z,w,h,m,vertical=False):
    return flat('Wash',[(x+w*cos(t*pi/40),y+(0 if vertical else h*sin(t*pi/40)),
                         z+(h*sin(t*pi/40) if vertical else 0)) for t in range(80)],m)

def rect(x,y,z,w,h,m):
    return flat('Frame',[(x-w,y,z-h),(x+w,y,z-h),(x+w,y,z+h),(x-w,y,z+h)],m)

# Mist, sun and layered ridgelines behind an open gallery.
rect(0,6,-.4,18,5,paint('Sky',(.98,.93,.87)))
ellipse(-1.56,5.5,.025,.16,.16,paint('Apricot',(.99,.75,.56)),True)
for layer,color in enumerate([(.656,.767,.843),(.45,.611,.709),(.285,.432,.539)]):
    coords=[]
    for i in range(-350,351):
        x=i*.025
        z=.005-.073*layer+.092*sin(3*x+.83+layer)+.038*sin(9*x+layer)+.015*sin(22*x)+rng.uniform(-.009,.009)
        coords.append((x,4.4-layer*.9,z))
    y=coords[0][1]
    flat('Mountain',[(-8.75,y,-1.5),*coords,(8.75,y,-1.5)],paint('Mist',color))

wood=paint('Blue lacquer',(.075,.126,.19))
trim=paint('Lit edge',(.48,.39,.32))
for x in (-1.03,1.03):
    rect(x,1.09,.4,.038,1.5,wood)
    rect(x-.025,1.08,.4,.003,1.5,trim)
for i in range(-14,15):
    rect(i*.16,1.22,.07,.009,.083,wood)
rect(0,1.16,.148,2.6,.014,wood)
rect(0,1.15,.162,2.6,.002,trim)
for i in range(-12,8):
    y=i*.165
    flat('Floor',[(-3,y,-.002),(3,y,-.002),(3,y+.1648,-.002),(-3,y+.1648,-.002)],
         paint('Dawn',(.53+i*.007,.617+i*.007,.71+i*.007)))
for i in range(8):
    v=i/7
    ellipse(.015,.016,-.001+i*.00007,.236-.11*v,.118-.059*v,
            paint('Shade',(.5-.24*v,.59-.26*v,.69-.24*v)))
# Tapered branches and small plum blossoms at the edge of the frame.
bark=paint('Umber',(.172,.121,.153))
flowers=[paint('Plum',c) for c in [(1,.74,.74),(.92,.49,.52),(1,.88,.83)]]
def twig(x,z,dx,dz,w,depth):
    a,b=x+dx,z+dz
    flat('Branch',[(x,.65,z-w),(a,.65,b-w*.58),(a,.65,b+w*.58),(x,.65,z+w)],bark)
    if depth:
        for sign in (-1,1):
            twig(a,b,dx*rng.uniform(.53,.86),dz*.4+sign*rng.uniform(.026,.096),w*.6,depth-1)
    else:
        for j in range(3):
            u,v=a+rng.uniform(-.03,.03),b+rng.uniform(-.027,.027)
            r=rng.uniform(.004,.011)
            m=rng.choice(flowers)
            for k in range(5):
                t=k*2*pi/5
                ellipse(u+r*cos(t),.63-.002*j,v+r*sin(t),r*.87,r*.78,m,True)
            ellipse(u,.61,v,r*.48,r*.48,trim,True)
twig(.59,.89,-.19,.043,.016,3)
twig(.55,1.03,-.14,-.02,.011,3)
for i in range(42):
    x,y=rng.uniform(-.76,.76),rng.uniform(-.7,.8)
    if abs(x)>.17:ellipse(x,y,0,.009,.016,rng.choice(flowers))
bpy.ops.object.camera_add()
cam=s.camera=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=1.24
cam.location=(.85,-4,1.12)
def aim():
    cam.rotation_euler=(V((0,0,.48))-cam.location).to_track_quat('-Z','Y').to_euler()
aim()
s.frame_start=0
s.frame_end=max(0,round(max((a.frame_range[1] for a in bpy.data.actions),default=0)))
s.render.filepath='//frames/'
if '--save' in args:
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Yunqing.blend'),compress=True)
def frame(f,label):
    s.frame_set(f)
    s.render.filepath=str(out/(label+'.png'))
    bpy.ops.render.render(write_still=True)
if '--movie' in args:
    for f in range(s.frame_end+1):
        frame(f,'%04d'%f)
else:
    for f in [int(x) for x in args[2:] if x.isdigit()] or [0,48]:
        frame(f,'%04d'%f)
