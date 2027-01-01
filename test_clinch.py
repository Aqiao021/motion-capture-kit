import unittest
import numpy as np
from checks.clinch import motion, weapon, JOIN, DROP
from unmarked import locate, resolve


class ClinchTests(unittest.TestCase):
    def test_shared_handle(self):
        base,q = weapon()
        a,_,red = motion(0)
        b,_,blue = motion(1)
        np.testing.assert_allclose(blue[:DROP+1],base[:DROP+1],atol=1e-5)
        np.testing.assert_allclose(red[JOIN:],(base+q.apply([0,0,-.14]))[JOIN:],atol=1e-5)
        self.assertGreater(DROP-JOIN,20)
        self.assertGreater(np.ptp(a[:32,0]),.3)
        self.assertLess(b[-1,1],.16)

    def test_slip_leads_with_shoulders(self):
        root,q,_ = motion(0)
        chest = q['Hips']*q['Spine']*q['Chest']
        facing = chest.apply([0,0,1])
        self.assertGreater(facing[20,0],.9)
        self.assertLess(q['Hips'].apply([0,0,1])[20,0],.55)
        self.assertGreater(root[23,0]-root[9,0],.45)
        self.assertLess(root[23,1],root[17,1]-.08)

    def test_fall_has_separate_contacts(self):
        from skeleton import forward
        from checks.relay import EXTENDED
        root,q,_ = motion(1)
        pos = forward(root,q,EXTENDED)
        self.assertLess(root[124,1],.17)
        self.assertGreater(pos['Head'][124,1],.55)
        self.assertLess(pos['Head'][128,1],.28)
        self.assertGreater(pos['RightHand'][124,1]-pos['LeftHand'][124,1],.45)
        self.assertGreater(pos['LeftFoot'][128,1]-pos['RightFoot'][128,1],.2)
        self.assertGreater(pos['Head'][130,1],pos['Head'][128,1]+.02)

    def test_no_markers(self):
        image = np.zeros((240,320,3),np.uint8)
        wrists = np.array([[50.,110.],[240.,210.]])
        self.assertIsNone(locate(image,wrists,82))
        image[108:113,68:186] = 200
        _,tip,axis = locate(image,wrists,82)
        self.assertGreater(axis[0],.99)
        self.assertLess(abs(tip[0]-185),8)

    def test_uncertain_stays_empty(self):
        t = np.arange(18)/30
        obs = [((15,np.array([180.,100.]),np.array([1.,0.])),
               np.array([[20.,92.],[40.,220.],[120.,190.],[30.,210.]]),100.)]*len(t)
        tracks,_,angle = resolve(t,obs,t,[8])
        self.assertIsNone(tracks[0]['frames'][7])
        self.assertTrue(np.isnan(angle[7]))
        self.assertEqual(tracks[0]['valid'],17)
        self.assertEqual(tracks[1]['valid'],0)

    def test_two_frame_reversal_and_missing_frame(self):
        t = np.arange(18)/30
        w = np.array([[20.,92.],[40.,220.],[120.,190.],[30.,210.]])
        obs = [((15,np.array([180.,100.]),np.array([1.,0.])),w,100.)]*len(t)
        for i in (6,7):
            obs[i] = ((15,np.array([20.,100.]),np.array([-1.,0.])),w,100.)
        obs[12] = (None,w,100.)
        tracks,_,angle = resolve(t,obs,t)
        np.testing.assert_allclose(angle[6:8],0,atol=1e-8)
        self.assertTrue(np.isnan(angle[12]))
        self.assertIsNone(tracks[0]['frames'][12])
