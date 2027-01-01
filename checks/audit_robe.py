"""Measure skinned robe vertices against leg capsules in exported Studio GLBs."""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def audit(path):
    raw=Path(path).read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    g=json.loads(raw[20:20+size])
    buf=memoryview(raw)[28+size:]
    def read(i):
        a=g['accessors'][i]
        v=g['bufferViews'][a['bufferView']]
        width={'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        dt={5121:'u1',5123:'<u2',5126:'<f4'}[a['componentType']]
        offset=v.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(buf,dt,a['count']*width,offset).reshape(-1,width)
    action=g['animations'][0]
    tracks={}
    for c in action['channels']:
        target=c['target']
        values=read(action['samplers'][c['sampler']]['output'])
        if not np.isfinite(values).all():
            raise ValueError('Non-finite animation')
        tracks[target['node'],target['path']]=values
    count=len(values)
    nodes=g['nodes']
    mats={}
    def visit(i,parent):
        n=nodes[i]
        mat=np.tile(np.eye(4),(count,1,1))
        mat[:,:3,3]=tracks.get((i,'translation'),n.get('translation',[0,0,0]))
        q=tracks.get((i,'rotation'),n.get('rotation',[0,0,0,1]))
        mat[:,:3,:3]=Rotation.from_quat(q).as_matrix()*n.get('scale',[1,1,1])
        mats[i]=parent@mat
        for j in n.get('children',[]):
            visit(j,mats[i])
    for i in g['scenes'][g.get('scene',0)]['nodes']:
        visit(i,np.eye(4))
    p={nodes[i].get('name'):m[:,:3,3] for i,m in mats.items()}
    def vertices(n,offset):
        skin=g['skins'][n['skin']]
        bind=read(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
        mat=np.stack([mats[j] for j in skin['joints']],axis=1)@bind
        attr=g['meshes'][n['mesh']]['primitives'][0]['attributes']
        x=read(attr['POSITION'])
        if len(x) not in (27303,8807,8472,3867,5052,3445,1307,1133,568,223):
            return
        stride=19
        label='coat' if len(x) in (27303,3445) else 'sleeve'
        x=x[offset::stride]
        which=read(attr['JOINTS_0'])[offset::stride]
        weights=read(attr['WEIGHTS_0'])[offset::stride]
        out=np.zeros((count,len(x),3))
        for i in range(mat.shape[1]):
            w=np.where(which==i,weights,0).sum(1)
            m=w>0
            if m.any():
                out[:,m]+=((x[m]@mat[:,i,:3,:3].transpose(0,2,1))+mat[:,i,None,:3,3])*w[None,m,None]
        return label,out
    report={'frames':count,'tracks':len(tracks)}
    for label in ('sleeve','coat'):
        report[label]=dict(samples=0,inside=0,worst_mm=0,floor_mm=float('inf'))
    floor={k:np.zeros(count,dtype=bool) for k in ('sleeve','coat')}
    # Interleave the vertex batches to bound peak memory while retaining every vertex.
    for n in nodes:
        if 'skin' not in n:
            continue
        for offset in range(19):
            result=vertices(n,offset)
            if result is None:
                break
            label,v=result
            gap=np.full(v.shape[:2],np.inf)
            for side in 'LR':
                for a,b,radius in [('Thigh','Knee',.041),('Knee','Foot',.028)]:
                    start=p[a+'_'+side][:,None]
                    axis=p[b+'_'+side][:,None]-start
                    u=v-start
                    t=np.clip((u*axis).sum(2)/(axis*axis).sum(2),0,1)
                    gap=np.minimum(gap,np.linalg.norm(u-t[:,:,None]*axis,axis=2)-radius)
            stats=report[label]
            stats['samples']+=gap.size
            stats['inside']+=int((gap<0).sum())
            stats['worst_mm']=max(stats['worst_mm'],round(float(-gap.min()*1000),2))
            stats['floor_mm']=min(stats['floor_mm'],round(float(v[:,:,1].min()*1000),2))
            floor[label]|=v[:,:,1].min(1)<0
    for label,mask in floor.items():
        if not report[label]['samples']:
            raise ValueError('Expected the split-sleeve combat GLB')
        report[label]['floor_frames']=int(mask.sum())
    report['ankle_range_mm']=max(float(np.ptp(p['Foot_'+s],axis=0).max()*1000) for s in 'LR')
    return report


if __name__=='__main__':
    for file in sys.argv[1:]:
        print(file,audit(file))
