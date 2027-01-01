"""Unambiguous semantic aliases for deform skeletons. No Blender dependency."""
import re

TRUNK = {"Hips":["hips","pelvis","hip"],"Spine":["spine","spine01","spine1"],
         "Chest":["chest","upperchest","spine2","spine03","spine02","spine1"],
         "Neck":["neck","neck01"],"Head":["head"]}
LIMB = {"Shoulder":["shoulder","clavicle"],"Arm":["arm","upperarm","uparm"],
        "ForeArm":["forearm","lowerarm","elbow"],"Hand":["hand","wrist"],
        "UpLeg":["upleg","upperleg","thigh"],"Leg":["leg","lowerleg","knee","calf","shin"],
        "Foot":["foot","ankle"],"ToeBase":["toebase","toes","toe","ball"]}
REQUIRED = {"Hips","Head","Spine"} | {s+k for s in ("Left","Right")
            for k in ("Arm","ForeArm","Hand","UpLeg","Leg","Foot")}
for digit in ("Thumb","Index","Middle","Ring","Pinky"):
    tags = [digit.lower()] if digit!="Pinky" else ["pinky","little"]
    for n,section in enumerate(("proximal","intermediate","distal"),1):
        LIMB["Hand"+digit+str(n)] = [prefix+d+suffix for prefix in ("hand","","f")
                                      for d in tags for suffix in (section,str(n),"0"+str(n))]


def norm(name):
    token = name.split(":")[-1]
    if token in LOCAL:
        return LOCAL[token]
    value = re.sub("[^a-z0-9]","",name.lower().split(":")[-1])
    return re.sub("^(mixamorig[0-9]*|jbip|bip001|bip01|def)","",value)


def match(source, target):
    lookup = {}
    for name in target:
        lookup.setdefault(norm(name),[]).append(name)
    matched = {}
    for bone in source:
        if bone in TRUNK:
            groups = [[x] for x in TRUNK[bone]]
        else:
            side = "Left" if bone.startswith("Left") else "Right"
            aliases = LIMB.get(bone[len(side):],[])
            groups = [[key for tag in aliases for s in (side.lower(),side[0].lower())
                       for key in (s+tag,tag+s)]]
        for group in groups:
            candidates = {v for k in group for v in lookup.get(k,[]) if v not in matched.values()}
            if len(candidates)==1:
                matched[bone] = candidates.pop()
            if candidates:
                break
    return matched

# Exact tokens only. Do not confuse twist/control bones with deform joints.
LOCAL = {"骨盆":"hips","下半身":"hips","上半身":"spine","上半身2":"chest",
         "脊柱":"spine","胸":"chest","首":"neck","颈":"neck","頭":"head","头":"head"}
for side,prefix in (("左","left"),("右","right")):
    for part,name in {"肩":"shoulder","腕":"arm","上臂":"arm","ひじ":"forearm",
                      "肘":"forearm","前臂":"forearm","手首":"hand","手":"hand",
                      "足":"upleg","大腿":"upleg","ひざ":"leg","膝":"leg","小腿":"leg",
                      "足首":"foot","脚踝":"foot","つま先":"toebase","脚趾":"toebase"}.items():
        LOCAL[side+part] = prefix+name


def resolve_map(source, target, overrides=None):
    """Reserve manual targets first. An empty override explicitly skips a joint."""
    target = list(target)
    fixed = {k:v for k,v in (overrides or {}).items() if k in source}
    assigned = [v for v in fixed.values() if v]
    if len(set(assigned)) != len(assigned):
        raise ValueError("不能将两根骨骼绑定到同一目标")
    if set(assigned)-set(target):
        raise ValueError("目标骨骼已变化，请重新匹配")
    auto = match([k for k in source if k not in fixed],[n for n in target if n not in assigned])
    return {k:fixed.get(k,auto.get(k)) for k in source if fixed.get(k,auto.get(k))}


def hierarchy_errors(mapping, source, target):
    inverse = {v:k for k,v in mapping.items()}
    def nearest(k, parents, matched):
        while parents[k] is not None:
            k = parents[k]
            if k in matched:
                return k
    return [[k,expected,actual] for k,v in mapping.items()
            if (expected:=nearest(k,source,mapping)) != (actual:=inverse.get(nearest(v,target,inverse)))]
