"""Run manually on the baked Blender character to repeat its garment audit."""
import sys
from pathlib import Path
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from surface import inspect_character

scene = bpy.context.scene
arm, = [obj for obj in scene.objects if obj.type=='ARMATURE']
report = inspect_character(scene,arm,Path(bpy.data.filepath).parent)
print("CLOTH",report["status"],report.get("intersecting_frames"),report.get("minimum_hem_m"))
