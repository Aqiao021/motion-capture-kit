"""Open the baked animation for interactive inspection in Blender."""
import bpy
import sys


def start():
    scene = bpy.context.scene
    pause = sys.argv[-2:-1]==["--inspect"]
    scene.frame_set(int(sys.argv[-1]) if pause else scene.frame_start)
    scene.sync_mode = "FRAME_DROP"
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            region = next(r for r in area.regions if r.type=="WINDOW")
            with bpy.context.temp_override(area=area,region=region):
                area.spaces.active.overlay.show_overlays = not any(o.type=="MESH" for o in scene.objects)
                area.spaces.active.shading.color_type = "MATERIAL"
                bpy.ops.view3d.view_all(center=False)
    if not pause and not bpy.context.screen.is_animation_playing:
        bpy.ops.screen.animation_play()


if not bpy.app.background:
    bpy.app.timers.register(start,first_interval=.4)
