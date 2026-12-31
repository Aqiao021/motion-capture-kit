"""Check the exported rig pair against the source world-space animation."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

folder = Path(sys.argv[-1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(folder/'Lab.glb'))
arms = [o for o in scene.objects if o.type=='ARMATURE']
assert len(arms)==2
report = {}
for actor in 'AB':
    arm = next(o for o in arms if o.name==actor)
    data = np.load(folder/(actor+'.npz'))
    assert len(data.files)==51
    expected = np.stack([data[k] for k in data.files],axis=1)
    expected = expected[:,:,[0,2,1]]*[1,-1,1]
    actual = []
    for frame in range(1,len(expected)+1):
        scene.frame_set(frame)
        actual.append([tuple(arm.matrix_world@arm.pose.bones[k].head) for k in data.files])
    error = float(np.linalg.norm(np.asarray(actual)-expected,axis=2).max()*1000)
    print(actor,'MAX ERROR MM',error)
    assert error<1
    report[actor] = dict(frames=len(expected),max_error_mm=error)
surface = json.loads((folder/'surfaces.json').read_text())
assert not surface['overlap'],surface['overlap']
assert all(min(row)[0]>=-.0001 for row in surface['ground'])
for samples in surface['gaps'].values():
    assert min(samples)[0]<.012
(folder/'verified.json').write_text(json.dumps(report,indent=2))
