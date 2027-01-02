"""Convert existing Wuxia.zip tracks to compact shared-world replay poses."""
import json
from pathlib import Path
from zipfile import ZipFile

CLIPS = ('vortex', 'rebound', 'chain', 'dodge', 'clash', 'sweep', 'finish')
JOINTS = ('Hips', 'Spine', 'Chest', 'Head', 'LeftArm', 'LeftForeArm', 'LeftHand',
          'RightArm', 'RightForeArm', 'RightHand', 'LeftUpLeg', 'LeftLeg', 'LeftFoot',
          'RightUpLeg', 'RightLeg', 'RightFoot')
ROTATIONS = ('Hips', 'Chest', 'Head', 'LeftFoot', 'RightFoot')

def mul(a,b):
    x,y,z,w=a
    i,j,k,l=b
    return (w*i+x*l+y*k-z*j,w*j-x*k+y*l+z*i,w*k+x*j-y*i+z*l,w*l-x*i-y*j-z*k)

def rotate(q,p):
    return mul(mul(q,(*p,0)),(-q[0],-q[1],-q[2],q[3]))[:3]

def vec(a,b):
    return [x+y for x,y in zip(a,b)]

def build(assets):
    assets=Path(assets)
    if not (assets/'Wuxia.zip').is_file():
        return False
    with ZipFile(assets/'Wuxia.zip') as z:
        manifest=json.loads(z.read('manifest.json'))
        bones=manifest['bones']; parents=manifest['parents']; offsets=manifest['offsets']
        clips=[]
        for key in CLIPS:
            c=next(x for x in manifest['clips'] if x['id']==key)
            trackset=[]
            for a in c['actors']:
                track=json.loads(z.read(a['track']))
                frames=[]
                for i,(root,local) in enumerate(zip(track['root'],track['rotation'])):
                    pos=[]; rot=[]
                    for j,p in enumerate(parents):
                        pos.append(root if p<0 else vec(pos[p],rotate(rot[p],offsets[j])))
                        rot.append(local[j] if p<0 else mul(rot[p],local[j]))
                    frames.append([[[round(v,5) for v in pos[bones.index(k)]] for k in JOINTS],
                                   [[round(v,6) for v in rot[bones.index(k)]] for k in ROTATIONS],
                                   track['weapon'][i] if track['weapon'] else None])
                trackset.append(frames)
            clips.append(dict(id=c['id'],title=c['title'],frames=c['frames'],events=c['events'],actors=trackset))
    (assets/'replay.json').write_text(json.dumps(dict(fps=manifest['fps'],joints=JOINTS,rotations=ROTATIONS,clips=clips),ensure_ascii=False,separators=(',',':')),encoding='utf8')
    return True

if __name__=='__main__':
    build(Path(__file__).parent/'webstudio/assets')
