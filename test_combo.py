import unittest
import numpy as np
from scipy.spatial.transform import Rotation as R
from checks.combo import combination, HITS, BONES
from fingers import EXTENDED


class CombinationTests(unittest.TestCase):
    def test_strikes_and_footwork(self):
        root, angles, contacts = combination()
        self.assertEqual(angles.shape, (193,51,3))
        world, point = {}, {}
        for i, name in enumerate(BONES):
            parent, offset = EXTENDED[name][:2]
            q = R.from_euler('ZXY', angles[:,i], degrees=True)
            self.assertLess(np.degrees((q[1:]*q[:-1].inv()).magnitude()).max(),45)
            world[name] = world[parent]*q if parent else q
            point[name] = point[parent]+world[parent].apply(offset) if parent else root
        self.assertEqual(len(HITS),6)
        self.assertGreater(point['RightFoot'][109,2]-point['LeftFoot'][109,2],.75)
        self.assertGreater(point['RightFoot'][109,1],.58)
        self.assertGreater(point['LeftHand'][20,2]-point['LeftArm'][20,2],.50)
        self.assertGreater(point['RightHand'][32,2]-point['RightArm'][32,2],.50)
        self.assertGreater(root[110,1]-root[56,1],.18)
        supported = np.zeros(len(root),bool)
        for segment in contacts:
            span = slice(segment['first']-1,segment['last'])
            supported[span] = True
            foot = point[segment['side']+'Foot'][span]
            self.assertLess(np.ptp(foot,axis=0).max(),.002)
        self.assertTrue(supported.all())
