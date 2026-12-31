import unittest
import numpy as np

from checks.relay import SIDES, accessories, solve, stage
from skeleton import forward


class RelayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tracks, cls.staff = stage()
        cls.world = []
        cls.turns = []
        for i,track in enumerate(tracks):
            root,q = solve(i,*track,cls.staff)
            rig = accessories(root,q,i)
            world = {}
            for k,(parent,*_) in rig.items():
                world[k] = world[parent]*q[k] if parent else q[k]
                for rotation in (world[k],q[k]):
                    step = rotation[1:]*rotation[:-1].inv()
                    cls.turns.append((k,np.degrees(step.magnitude()).max()))
            cls.world.append(forward(root,q,rig))

    def test_no_single_frame_flips(self):
        for k,peak in self.turns:
            limit = 40 if k.endswith('Hand') else 85
            self.assertLess(peak,limit,k)

    def test_grip(self):
        for i,p in enumerate(self.world):
            locked = np.r_[0:46,171:282] if i else np.r_[19:198]
            for side,s in SIDES:
                offset = [s*(-1)**i*(.102 if i else .275),.030,-.054*(-1)**i]
                d = p[side+'Hand']-self.staff-offset
                self.assertLess(np.linalg.norm(d[locked],axis=1).max(),.001)
                self.assertGreater(np.linalg.norm(d[60+152*(1-i)]),.45)

    def test_support(self):
        for i,p in enumerate(self.world):
            support = np.arange(69,87)+152*(1-i)
            for side,s in SIDES:
                wrist = p[side+'Hand'][support]
                self.assertLess(np.ptp(wrist,axis=0).max(),.001)
                self.assertLess(wrist[:,1].max(),.022)

    def test_stream_length(self):
        for p in self.world:
            self.assertEqual(len(p),69)
            for key,length in [('SashL',.055),('SashR',.055),('Plume',.054)]:
                nodes = np.stack([p[key+str(j)] for j in range(6)])
                self.assertGreaterEqual(nodes[:,:,1].min(),0)
                np.testing.assert_allclose(np.linalg.norm(np.diff(nodes,axis=0),axis=2),
                                           length,atol=1e-6)
