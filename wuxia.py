"""Generate the offline martial arts catalog. No videos or character assets are read."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
import json
import base64
import warnings

import numpy as np
from scipy.spatial.transform import Rotation
from checks import combo, evade, strike, stunt
from fingers import EXTENDED
from skeleton import forward, write_bvh, RIG

FPS = 30
NAMES = list(EXTENDED)


def sequences():
    from checks.arts import repertoire
    from checks.legends import skills
    yield from skills()
    yield from repertoire()
    root, angles, _ = combo.combination()
    q = {k: Rotation.from_euler('ZXY', angles[:, i], degrees=True) for i, k in enumerate(NAMES)}
    yield 'rush', '进步连拳与高踢', [(root,q,None)], [(20,'冲拳'),(50,'沉身'),(110,'高踢'),(162,'收势前追击')]
    for key, label, solve, hits in [
        ('press','连续压剑与反击',strike.motion,strike.HITS),
        ('slip','虚晃、侧闪与回剑',evade.motion,evade.BLOCKS)
    ]:
        cues = [(f,'AB'[i]+' 攻 · 接刃') for f,i in hits]
        if key=='slip':
            cues.extend((f,'避开横扫' if kind=='sweep' else '闪避刺击') for f,_,kind in evade.MISSES)
        yield key,label,[solve(i) for i in range(2)],sorted(cues)
    for key,label,cues in [
        ('clash','跃起下劈与格挡',[(44,'蓄力'),(50,'离地'),(61,'下劈'),(70,'落地缓冲')]),
        ('sweep','近身拆招与倒地起身',[(37,'沉身'),(50,'失衡'),(60,'着地'),(83,'起身'),(123,'站稳')])
    ]:
        actors=[]
        for i in range(2):
            root,q,meta=stunt.pose(key,i)
            weapon=meta.get('weapon')
            if i:
                root[:,[0,2]]*=-1
                q['Hips']=Rotation.from_euler('Y',180,degrees=True)*q['Hips']
                if weapon is not None:
                    weapon=weapon*[-1,1,-1]
            actors.append((root,q,weapon))
        yield key,label,actors,cues


def dump(data):
    return json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)


def build(dest):
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    layout=dict(fps=FPS,unit='m',up='+Y',forward='+Z',frameBase=0,space='shared',
                rotation='local xyzw',bones=NAMES,parents=[NAMES.index(v[0]) if v[0] else -1 for v in EXTENDED.values()],
                offsets=[v[1] for v in EXTENDED.values()],clips=[])
    previews=[]
    with TemporaryDirectory() as tmp, ZipFile(dest/'Wuxia.zip','w',ZIP_DEFLATED) as z:
        for key,title,actors,events in sequences():
            count=len(actors[0][0])
            clip=dict(id=key,title=title,frames=count,events=events,actors=[])
            preview=dict(id=key,title=title,frames=count,events=events,actors=[])
            clip['category']=preview['category']='transport' if key=='ride' else 'combat'
            from checks.legends import effects
            fx=effects(key,count,actors)
            if fx:
                clip['skill']=key+'_skill.json'
                z.writestr(clip['skill'],dump(fx))
                preview['fx']=fx
            for role,(root,q,weapon) in zip('AB',actors):
                if len(root)!=count:
                    raise ValueError('Unsynchronized actors')
                with warnings.catch_warnings():
                    warnings.filterwarnings('ignore',message='Gimbal lock detected.*')
                    angles=np.stack([np.degrees(np.unwrap(q[k].as_euler('ZXY'),axis=0)) for k in NAMES],axis=1)
                path=Path(tmp)/(key+'_'+role+'.bvh')
                write_bvh(path,root,angles,FPS,EXTENDED)
                z.write(path,path.name)
                rotations=np.stack([q[k].as_quat() for k in NAMES],axis=1)
                # Choose a continuous quaternion hemisphere per joint.
                sign=np.where((rotations[1:]*rotations[:-1]).sum(axis=2)<0,-1,1)
                rotations[1:]*=np.cumprod(sign,axis=0)[:,:,None]
                rod=None if weapon is None else weapon.round(5).tolist()
                track=dict(root=root.round(6).tolist(),rotation=rotations.round(7).tolist(),weapon=rod)
                name=path.stem+'.json'
                z.writestr(name,dump(track))
                clip['actors'].append(dict(role=role,bvh=path.name,track=name))
                points=forward(root,q,EXTENDED)
                preview['actors'].append(dict(joints=np.stack([points[k] for k in RIG],axis=1).round(4).tolist(),weapon=rod))
            movie=dest/'previews'/(key+'.mp4')
            if movie.is_file():
                preview['video']='data:video/mp4;base64,'+base64.b64encode(movie.read_bytes()).decode()
            previews.append(preview)
            layout['clips'].append(clip)
        z.writestr('manifest.json',dump(layout))
        z.write(Path(__file__).with_name('webstudio')/'skill-player.mjs','skill-player.mjs')
        z.write(Path(__file__).with_name('checks')/'verify-skills.mjs','verify-skills.mjs')
        z.writestr('README.txt','30 fps，米，Y 向上，帧号从 0 开始。双人共用原点，两条轨道同时播放，不要分别归零。\n'
                   'BVH 为 51 骨骼动作，需重定向。JSON 按 manifest 骨序使用局部四元数 xyzw，root 为世界髋位。\n'
                   'weapon 为每帧武器轴的两个世界坐标端点，空值表示无武器。events 是节奏提示，非游戏伤害判定。\n五招战斗技能与踏剑交通预留的 skill 文件含生效窗口、可取消帧及效果轨道。使用 skill-player.mjs 的 skillPlayer(manifest,id,skill,tracks)，tracks 按 A、B 分配角色 JSON。调用 sample(秒) 采样，跳转用 sample(秒,true)，每次循环前调用 reset()。解压后运行 node verify-skills.mjs 检查。')
        template=Path(__file__).with_name('webstudio').joinpath('wuxia.template.html').read_text(encoding='utf8')
        edges=[[list(RIG).index(v[0]),i] for i,v in enumerate(RIG.values()) if v[0]]
        html=template.replace('/*CLIPS*/',dump(previews)).replace('/*EDGES*/',dump(edges))
        html=html.replace('/*HANDS*/',dump([list(RIG).index(side+'Hand') for side in ('Left','Right')]))
        (dest/'Wuxia.html').write_text(html,encoding='utf8')
        z.writestr('Wuxia.html',html)


if __name__=='__main__':
    import sys
    build(sys.argv[1] if len(sys.argv)>1 else 'webstudio/assets')
