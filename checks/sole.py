"""Run in Blender on a baked character.blend. Measure evaluated vertices, not IK targets."""
import json
from pathlib import Path
import bpy
import numpy as np

folder = Path(bpy.data.filepath).parent
mapping = json.loads((folder/"mapping.json").read_text(encoding="utf8"))["matched"]
scene = bpy.context.scene
ground = json.loads((folder/"ground.json").read_text()) if (folder/"ground.json").exists() else {}
stats = {}
for side in ("Left","Right"):
    feet = {mapping[side+k] for k in ("Foot","ToeBase") if side+k in mapping}
    meshes = []
    minimum = float("inf")
    for obj in scene.objects:
        if obj.type!="MESH":
            continue
        ids = {g.index for g in obj.vertex_groups if g.name in feet}
        if not ids:
            continue
        candidates = [(v.index,(obj.matrix_world@v.co).z) for v in obj.data.vertices
                      if sum(g.weight for g in v.groups if g.group in ids)>.5]
        if candidates:
            meshes.append((obj,candidates))
            minimum = min(minimum,min(z for _,z in candidates))
    if not meshes:
        raise ValueError("No sole vertices: "+side)
    bands = [(o,[i for i,z in group if z<minimum+.005]) for o,group in meshes]
    poses = []
    for frame in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        coords = []
        for obj,ids in bands:
            if not ids:
                continue
            mesh = obj.evaluated_get(graph)
            coords.extend(tuple(mesh.matrix_world@mesh.data.vertices[i].co) for i in ids)
        poses.append(coords)
    poses = np.array(poses)
    frames = [(s["first"],s["last"]) for s in ground.get("segments",[]) if s["side"]==side]
    segments = []
    for start,end in frames or [(1,len(poses))]:
        part = poses[start-1:end]
        travel = np.linalg.norm(np.ptp(part[:,:,:2],axis=0),axis=1)
        floor = part[:,:,2].min(axis=1)
        segments.append(dict(first=start,last=end,peak_drift_mm=round(float(travel.max()*1000),3),
                             min_floor_mm=round(float(floor.min()*1000),3),
                             max_floor_mm=round(float(floor.max()*1000),3)))
    stats[side] = dict(vertices=poses.shape[1],segments=segments)
print("SOLE",json.dumps(stats))
if "--check-fixture" in __import__("sys").argv:
    report = json.loads((folder/"mapping.json").read_text(encoding="utf8"))
    assert report["garment"]["status"]=="unsupported"
    assert json.loads((folder/"game.json").read_text())["clothing"]["status"]=="unverified"
    for probe in stats.values():
        segment, = probe["segments"]
        assert (segment["first"],segment["last"])==(1,61)
        assert segment["peak_drift_mm"]<1
        assert max(abs(segment["min_floor_mm"]),abs(segment["max_floor_mm"]))<2
if "--check-turn" in __import__("sys").argv:
    game = json.loads((folder/"game.json").read_text())
    assert game["frames"]==151 and game["clothing"]["status"]=="unverified"
    assert 0 < game["balance_shift_mm"] < 35
    assert all(s["peak_drift_mm"]<1 for probe in stats.values() for s in probe["segments"])
(folder/"sole.json").write_text(json.dumps(stats,indent=2),encoding="utf8")
