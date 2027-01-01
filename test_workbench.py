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

    def test_partial_distal_swaps(self):
        t,p,_=samples(240)
        t=t/3
        p[:,27,0]=.34
        p[:,28,0]=-.34
        for j in [15,16,27,28]:
            p[:,j,2]+=.1*np.sin(4*t+j)
        p += np.random.default_rng(12).normal(0,.005,p.shape)
        x=p.copy()
        for i in range(5,235,10):
            j=[15,16,19,20] if i%20==5 else [27,28,31,32]
            x[i,j]=p[i,[j[1],j[0],j[3],j[2]]]
        y,flags=correct_crossings(t,x)
        bad=lambda a:(a!=p).any(axis=(1,2))
        self.assertEqual(sum(bad(x)),23)
        self.assertLessEqual(sum(bad(y)),1)
        self.assertFalse((~bad(x)&bad(y)).any())
