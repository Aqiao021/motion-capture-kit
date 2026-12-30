"""Generate an original low-detail skinned mannequin and a controlled squat."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import numpy as np
from scipy.spatial.transform import Rotation
from skeleton import BONES,RIG,write_bvh
import struct

full = '--hands' in sys.argv
if full:
    from fingers import EXTENDED
    RIG = EXTENDED
    BONES = list(RIG)
out = root/"output"/("hands" if full else "fixture")
out.mkdir(exist_ok=True,parents=True)
nodes,views,accessors,bind,heads = [],[],[],[],{}
binary = bytearray()
vertices,joints,triangles = [],[],[]


def field(data,kind,dtype,code):
    arr = np.array(data,dtype=dtype)
    index = len(views)
    views.append(dict(buffer=0,byteOffset=len(binary),byteLength=arr.nbytes))
    binary.extend(arr.tobytes())
    binary.extend(bytes(-len(binary)%4))
    item = dict(bufferView=index,componentType=code,count=len(arr),type=kind)
    if kind=="VEC3":
        item.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
    accessors.append(item)
    return index


for i,(name,(parent,offset,*tip)) in enumerate(RIG.items()):
    delta = np.array(offset if parent else [0,.92,0])
    heads[name] = heads.get(parent,0)+delta
    node = dict(name=name,translation=delta.tolist())
    children = [j for j,k in enumerate(BONES) if RIG[k][0]==name]
    if children:
        node["children"] = children
    nodes.append(node)
    mat = np.eye(4)
    mat[:3,3] = -heads[name]
    bind.append(mat.T.ravel())
    extent = np.array(RIG[BONES[children[0]]][1] if children else tip[0])
    center = heads[name]+extent*.5
    width = np.array([.12,.08,.07]) if name in ["Spine","Chest","Hips"] else np.ones(3)*.035
    if full and "Hand" in name:
        width[:] = .007 if not name.endswith("Hand") else .021
    if name=="Head":
        width[:] = .095
    size = np.maximum(width,abs(extent)*.46)
    if name.endswith("Foot"):
        size[1] = .03
    if name.endswith("ToeBase"):
        center[1] = .02
        size[1] = .02
    start = len(vertices)
    for j in range(8):
        vertices.append(center+size*np.array([1 if j&(1<<k) else -1 for k in range(3)]))
        joints.append([i,0,0,0])
    for a,b,c,d in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]:
        triangles.extend([start+j for j in (a,b,c,a,c,d)])

nodes.append(dict(name="TrainingRig",mesh=0,skin=0))
attrs = dict(POSITION=field(vertices,"VEC3","<f4",5126),
             JOINTS_0=field(joints,"VEC4","u1",5121),
             WEIGHTS_0=field([[1,0,0,0]]*len(vertices),"VEC4","<f4",5126))
indices = field(triangles,"SCALAR","<u2",5123)
inverse = field(bind,"MAT4","<f4",5126)
doc = dict(asset={"version":"2.0"},scene=0,scenes=[dict(nodes=[0,len(BONES)])],nodes=nodes,
           meshes=[dict(primitives=[dict(attributes=attrs,indices=indices)])],
           skins=[dict(joints=list(range(len(BONES))),inverseBindMatrices=inverse,skeleton=0)],
           buffers=[dict(byteLength=len(binary))],bufferViews=views,accessors=accessors)
raw = json.dumps(doc).encode()
raw += b' '*(-len(raw)%4)
(out/"input.glb").write_bytes(struct.pack("<4s4I",b"glTF",2,len(raw)+len(binary)+28,len(raw),0x4E4F534A)
                              +raw+struct.pack("<II",len(binary),0x004E4942)+binary)
if full:
    sys.exit(0)
t = np.linspace(0,1,61)
bend = 44*np.sin(np.pi*t)**2
pos = np.column_stack([.022*np.sin(t*2*np.pi),.06+.86*np.cos(np.radians(bend)),0*t])
angles = np.zeros((len(t),len(BONES),3))
for sign,side in [(1,"Left"),(-1,"Right")]:
    for bone,k in [("UpLeg",-1),("Leg",2),("Foot",-1)]:
        angles[:,BONES.index(side+bone),1] = k*bend
    angles[:,BONES.index(side+"Arm"),0] = -sign*(70-bend)
write_bvh(out/"motion.bvh",pos,angles,30)
(out/"quality.json").write_text(json.dumps(dict(planted=True,foot_lock=True,drape=True)))
