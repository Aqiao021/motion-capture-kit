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
