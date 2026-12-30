import unittest
import numpy as np
from cloth_solver import Panel,capsule_project
from checks.movement import movement


class Dynamics(unittest.TestCase):
    def setUp(self):
        self.grid = np.array([[(x*.06,0.,.35-z*.06) for x in range(4)] for z in range(4)])

    def test_stop(self):
        for rate in (24,60):
            cloth = Panel(self.grid,rate,"silk")
            curve = []
            for i in range(rate*2):
                goal = self.grid+[0.,min(1.,i/rate*3)*.16,0.]
                y = cloth.step(goal)
                np.testing.assert_allclose(y[0],goal[0],atol=1e-8)
                self.assertTrue(np.isfinite(y).all())
                self.assertGreaterEqual(y[:,:,2].min(),.006)
                curve.append(abs(y[-1,0,1]-goal[-1,0,1]))
            self.assertGreater(max(curve),.015)
            self.assertLess(curve[-1],.01)

    def test_constraints(self):
        cloth = Panel(self.grid,30,"cotton")
        cloth.step(self.grid)
        # Force two remote vertices to coincide and check both move apart.
        cloth.x[15] = cloth.x[4]
        cloth.project(cloth.a,cloth.b,cloth.thickness,.55,True)
        self.assertGreater(cloth.contacts,0)
        self.assertGreater(np.linalg.norm(cloth.x[15]-cloth.x[4]),.01)
        self.assertLess(np.linalg.norm(cloth.x[15]-cloth.x[4]),cloth.thickness)
        y = capsule_project(np.array([[0.,0.,0.],[0.,0.,2.]]),np.zeros(3),np.array([0.,0.,1.]),.1,(1,0,0))
        np.testing.assert_allclose(y,[[.1,0,0],[0,0,2]])
        low = self.grid-[0,0,.25]
        cloth = Panel(low,30,"denim")
        y = cloth.step(low,[(np.array([0.,0.,0.]),np.array([0.,0.,.5]),.08)])
        self.assertGreater(cloth.body_contacts,0)
        self.assertGreaterEqual(y[:,:,2].min(),.006)

    def test_motion(self):
        hip,angles = movement()
        self.assertEqual(angles.shape,(151,21,3))
        self.assertGreater(np.max(np.abs(angles[20:70]-angles[0])),30)
        np.testing.assert_allclose(hip[-1],hip[0])
        np.testing.assert_allclose(angles[-1],angles[0])
