"""Read a character in an isolated Blender process. The original stays untouched."""
import json
import sys
from pathlib import Path


def scan(file, dest):
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from retarget import load_target
    target,added = load_target(file)
    bones = {b.name:b.parent.name if b.parent else None for b in target.data.bones}
    if not bones or not any(o.type=="MESH" and o.find_armature()==target for o in added):
        raise ValueError("模型需要绑定到骨架的网格")
    dest.write_text(json.dumps(bones),encoding="utf8")


if __name__=="__main__":
    model,report = sys.argv[-2:]
    try:
        scan(model,Path(report))
    except Exception as e:
        Path(report).with_suffix(".txt").write_text(str(e),encoding="utf8")
        raise
