import unittest
import numpy as np
from folds import mesh_pairs, separate


class Folds(unittest.TestCase):
    def test_through_face_without_point_contact(self):
        old = np.array([[0.,0,0],[1.,0,0],[0.,1,0],[.25,.25,.1]])
        x = old.copy()
        x[3,2] = -.1
        geometry = np.array([[0,1,2]]),np.array([[False],[False],[False],[True]])
        count = separate(x,old,np.array([0,0,0,1]),geometry,.02)
        self.assertEqual(count,1)
        np.testing.assert_allclose(x[:3],old[:3])
        self.assertAlmostEqual(x[3,2],.02)
        x[3] = [2,2,-.1]
        self.assertEqual(separate(x,old,np.ones(4),geometry,.02),0)

    def test_pins_and_degenerate(self):
        x = np.zeros((16,3))
        grid = mesh_pairs(4,4)
        self.assertEqual(separate(x,x.copy(),np.ones(16),grid,.03),0)
        self.assertTrue(np.isfinite(x).all())
        self.assertFalse(grid[1][0,0])
        self.assertTrue(grid[1][15,0])
