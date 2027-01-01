"""Build the reproducible rehearsal locally from the Studio action menu."""
import subprocess
import sys
from pathlib import Path
from tempfile import mkdtemp

CHECKS = Path(__file__).resolve().parent/"checks"


def build(blender,output,progress=print):
    base = Path(output).resolve()
    base.mkdir(parents=True,exist_ok=True)
    folder = Path(mkdtemp(prefix="trio-",dir=base))
    log = folder/"build.log"
    with log.open("wb") as stream:
        def run(*args):
            result = subprocess.run([str(a) for a in args],stdout=stream,stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f"演练生成失败，详见 {log}")

        def stage(name,scene,*args):
            run(blender,"-b",scene,"--disable-autoexec","--python-exit-code","1",
                "--python",CHECKS/(name+".py"),"--",*args)

        layout,source = folder/"layout",folder/"trio"
        offsets = folder/"spacing.json"
        for dest in (layout,source):
            progress("正在生成三人走位…" if dest==layout else "正在重算落脚位置…")
            run(sys.executable,CHECKS/"encircle.py",dest,*([offsets] if dest==source else []))
            stage("stunt_render","--factory-startup","--strike","--quick","--no-preview",dest)
            if dest==layout:
                progress("正在测量近身交锋间距…")
                stage("spacing",layout/"Lab.blend",offsets)
        progress("正在检查三个角色之间的网格相交…")
        stage("encircle_render",source/"Lab.blend","--export-only","stock",folder/"film")
        progress("正在拆分并逐帧验证游戏片段…")
        run(sys.executable,CHECKS/"encircle_export.py",folder/"film",source/"moves.json")
    return folder
