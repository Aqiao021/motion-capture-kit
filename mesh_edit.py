"""Edit sampled GLB rotations in local space, retaining skin, bind pose and root motion."""
import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

from rigmap import match
from skeleton import RIG, swing


def chunk(tag,data):
    return struct.pack("<I4s",len(data),tag)+data


class Clip:
    def __init__(self,path,fps=30):
        self.path = Path(path)
        data = self.path.read_bytes()
        magic,v,n,size,kind = struct.unpack_from("<4sIII4s",data)
        if (magic,v,n,kind)!=(b"glTF",2,len(data),b"JSON"):
            raise ValueError("请选择工作台导出的 GLB")
        g = self.g = json.loads(data[20:20+size])
        self.bin = data[28+size:]
        if len(g.get("animations",[]))!=1 or not g.get("skins"):
            raise ValueError("需要带蒙皮和单条烘焙动画的 GLB")
        self.fps = fps
        self.nodes = nodes = g["nodes"]
        self.parents = {c:i for i,b in enumerate(nodes) for c in b.get("children",[])}
        self.order = [i for i in range(len(nodes)) if i not in self.parents]
        for i in self.order:
            self.order.extend(nodes[i].get("children",[]))
            if len(self.order)>len(nodes):
                raise ValueError("骨架存在环路")
        if len(self.order)!=len(nodes):
            raise ValueError("骨架层级不完整")
        self.channels = {}
        animation = g["animations"][0]
        end = 0
        for c in animation["channels"]:
            dest = c["target"]
            k = dest["path"]
            if k not in ("rotation","scale","translation"):
                continue
            sampler = animation["samplers"][c["sampler"]]
            if sampler.get("interpolation","LINEAR") not in ("LINEAR","STEP"):
                raise ValueError("请先使用 Blender 逐帧烘焙动画")
            t = self.read(sampler["input"]).ravel()
            end = max(end,t[-1])
            self.channels[dest["node"],k] = (t,self.read(sampler["output"]),sampler)
        self.origin = min(float(t[0]) for t,_,_ in self.channels.values())
        self.count = int(round((end-self.origin)*fps))+1
        self.edits = {}
        self.undo = []
        self.skins = []
        self.handles = {}
        for index,skin in enumerate(g["skins"]):
            joints = skin["joints"]
            inv = self.read(skin["inverseBindMatrices"]).reshape(-1,4,4).transpose(0,2,1)
            self.skins.append((joints,inv))
            names = {nodes[j]["name"]:j for j in joints if "name" in nodes[j]}
            mapping = match(RIG,names)
            report = self.path.with_name("mapping.json")
            if len(g["skins"])==1 and report.exists():
                mapping.update(json.loads(report.read_text(encoding="utf8"))["matched"])
            for k,name in mapping.items():
                if name in names and k.endswith(("Hand","Foot","ForeArm","Leg","Head")) and not k.endswith("UpLeg"):
                    self.handles[names[name]] = f"{index+1} · {k}"
        # Studio training suits use Blender viewport colours that are not in the PBR maps.
        practice = len(self.skins)==2 and any(n.get('name')=='CapturedSword' for n in nodes)
        self.meshes = []
        for i,node in enumerate(nodes):
            if "mesh" not in node:
                continue
            for p in g["meshes"][node["mesh"]]["primitives"]:
                if p.get("mode",4)!=4:
                    continue
                attrs = p["attributes"]
                pos = self.read(attrs["POSITION"])
                triangles = self.read(p["indices"]).ravel().reshape(-1,3) if "indices" in p else np.arange(len(pos)).reshape(-1,3)
                color = [.23,.56,.69]
                if "material" in p:
                    mat = g["materials"][p["material"]].get("pbrMetallicRoughness",{})
                    color = mat.get("baseColorFactor",[.66,.68,.71])[:3]
                if practice:
                    name = node.get("name","")
                    blue = node.get("skin")==1
                    if name in ("WrapA","WrapB"):
                        color = [.05,.27,.56] if blue else [.66,.06,.028]
                    elif name.startswith(("A.","B.")):
                        if "Eye" in name:
                            color = [.018,.032,.05]
                        elif "Face" in name:
                            color = [.91,.65,.51]
                        else:
                            color = [.65,.78,.87] if blue else [.033,.022,.038]
                influences = []
                for slot in range(2):
                    if "JOINTS_"+str(slot) in attrs:
                        influences.append((self.read(attrs["JOINTS_"+str(slot)]),
                                           self.read(attrs["WEIGHTS_"+str(slot)])))
                self.meshes.append((i,np.column_stack([pos,np.ones(len(pos))]),triangles,
                                    np.sqrt(color)*243,influences))
        if not self.meshes:
            raise ValueError("没有可显示的三角网格")

    def read(self,i):
        a = self.g["accessors"][i]
        view = self.g["bufferViews"][a["bufferView"]]
        dtype = np.dtype({5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[a["componentType"]])
        width = {"VEC3":3,"VEC4":4,"MAT4":16,"SCALAR":1}[a["type"]]
        step = view.get("byteStride",dtype.itemsize*width)
        result = np.ndarray((a["count"],width),dtype,self.bin,
                            view.get("byteOffset",0)+a.get("byteOffset",0),(step,dtype.itemsize))
        return result/np.iinfo(dtype).max if a.get("normalized") else result

    def value(self,i,k,t,default):
        if (i,k) not in self.channels:
            return self.nodes[i].get(k,default)
        times,v,sampler = self.channels[i,k]
        t += self.origin
        j = np.searchsorted(times,t)
        if j==0 or j==len(times):
            return v[0 if not j else -1]
        if sampler.get("interpolation")=="STEP":
            return v[j if abs(times[j]-t)<1e-6 else j-1]
        a,b = v[j-1],v[j]
        f = (t-times[j-1])/(times[j]-times[j-1])
        if k=="rotation" and a@b<0:
            b = -b
        return a+(b-a)*f

    def pose(self,f,original=False):
        t = f/self.fps
        matrices = np.tile(np.eye(4),(len(self.nodes),1,1))
        for i in self.order:
            node = self.nodes[i]
            m = matrices[i]
            if "matrix" in node:
                m[:] = np.array(node["matrix"]).reshape(4,4).T
            else:
                q = self.value(i,"rotation",t,[0,0,0,1])
                if not original and (i,f) in self.edits:
                    q = self.edits[i,f]
                m[:3,:3] = R.from_quat(q).as_matrix()*self.value(i,"scale",t,[1,1,1])
                m[:3,3] = self.value(i,"translation",t,[0,0,0])
            if i in self.parents:
                m[:] = matrices[self.parents[i]]@m
        return matrices

    def geometry(self,m):
        transforms = [m[j]@inv for j,inv in self.skins]
        for i,pos,faces,color,weights in self.meshes:
            if weights and "skin" in self.nodes[i]:
                transforms_i = transforms[self.nodes[i]["skin"]][:,:3]
                v = np.zeros((len(pos),3))
                total = np.zeros((len(pos),1))
                for joints,w in weights:
                    for j,a in zip(joints.T,w.T):
                        if a.any():
                            v += np.einsum('nij,nj->ni',transforms_i[j],pos)*a[:,None]
                            total[:,0] += a
                v /= np.maximum(total,1e-9)
            else:
                v = pos@m[i,:3].T
            yield v,faces,color

    def begin(self):
        self.undo.append(self.edits.copy())
        self.undo = self.undo[-40:]

    def drag(self,j,f,goal,radius):
        # Limit the chain to the limb, preserving the torso and the planted root.
        self.edits = self.undo[-1].copy()
        name = self.handles[j]
        chain = [self.parents[j]]
        if name.endswith(("Hand","Foot")) and chain[0] in self.parents:
            chain.append(self.parents[chain[0]])
        if any((b,"rotation") not in self.channels for b in chain):
            raise ValueError("选中的关节缺少父骨旋转轨道")
        for _ in range(6 if len(chain)>1 else 1):
            for b in chain:
                m = self.pose(f)
                p = m[b,:3,3]
                u,v = m[j,:3,3]-p,goal-p
                if min(np.linalg.norm(u),np.linalg.norm(v))<1e-7:
                    continue
                delta = swing(u,v[None])[0]
                parent = m[self.parents[b],:3,:3] if b in self.parents else np.eye(3)
                parent = R.from_matrix(parent/np.linalg.norm(parent,axis=0))
                local = parent.inv()*delta*parent
                for frame in range(max(0,f-radius),min(f+radius+1,self.count)):
                    w = .5+.5*np.cos(np.pi*(frame-f)/(radius+1))
                    q = self.edits.get((b,frame),self.value(b,"rotation",frame/self.fps,[0,0,0,1]))
                    self.edits[b,frame] = (R.from_rotvec(local.as_rotvec()*w)*R.from_quat(q)).as_quat()

    def save(self,path):
        from copy import deepcopy
        if Path(path).resolve()==self.path.resolve():
            raise ValueError("请另存副本")
        g = deepcopy(self.g)
        binary = bytearray(self.bin)
        anim = g["animations"][0]
        def add(array,kind):
            binary.extend(bytes(-len(binary)%4))
            raw = np.asarray(array,dtype="<f4").tobytes()
            g["bufferViews"].append(dict(buffer=0,byteOffset=len(binary),byteLength=len(raw)))
            spec = dict(bufferView=len(g["bufferViews"])-1,count=len(array),componentType=5126,type=kind)
            if kind=="SCALAR":
                spec.update(min=[float(np.float32(array[0]))],max=[float(np.float32(array[-1]))])
            g["accessors"].append(spec)
            binary.extend(raw)
            return len(g["accessors"])-1
        grid = np.arange(self.count)/self.fps
        times = add(grid+self.origin,"SCALAR")
        changed = {i for i,f in self.edits}
        for c in anim["channels"]:
            i = c["target"].get("node")
            if i not in changed or c["target"]["path"]!="rotation":
                continue
            a = np.array([self.edits.get((i,f),self.value(i,"rotation",t,[0,0,0,1]))
                          for f,t in enumerate(grid)])
            a /= np.linalg.norm(a,axis=1)[:,None]
            for f in range(1,len(a)):
                if a[f]@a[f-1]<0:
                    a[f] *= -1
            c["sampler"] = len(anim["samplers"])
            anim["samplers"].append(dict(input=times,output=add(a,"VEC4"),interpolation="LINEAR"))
        g["buffers"][0]["byteLength"] = len(binary)
        raw = json.dumps(g,separators=(",",":")).encode()
        payload = chunk(b"JSON",raw+b" "*(-len(raw)%4))+chunk(b"BIN\0",binary)
        Path(path).write_bytes(struct.pack("<4sII",b"glTF",2,12+len(payload))+payload)
