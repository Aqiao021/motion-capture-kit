"""Canonical closed-hand animation and landmark confidence for combat takes."""
import numpy as np
from scipy.spatial.transform import Rotation as R
from skeleton import swing


def closure(points):
    """Require four folded fingers. A lost hand or a pointing finger is not a fist."""
    chains = np.asarray(points)[...,5:21,:].reshape(-1,4,4,3)
    length = np.linalg.norm(np.diff(chains,axis=2),axis=-1).sum(2)
    chord = np.linalg.norm(chains[:,:,3]-chains[:,:,0],axis=-1)
    fraction = chord/np.maximum(length,1e-7)
    score = np.clip((.78-fraction.max(1))/.22,0,1)
    return np.where((length.min(1)>1e-6)&np.isfinite(score),score,0.)


def fist(side, pressure):
    """Local rotations in the BVH hand frame (+Z thumb side, -Y palm)."""
    s = 1 if side=='Left' else -1
    p = np.asarray(pressure).reshape(-1,1)
    result = {}
    for digit, angles in [('Index',(82,87,55)),('Middle',(84,86,54)),
                          ('Ring',(84,82,50)),('Pinky',(81,79,47))]:
        for i,angle in enumerate(angles,1):
            result[side+'Hand'+digit+str(i)] = R.from_euler('Z',-s*p*angle,degrees=True)
    prev = R.identity(len(p))
    for i,(x,y,z) in enumerate(((.52,.71,.49),(.51,.76,-.41),(.34,-.08,-.94)),1):
        target = swing([s,0,0],np.array([[s*x,-y,z]]))
        q = R.from_rotvec(p*target.as_rotvec())
        result[side+'HandThumb'+str(i)] = prev.inv()*q
        prev = q
    return result
