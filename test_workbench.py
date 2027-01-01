import unittest
import numpy as np
from test_motion import samples
from skeleton import RIG, correct_crossings
from workbench import validate,nearest


class WorkbenchTests(unittest.TestCase):
    def test_override(self):
        rig = {k:v[0] for k,v in RIG.items()}
        rig["HeroForearm"] = rig.pop("LeftForeArm")
        rig["LeftHand"] = "HeroForearm"
        self.assertIn("LeftForeArm",validate(rig,{},RIG)[1])
        result,missing,errors = validate(rig,{"LeftForeArm":"HeroForearm"},RIG)
        self.assertFalse(missing or errors)
        self.assertEqual(len(result),21)
        with self.assertRaises(ValueError):
            validate(rig,{"LeftArm":"LeftHand","LeftForeArm":"LeftHand"},RIG)
        self.assertTrue(validate(rig,{"LeftForeArm":"HeroForearm","LeftHand":"RightHand",
                                       "RightHand":"LeftHand"},RIG)[2])

    def test_aliases_and_times(self):
        from rigmap import match
        self.assertEqual(match(RIG,["左ひじ","右前臂","骨盆"]),
                         {"LeftForeArm":"左ひじ","RightForeArm":"右前臂","Hips":"骨盆"})
        self.assertEqual(nearest([0,.024,.1],.05),1)
        self.assertEqual(nearest([0,.024,.1],.3),2)

    def test_fast_label_flip(self):
        t,p,_ = samples()
        t = t/3
        damaged = p.copy()
        damaged[4,[15,16,19,20,27,28,31,32]] = p[4,[16,15,20,19,28,27,32,31]]
        restored,flags = correct_crossings(t,damaged)
        self.assertEqual(flags["腕"],[5])
        np.testing.assert_allclose(restored[:,[15,16,19,20]],p[:,[15,16,19,20]])
        # Close ankles provide too little evidence. Never force the swap.
        self.assertNotIn("踝",flags)
        self.assertEqual(correct_crossings(t,p)[1],{})
        self.assertEqual(correct_crossings(t*4,damaged)[1],{})
