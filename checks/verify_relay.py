"""Re-import the rigs and optional common prop, compare all joints in world space."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

folder = Path(sys.argv[-1]).resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
stride = 4 if (folder/'evasion.json').exists() else 1
scene.render.fps = 30*stride
samples = {}
if stride>1:
    bpy.ops.wm.open_mainfile(filepath=str(folder/'Lab.blend'),load_ui=False,use_scripts=False)
    reference = bpy.context.scene
    for actor in 'AB':
        with np.load(folder/(actor+'.npz')) as data:
            arm = bpy.data.objects[actor]
            frames = []
            for f in range(1,reference.frame_end+1):
                reference.frame_set(f)
                frames.append([tuple(arm.matrix_world@arm.pose.bones[k].head) for k in data.files])
            samples[actor] = np.array(frames)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 120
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
    for f in range(1,2+(len(expected)-1)*stride):
        scene.frame_set(f)
        if name=='Staff':
            actual.append([tuple(obj.matrix_world.translation)])
        else:
            actual.append([tuple(obj.matrix_world@obj.pose.bones[k].head) for k in points.files])
    if stride>1:
        report[name+'_blend'] = float(np.linalg.norm(np.asarray(actual)-samples[name],axis=2).max()*1000)
        assert report[name+'_blend']<1,report
    deviation = np.linalg.norm(np.asarray(actual)[::stride]-expected[:,:,[0,2,1]]*[1,-1,1],axis=2)
    report[name] = float(deviation.max()*1000)
    print(name,report[name])
    assert report[name]<1
d = json.loads((folder/'surfaces.json').read_text())
assert not d['overlap'],d['overlap']
assert not d['extra'],d['extra']
assert all(min(row)[0]>=-.0001 for row in d['ground'])
(folder/'verified.json').write_text(json.dumps(dict(source_frames=len(expected),fps=scene.render.fps,frames=1+stride*(len(expected)-1),max_error_mm=report),indent=2))
