import unittest
import numpy as np

from checks.evade import BLOCKS, motion, feet, evasion_report
from checks.strike import impacts, SIDES
from fingers import EXTENDED
from skeleton import forward


class EvadeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.poses = []
        cls.rods = []
        for i in range(2):
            root,q,rod = motion(i)
            cls.poses.append(forward(root,q,EXTENDED))
            cls.rods.append(rod)

    def test_follow_through(self):
        for event in evasion_report(self.rods,self.poses):
            self.assertLess(event['reference_m'],.12)
            self.assertGreater(event['target_distance_m'],.24)
            self.assertGreater(event['after_mps'],2.5)

    def test_guard(self):
        for event in impacts(self.rods,BLOCKS):
            self.assertTrue(all(.1<x<.9 for x in event['fractions']))
            self.assertAlmostEqual(event['shaft_gap_mm'],3.,places=3)
            self.assertGreater(event['before_mps'],16)
            self.assertLess(event['after_mps'],.01)

    def test_weight_transfer(self):
        for actor,p in enumerate(self.poses):
            for index,(side,_) in enumerate(SIDES):
                y,z,x = feet(actor,index)
                goal = np.column_stack((x,y,z))*[(-1)**actor,1,(-1)**actor]
                np.testing.assert_allclose(p[side+'Foot'],goal,atol=.001)
        self.assertGreater(self.poses[1]['Hips'][130,2]-self.poses[1]['Hips'][109,2],.86)
