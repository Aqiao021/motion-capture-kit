import unittest
import numpy as np

from checks import blade
from checks.package_angles import COUNT, timeline
from checks.strike import impacts, SIDES


class CameraTests(unittest.TestCase):
    def test_edit_preserves_all_frames(self):
        edit = timeline([(0,'Low'),(17,'Impact'),(67,'Crane')])
        self.assertEqual(edit[34],('Impact',35))
        self.assertEqual([f for _,f in edit],list(range(1,COUNT+1)))
        for cuts in ([],[(2,'Low')],[(0,'x')],[(0,'Arc'),(0,'Low')]):
            with self.assertRaises(ValueError):
                timeline(cuts)

    def test_kick(self):
        tracks = [blade.motion(i) for i in range(2)]
        r,q,_ = tracks[0]
        from fingers import EXTENDED
        from skeleton import forward
        p = forward(r,q,EXTENDED)
        self.assertGreater(p['RightFoot'][40,1],.95)
        self.assertLess(np.ptp(p['LeftFoot'][30:49],axis=0).max(),.001)
        for side,_ in SIDES:
            for key in ('UpLeg','Leg','Foot'):
                local = q[side+key]
                self.assertLess(np.degrees((local[1:]*local[:-1].inv()).magnitude()).max(),64)
        for event in impacts([a[2] for a in tracks],blade.CUTS):
            self.assertLess(event['after_mps'],.01)
            self.assertTrue(all(0<t<1 for t in event['fractions']))
