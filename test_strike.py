import unittest
import numpy as np

from checks.strike import motion, impacts, feet, HITS, T, SIDES
from fingers import EXTENDED
from skeleton import forward


class StrikeTests(unittest.TestCase):
    def setUp(self):
        self.tracks = [motion(i) for i in range(2)]

    def test_accelerate_stop_and_recoil(self):
        rods = [track[2] for track in self.tracks]
        for event in impacts(rods):
            i = 'AB'.index(event['attacker'])
            f = event['frame']-1
            speed = np.linalg.norm(np.diff(rods[i][:,1],axis=0),axis=1)*30
            self.assertGreater(speed[f-1],speed[f-2])
            self.assertGreater(speed[f-1],17)
            self.assertLess(speed[f],.01)
            self.assertTrue(all(.1<t<.95 for t in event['fractions']))
            self.assertAlmostEqual(event['shaft_gap_mm'],3.,places=3)
            defender = self.tracks[1-i][0]
            self.assertGreater(abs(defender[f+5,2]-defender[f,2]),.12)

    def test_planted_ankles(self):
        for i,(root,q,_) in enumerate(self.tracks):
            p = forward(root,q,EXTENDED)
            for j,(side,s) in enumerate(SIDES):
                y,z = feet(i,j)
                goal = np.column_stack((s*.15+0*T,y,z))*[(-1)**i,1,(-1)**i]
                err = np.linalg.norm(goal-p[side+'Foot'],axis=1)
                self.assertLess(err[y<=.06501].max(),.001)

    def test_heavy_finish(self):
        f = HITS[-1][0]
        root = self.tracks[1][0]
        self.assertGreater(root[124,2]-root[f,2],.78)
        self.assertLess(root[117,1],.60)
