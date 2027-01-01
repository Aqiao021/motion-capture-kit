"""Create one Studio-compatible ensemble and frame-exact, synchronized game clips."""
from pathlib import Path
import sys,json,struct
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mesh_edit import Clip,chunk


def write(path,doc,binary):
    raw = json.dumps(doc,separators=(",",":")).encode()
    payload = chunk(b'JSON',raw+b' '*(-len(raw)%4))+chunk(b'BIN\0',binary)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,len(payload)+12)+payload)


def ensemble(path):
    # Older exporters write one action for each armature. They are concurrent,
    # with disjoint targets. Never merge two takes of the same skeleton.
    data = path.read_bytes()
    size = struct.unpack_from('<I',data,12)[0]
    doc = json.loads(data[20:20+size])
    channels,samplers,targets = [],[],set()
    for action in doc['animations']:
        for c in action['channels']:
            key = (c['target']['node'],c['target']['path'])
            if key in targets:
                raise ValueError('Conflicting takes on '+str(key))
            targets.add(key)
            c['sampler'] += len(samplers)
            channels.append(c)
        samplers.extend(action['samplers'])
    doc['animations'] = [dict(name='Encircle',channels=channels,samplers=samplers)]
    write(path,doc,data[28+size:])


def cut(clip,path,start,end):
    from copy import deepcopy
    doc = deepcopy(clip.g)
    binary = bytearray(clip.bin)
    def field(data,kind):
        offset = len(binary)
        data = np.array(data,dtype='<f4')
        binary.extend(data.tobytes())
        doc['bufferViews'].append(dict(buffer=0,byteOffset=offset,byteLength=data.nbytes))
        spec = dict(bufferView=len(doc['bufferViews'])-1,componentType=5126,count=len(data),type=kind)
        if kind=='SCALAR':
            spec.update(min=[0.],max=[float(data[-1])])
        doc['accessors'].append(spec)
        return len(doc['accessors'])-1
    frames = np.arange(start-1,end)
    time = field(np.arange(len(frames))/clip.fps,'SCALAR')
    channels,samplers = [],[]
    for node,kind in clip.channels:
        values = np.array([clip.value(node,kind,t/clip.fps,None) for t in frames])
        if kind=='rotation':
            values /= np.linalg.norm(values,axis=1)[:,None]
            for j in range(1,len(values)):
                if values[j]@values[j-1]<0:
                    values[j] *= -1
        channels.append(dict(sampler=len(samplers),target=dict(node=node,path=kind)))
        samplers.append(dict(input=time,output=field(values,'VEC4' if kind=='rotation' else 'VEC3'),
                             interpolation='LINEAR'))
    doc['animations'] = [dict(name=path.stem,channels=channels,samplers=samplers)]
    doc['buffers'][0]['byteLength'] = len(binary)
    write(path,doc,binary)
    opened = Clip(path,clip.fps)
    assert opened.count==len(frames)
    for t,source in enumerate(frames):
        np.testing.assert_allclose(opened.pose(t),clip.pose(source),atol=.0001)


if __name__=='__main__':
    folder = Path(sys.argv[1])
    moves = json.loads(Path(sys.argv[2]).read_text())
    path = folder/'Trio.glb'
    ensemble(path)
    c = Clip(path,moves['fps'])
    print('ENSEMBLE',len(c.skins),c.count,len(c.handles))
    assert len(c.skins)==3 and c.count==moves['frames']
    assert all(np.isfinite(p).all() for p,_,_ in c.geometry(c.pose(110)))
    clips = folder/'clips'
    clips.mkdir(exist_ok=True)
    for i,(name,(a,b)) in enumerate(moves['clips'].items(),1):
        cut(c,clips/(f'{i:02d}_'+name+'.glb'),a,b)
    print('VERIFIED CLIPS',len(moves['clips']))
