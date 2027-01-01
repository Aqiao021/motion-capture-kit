import unittest
import numpy as np
from crossguard import solve, audit, lag, LENGTH


def rig(reach):
    d = {'Spine':[0,.081,-.006]}
    for side,s in [('R',-1),('L',1)]:
        for name,x,y,z in [('Arm',.086,.141,.003),('Elbow',.078,-.13,.01),
                           ('Hand',reach,-.089,.038),('Thigh',.045,-.015,-.006),
                           ('Knee',.005,-.241,.008),('Foot',0,-.202,-.016)]:
            d[name+'_'+side] = np.array([s*x,y,z])
    return d


class Guard(unittest.TestCase):
    def setUp(self):
        self.cast = solve([rig(.095),rig(.079),rig(.079)])

    def test_contacts_and_stance(self):
        report = audit(self.cast)
        self.assertEqual(len(report['events']),20)
        self.assertLess(max(report['stance_mm']),.001)
        for o in self.cast:
            np.testing.assert_allclose(np.linalg.norm(o['tip']-o['hand'],axis=1),LENGTH)

    def test_miss_fails(self):
        self.cast[0]['tip'][70,0] += .03
        with self.assertRaises(ValueError):
            audit(self.cast)

    def test_overextended_blade_fails(self):
        o = self.cast[1]
        o['tip'][21] = o['hand'][21]+.05*(o['tip'][21]-o['hand'][21])
        with self.assertRaises(ValueError):
            audit(self.cast)

    def test_follow_through(self):
        trace = lag([100]+[0]*90,23)
        self.assertLess(max(trace),23)
        self.assertGreater(trace[1],trace[0])
        self.assertLess(min(trace),0)
        self.assertLess(abs(trace[-1]),.001)

