import unittest
import numpy as np
from fabric import Springs, FABRICS
from skeleton import fit,forward,solve
from test_motion import samples


class SecondaryMotion(unittest.TestCase):
    def test_quiet_and_settle(self):
        for kind in FABRICS:
            for fps in (24,30,60,120):
                spring = Springs(fps,kind)
                self.assertEqual(spring.lag("hem",1.,2,.4),0)
                trace = [spring.lag("hem",0.,2,.4) for _ in range(fps*3)]
                self.assertLessEqual(max(map(abs,trace)),.400001)
                self.assertLess(abs(trace[-1]),1e-5)
                self.assertEqual(spring.lag("other",.5,2,.4),0)

    def test_response(self):
        def samples_at(fps,kind):
            spring = Springs(fps,kind)
            return np.array([spring.lag("tip",min(i/fps,.5),2.2,.4)
                             for i in range(fps+1)])[::fps//30]
        silk = samples_at(30,"silk")
        np.testing.assert_allclose(silk,samples_at(60,"silk"),atol=.0001)
        self.assertGreater(np.ptp(silk),np.ptp(samples_at(30,"denim")))

    def test_shoulder_reach(self):
        _,p,_ = samples()
        p[3:,13] = p[3:,11]+[.1,.21,.19]
        local = fit(p)
        out = forward(np.zeros((len(p),3)),local)
        self.assertGreater(out["LeftArm"][-1,1]-out["LeftArm"][0,1],.015)
        self.assertGreater(out["LeftArm"][-1,2]-out["LeftArm"][0,2],.01)
        v = out["LeftForeArm"][-1]-out["LeftArm"][-1]
        goal = p[-1,13]-p[-1,11]
        np.testing.assert_allclose(v/.29,goal/np.linalg.norm(goal),atol=1e-6)
        np.testing.assert_allclose(local["RightShoulder"].magnitude(),0)

    def test_retime_keeps_samples_and_linear_gap(self):
        t,p,root = samples()
        root[:,0] = np.sin(t*6)
        root[4:6] = np.nan
        x = solve(t,p,root,30,0,False)[0][:,0]
        ok = np.isfinite(root[:,0])
        np.testing.assert_allclose(x[::3][ok],root[ok,0],atol=1e-6)
        np.testing.assert_allclose(x[9:19],np.linspace(root[3,0],root[6,0],10),atol=1e-6)
