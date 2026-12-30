import unittest
import numpy as np
from scipy.spatial.transform import Rotation
from dynamics import resolve_roll,flex_limit,motion_events
from blade import straight_prop
from tracking import Cast,prop_track
from skeleton import swing,BONES


def frame(angles):
    yy,xx = np.indices((400,400))-200
    img = np.zeros((400,400,3),np.uint8)
    for angle in np.radians(angles):
        u,v = np.cos(angle),np.sin(angle)
        mask = (abs(yy*u-xx*v)<3)&(xx*u+yy*v>0)&(xx*u+yy*v<153)
        img[mask] = 220
    return img


class Performance(unittest.TestCase):
    def test_roll(self):
        x = np.linspace(-.45,.45,101)
        directions = np.column_stack([-np.cos(x),np.sin(x),0*x+.003])
        axis = np.array([1.,0,0])
        raw = swing(axis,directions)
        smooth = resolve_roll(raw,axis,60)
        np.testing.assert_allclose(raw.apply(axis),smooth.apply(axis),atol=1e-8)
        self.assertLess((smooth[:-1].inv()*smooth[1:]).magnitude().max(),.02)
        extreme = Rotation.from_euler("x",[[12],[160],[179]],degrees=True)
        np.testing.assert_allclose(np.degrees(flex_limit(extreme,155).magnitude()),[12,155,155])

    def test_timing(self):
        t = np.arange(121)/60
        base = np.column_stack((t*3,t*0,t*0))
        p = {k:base.copy() for k in BONES}
        stroke = np.tanh((t-1)*12)
        for part,scale in (("Arm",.04),("ForeArm",.13),("Hand",.22)):
            p["Left"+part][:,0] += scale*stroke
        e, = motion_events(p,60)
        self.assertEqual((e["joint"],e["peak"],e["time_s"]),("LeftHand",61,1))
        self.assertLess(e["start"],61)
        self.assertGreater(e["end"],61)
        self.assertAlmostEqual(sum(e["projected_m_s"].values()),e["speed_m_s"],delta=.002)

    def test_straight_prop(self):
        for angle in (0,41,90,146,211,331):
            img = frame([angle])
            if angle%2:
                img = 255-img
            a,b = straight_prop(img,np.array([201,198]),100)
            self.assertGreater(np.linalg.norm(b-a),140)
            error = np.degrees(np.arctan2(*(b-a)[::-1]))-angle
            self.assertLess(abs((error+180)%360-180),2)
        for img in (frame([]),frame([0,90])):
            self.assertTrue(np.isnan(straight_prop(img,np.array([200,200]),100)).all())
        marks = np.array([[[200.,200.],[345.,200.]]]*5)
        marks[2] = np.nan
        t = np.arange(5)/60
        report = prop_track(t,marks,np.full((5,33,2),200.),t,"Right")
        self.assertEqual(report["hand"],"RightHand")
        self.assertIsNone(report["frames"][2])

    def test_occlusion(self):
        track = Cast()
        a,b = [(np.array([x,0]),100,c) for x,c in zip((0,120),np.eye(3))]
        track.assign(0,[a,b],1)
        for i in range(1,7):
            self.assertEqual(track.assign(i/30,[b],i+1),{1:0})
        self.assertEqual(track.assign(7/30,[b,a],8),{1:0,0:1})
        for i in range(8,30):
            track.assign(i/30,[b],i+1)
        self.assertEqual(track.assign(1,[b,a],31),{1:0})
        self.assertIn(31,track.uncertain)
