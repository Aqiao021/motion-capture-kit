import unittest

import numpy as np
from scipy.spatial.transform import Rotation

from checks.stunt import FPS, crossings, pose
from reaction import Recoil


class StuntTests(unittest.TestCase):
    def test_recoil_substeps_and_carry(self):
        base = Rotation.from_euler('y', 90, degrees=True)
        first, second = Recoil(), Recoil()
        a = first.step(base, .06, [4, 0, 0])
        second.step(base, .02, [4, 0, 0])
        b = second.step(base, .04)
        np.testing.assert_allclose(a.as_matrix(), b.as_matrix(), atol=1e-12)
        self.assertGreater((base.inv()*a).magnitude(), .06)
        c = second.step(base, .01, [4, 0, 0])
        self.assertGreater((base.inv()*c).magnitude(), (base.inv()*b).magnitude())
        self.assertLess((base.inv()*second.step(base, 1)).magnitude(), 1e-6)
        with self.assertRaises(ValueError):
            second.step(base, -.1)

    def test_two_clashes_and_miss(self):
        a = pose('clash', False)[2]['weapon']
        b = pose('clash', True)[2]['weapon']*[-1,1,-1]
        result = crossings(a, b)
        self.assertEqual(list(result), [22,23,24,25,62,63,64,65,66])
        np.testing.assert_allclose(list(result.values()), .045)
        self.assertFalse(crossings(a, b+[1,0,0]))

    def test_ballistic_arcs_and_recovery(self):
        jump = pose('clash', False)[0]
        fall = pose('sweep', True)[0]
        for arc in (jump[50:66], fall[50:61]):
            np.testing.assert_allclose(np.diff(arc, n=2, axis=0)[:,1:]*FPS**2,
                                       np.tile([-9.81,0],(len(arc)-2,1)), atol=1e-8)
        self.assertGreater(fall[-1,1]-fall[63,1], .68)

    def test_reachable_foot_targets(self):
        for clip in ('clash','sweep'):
            for blue in (False,True):
                meta = pose(clip, blue)[2]
                for side in ('Left','Right'):
                    err = meta[side+'FootError']
                    self.assertLess(err.max(), .002)
                    if clip=='clash' and not blue:
                        err = np.r_[err[:50],err[65:]]
                    self.assertLess(err.max(), 1e-6)
