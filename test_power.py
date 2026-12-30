import unittest
import numpy as np
from scipy.spatial.transform import Rotation as R
from fingers import attach, EXTENDED
from skeleton import BONES
from grip import closure, fist
from impact import respond
from checks.combo import combination


class PowerTests(unittest.TestCase):
    def test_fold_gate(self):
        p = np.zeros((5,21,3))
        for j in (5,9,13,17):
            p[:2,j:j+4,:2] = [[0,0],[0,1],[1,1],[1,0]]
            p[2,j:j+4,0] = np.arange(4)
        p[1,5:9,:2] = [[0,0],[1,0],[2,0],[3,0]]
        p[4] = np.nan
        np.testing.assert_allclose(closure(p),[1,0,0,0,0])

    def test_measured_fist_fades_on_loss(self):
        t = np.arange(18)/30.
        hands = np.full((18,2,21,3),np.nan)
        hands[:5,0] = 0.
        for j in (1,5,9,13,17):
            hands[:5,0,j:j+4,:2] = [[3,0],[3,-1],[2,-1],[2,0]]
            hands[:5,0,j:j+4,2] = (9-j)*.15
        body = np.zeros((len(t),len(BONES),3))
        q,counts = attach(t,hands,body,30,combat=True)
        self.assertEqual(counts,dict(Left=5,Right=0))
        index = list(EXTENDED).index("LeftHandIndex1")
        self.assertAlmostEqual(q[2,index,0],-82,places=3)
        self.assertLess(np.linalg.norm(q[-1,index]),1e-5)

    def test_fingertips_turn_inward(self):
        for side,s in [('Left',1),('Right',-1)]:
            pose = fist(side,[1.])
            for digit in ['Index','Middle','Ring','Pinky']:
                q = R.identity(1)
                tip = np.zeros((1,3))
                for j,length in enumerate((.035,.025,.020),1):
                    q = q*pose[side+'Hand'+digit+str(j)]
                    tip += q.apply([s*length,0,0])
                self.assertLess(s*tip[0,0],-.02)
                self.assertLess(tip[0,1],-.01)

    def test_pad_contact_and_return(self):
        front = [{},{'Left':.57},{'Left':.65},{'Left':.68}]+[{}]*40
        x,hits = respond(front,30,.60)
        self.assertEqual([h['frame'] for h in hits],[3])
        self.assertEqual(x[:2],[0.,0.])
        self.assertGreaterEqual(x[3],.08)
        self.assertLess(abs(x[-1]),.001)

    def test_peak_timing(self):
        root,q,_ = combination()
        points,world = {},{}
        for i,(name,(parent,offset,*_)) in enumerate(EXTENDED.items()):
            r = R.from_euler('ZXY',q[:,i],degrees=True)
            world[name] = world[parent]*r if parent else r
            points[name] = points[parent]+world[parent].apply(offset) if parent else root
        for side,hit in [('Left',20),('Right',32),('Left',143)]:
            def speeds(part):
                return np.linalg.norm(np.diff(points[side+part][hit-6:hit+1],axis=0),axis=1)*30
            wrist = speeds('HandMiddle1')
            if hit!=143:
                self.assertGreater(wrist.argmax(),speeds('Shoulder').argmax())
            self.assertGreater(wrist.max(),4.)
            print(side,hit+1,'knuckle peak m/s',round(float(wrist.max()),3))
