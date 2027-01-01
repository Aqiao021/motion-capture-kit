import unittest
import numpy as np

from checks import weight
from checks.strike import T, SIDES, impacts
from fingers import EXTENDED
from skeleton import forward


class WeightTests(unittest.TestCase):
    def setUp(self):
        self.tracks = [weight.motion(i) for i in range(2)]

    def test_support(self):
        for actor,(root,q,_) in enumerate(self.tracks):
            pts = forward(root,q,EXTENDED)
            free = np.ones(len(T),bool)
            for j,(side,_) in enumerate(SIDES):
                y,z,x = weight.feet(actor,j)
                actual = pts[side+'Foot']
                np.testing.assert_allclose(actual[:,1],y,atol=1e-5)
                planted = y<.06501
                free &= ~planted
                target = np.column_stack((x,z))*(-1)**actor
                np.testing.assert_allclose(actual[planted][:,[0,2]],target[planted],atol=1e-5)
            np.testing.assert_array_equal(T[free],[] if actor else np.arange(63,80))

    def test_turn(self):
        root,q,_ = self.tracks[0]
        np.testing.assert_allclose(np.diff(root[62:81,1],n=2)*900,-9.81,atol=1e-6)
        direction = q['Hips'].apply([0,0,1])
        angle = np.unwrap(np.arctan2(direction[:,0],direction[:,2]))
        self.assertGreater(np.degrees(angle[80]-angle[62]),340)
        self.assertLess(root[83,1],root[80,1]-.2)

    def test_bind_and_stagger(self):
        rods = [track[2] for track in self.tracks]
        lock = impacts(rods,[(f,0) for f in range(36,52)])
        for e in lock:
            self.assertTrue(all(.1<t<.9 for t in e['fractions']))
            self.assertAlmostEqual(e['shaft_gap_mm']+34,28,places=3)
        self.assertGreater(np.ptp([e['point'][1] for e in lock]),.18)
        root = self.tracks[1][0]
        self.assertGreater(root[125,2]-root[104,2],.8)
