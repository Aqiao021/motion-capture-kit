import unittest
import numpy as np

from continuity import Weapon, recover
from checks.footwork import entry,foot,N
from checks.clinch import motion
from test_motion import samples


class StageTests(unittest.TestCase):
    def test_bracketed_recovery(self):
        t,w,_ = samples(24)
        t /= 3
        xy = w[:,:,:2]*140+250
        xy[:,:,0] += t[:,None]*90
        truth = xy.copy()
        w[5:9] = np.nan
        xy[5:9] = np.nan
        w[12:23] = np.nan
        xy[12:23] = np.nan
        a,b,frames = recover((t,w,xy),[])
        self.assertEqual(frames,[6,7,8,9])
        np.testing.assert_allclose(b[5:9],truth[5:9])
        self.assertTrue(np.isnan(a[16]).all())
        self.assertTrue(np.isnan(xy[7]).all())
        self.assertFalse(recover((t,w,xy),[10])[2])

    def test_independent_blade(self):
        from unmarked import locate
        w = Weapon()
        image = np.zeros((240,320,3),np.uint8)
        image[108:113,68:186] = 200
        wrists = np.array([[50.,110.],[240.,210.]])
        w.push(0,image,(locate(image,wrists,82),wrists,82),True)
        empty = None,np.full((4,2),np.nan),0
        w.push(.033,np.roll(image,4,axis=0),empty,True)
        self.assertEqual(w.rows[-1]["method"],"image")
        self.assertAlmostEqual(w.rows[-1]["endpoints_px"][1][1],114,delta=4)
        w.push(.066,np.zeros_like(image),empty,True)
        self.assertIsNone(w.rows[-1]["endpoints_px"])
        w.push(.5,image,empty,True)
        self.assertIsNone(w.rows[-1]["endpoints_px"])

    def test_steps_and_handoff(self):
        for i in range(2):
            a,q,_ = entry(i)
            b,original,_ = motion(i)
            self.assertEqual(len(a),232)
            self.assertGreater(np.ptp(a[:N,0]),1.)
            np.testing.assert_allclose(a[N:],b)
            for k in original:
                np.testing.assert_allclose(q[k][N:].as_matrix(),original[k].as_matrix(),atol=1e-7)
            for j in range(2):
                p = foot(i,j)
                planted = np.maximum(p[:-1,1],p[1:,1])<.066
                np.testing.assert_allclose(np.diff(p,axis=0)[planted],0,atol=1e-6)
