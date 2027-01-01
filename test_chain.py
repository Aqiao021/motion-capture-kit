import unittest

import numpy as np

from checks import blade, strike


class SwordChain(unittest.TestCase):
    def test_attack_order_and_recovery(self):
        paths = [blade.motion(i,True)[2] for i in range(2)]
        contacts = strike.impacts(paths,blade.CHAIN)
        self.assertEqual([(e['frame'],e['attacker']) for e in contacts],
                         [(23,'A'),(33,'A'),(65,'B'),(78,'B'),(103,'A')])
        for e in contacts:
            self.assertGreater(e['before_mps'],15)
            self.assertLess(e['after_mps'],.01)
            self.assertTrue(all(.1<t<.9 for t in e['fractions']))
        # Keep the approach on separate planes before the fourth bind.
        self.assertGreater(paths[1][76,0,0]-paths[0][76,0,0],.05)
        for actor,rod in enumerate(paths):
            self.assertTrue(np.isfinite(rod).all())
            np.testing.assert_allclose(np.linalg.norm(rod[:,1]-rod[:,0],axis=1),.68)
            np.testing.assert_allclose(rod[:23],blade.motion(actor)[2][:23],atol=1e-7)
