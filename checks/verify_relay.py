"""Re-import the rigs and optional common prop, compare all joints in world space."""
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
shared = (folder/'staff.npy').exists()
if shared:
    staff = np.load(folder/'staff.npy')
else:
    assert (folder/'impacts.json').exists()
report = {}
for name in (('A','B','Staff') if shared else ('A','B')):
    obj = bpy.data.objects[name]
    actual = []
    if name!='Staff':
        points = np.load(folder/(name+'.npz'))
        assert len(points.files)==69
        expected = np.stack([points[k] for k in points.files],axis=1)
    else:
        expected = staff[:,None]
    for f in range(1,len(expected)+1):
        scene.frame_set(f)
        if name=='Staff':
            actual.append([tuple(obj.matrix_world.translation)])
        else:
            actual.append([tuple(obj.matrix_world@obj.pose.bones[k].head) for k in points.files])
    deviation = np.linalg.norm(np.asarray(actual)-expected[:,:,[0,2,1]]*[1,-1,1],axis=2)
    report[name] = float(deviation.max()*1000)
    print(name,report[name])
    assert report[name]<1
d = json.loads((folder/'surfaces.json').read_text())
assert not d['overlap'],d['overlap']
assert not d['extra'],d['extra']
assert all(min(row)[0]>=-.0001 for row in d['ground'])
(folder/'verified.json').write_text(json.dumps(dict(frames=len(expected),max_error_mm=report),indent=2))
