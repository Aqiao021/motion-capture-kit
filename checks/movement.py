"""Deterministic animated test: planted guard, alternating reaches, twist and stop."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from skeleton import BONES,write_bvh,swing


def movement(fps=30):
    t = np.arange(5*fps+1)/fps
    def pulse(start,end):
        x = np.clip((t-start)/(end-start),0,1)
        return x*x*(3-2*x)
    l = pulse(.65,.85)-pulse(.97,1.42)+pulse(2.3,2.55)-pulse(2.65,3.1)
    r = pulse(1.44,1.65)-pulse(1.80,2.23)
    turn = (l-r)*.54+(pulse(3.15,3.58)-pulse(3.76,4.24))*.92
    bend = .28+.21*(l+r)
    hips = np.column_stack((.042*(l-r),.06+.86*np.cos(bend),.015*(l+r)))
    angles = np.zeros((len(t),len(BONES),3))
    def add(name,q):
        angles[:,BONES.index(name)] = np.degrees(np.unwrap(q.as_euler('ZXY'),axis=0))
    for name,f in [('Hips',.34),('Spine',.29),('Chest',.37),('Neck',-.46),('Head',-.42)]:
        add(name,R.from_rotvec(np.column_stack((turn*0,-f*turn,turn*0))))
    for side,sign,fire in [('Left',1,l),('Right',-1,r)]:
        for part,x in [('UpLeg',-1),('Leg',2),('Foot',-1)]:
            angles[:,BONES.index(side+part),1] = np.degrees(x*bend)
        arm = np.column_stack((sign*(.56-.34*fire),-.85+.92*fire,.37+.58*fire))
        fore = np.column_stack((sign*(-.23+.27*fire),.32-.31*fire,.75+.2*fire))
        q = swing([sign,0,0],arm)
        add(side+'Arm',q)
        add(side+'ForeArm',swing([sign,0,0],q.inv().apply(fore)))
    return hips,angles


if __name__=='__main__':
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=False)
    write_bvh(folder/'motion.bvh',*movement(),30)
    (folder/'quality.json').write_text(json.dumps(dict(dynamic=True,planted=True,foot_lock=True,combat=True)))
