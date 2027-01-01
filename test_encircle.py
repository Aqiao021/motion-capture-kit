import unittest
import numpy as np

from checks.encircle import CLIPS, T, pose, SIDES
from skeleton import forward
from fingers import EXTENDED


class EncircleTests(unittest.TestCase):
    def test_stance_anchors_and_contiguous_clips(self):
        self.assertEqual([i for a,b in CLIPS.values() for i in range(a,b+1)],
                         list(range(1,len(T)+1)))
        for actor in range(3):
            root,q,feet = pose(actor)
            positions = forward(root,q,EXTENDED)
            self.assertTrue(np.isfinite(np.stack(list(positions.values()))).all())
            self.assertGreater(np.linalg.norm(np.ptp(root[:,[0,2]],axis=0)),2)
            self.assertGreater(np.linalg.norm(np.diff(root[:,[0,2]],axis=0),axis=1).sum(),6)
            for (name,_),(foot,_) in zip(SIDES,feet):
                contact = foot[:,1]<.06501
                self.assertGreater(int(contact.sum()),45)
                np.testing.assert_allclose(positions[name+'Foot'][contact],foot[contact],atol=.0001)
                planted = contact[1:] & contact[:-1]
                np.testing.assert_allclose(np.diff(foot,axis=0)[planted],0,atol=.0001)

    def test_ballistic_turn_and_recovery(self):
        root,q,_ = pose(0)
        np.testing.assert_allclose(np.diff(root[96:117,1],n=2)*30**2,-9.81,atol=1e-6)
        face = q["Hips"].apply([0,0,1])
        self.assertLess(np.dot(face[96],face[110]),-.75)
        self.assertLess(root[120,1],root[116,1]-.14)
