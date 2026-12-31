"""Compare every mapped joint and every frame after combined GLB export."""
from pathlib import Path
import json,sys
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from exchange import verified_events

folder = Path(sys.argv[-1]).resolve()
def read(name):
    return json.loads((folder/name).read_text(encoding='utf8'))


def sample():
    scene = bpy.context.scene
    scene.frame_set(1)
    rigs = sorted((o for o in scene.objects if o.type=='ARMATURE'),
                  key=lambda o:-o.matrix_world.translation.y)
    assert len(rigs)==2
    data = []
    for arm in rigs:
        mapping = read('A/mapping.json')['matched']
        assert len(mapping)==51
        assert arm.animation_data and arm.animation_data.action
        data.append([])
        for f in range(1,170):
            scene.frame_set(f)
            data[-1].append([tuple(arm.matrix_world@arm.pose.bones[k].head) for k in mapping.values()])
    return np.array(data)


bpy.ops.wm.open_mainfile(filepath=str(folder/'Duel.blend'),load_ui=False,use_scripts=False)
before = sample()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(folder/'Duel.glb'))
after = sample()
error = float(np.linalg.norm(before-after,axis=3).max()*1000)
print('ROUNDTRIP',error)
assert error<1
contacts = read('contacts.json')
hits = verified_events(contacts,read('collisions.json'))
assert len(hits)==len(read('duel.json')['attempts'])==5
assert all(read(a+'/intersections.json')['status']=='clear' for a in 'AB')
drift = max(seg['peak_drift_mm'] for a in 'AB' for side in read(a+'/sole.json').values()
            for seg in side['segments'])
assert drift<1
report = dict(fps=30,frames=169,roundtrip_mm=error,stance_drift_mm=drift,events=hits)
(folder/'exchange.json').write_text(json.dumps(report,indent=2))
print('VERIFIED',report)
