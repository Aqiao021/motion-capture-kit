import unittest
import numpy as np
from tracking import perspective,Cast,markers,prop_track
from test_motion import samples
from skeleton import solve


class Tracking(unittest.TestCase):
    def test_camera(self):
        t,p,_ = samples(30)
        p *= [1,-1,-1]
        translation = np.column_stack([t*.2,t*0,4-t*.5])
        projected = p+translation[:,None,:]
        pixels = 640*projected[:,:,:2]/projected[:,:,2:]+[640,360]
        pixels[10,15] += 160
        root,info = perspective(p,pixels,(1280,720),90)
        pos,_,_ = solve(t,p*[1,-1,-1],root,10,0,False)
        self.assertAlmostEqual(pos[-1,2],1.45,places=4)
        self.assertLess(abs(root[10,2]+3.5),.02)
        self.assertLess(info["median_error_px"],.01)

    def test_crossing(self):
        cast = Cast()
        for i in range(21):
            pair = [(np.array([x,30]),65,np.eye(3)[k]) for k,x in enumerate([10*i,200-10*i])]
            if i%2:
                pair.reverse()
            if i==8:
                pair.pop()
            selection = cast.assign(i/30,pair,i+1)
            self.assertEqual(len(selection),len(pair))
            for k,j in selection.items():
                self.assertEqual(k,np.argmax(pair[j][2]))
        same = [(np.array([10,30]),65,np.zeros(3))]*2
        cast = Cast()
        cast.assign(0,same,1)
        self.assertFalse(cast.assign(.1,same,2))
        self.assertEqual(cast.uncertain,[2])

    def test_no_hand_duplication(self):
        from types import SimpleNamespace as Obj
        from fingers import assign_cast
        point = Obj(x=.5,y=.5,z=0)
        result = Obj(hand_landmarks=[[point]],hand_world_landmarks=[[point]*21])
        xy = np.zeros((33,2))
        xy[15] = 50
        people = {0:xy,1:xy.copy()}
        self.assertTrue(all(np.isnan(a).all() for a in assign_cast(result,people,100,100).values()))
        people[1][15] = 60
        hands = assign_cast(result,people,100,100)
        self.assertTrue(np.isfinite(hands[0][0]).all() and np.isnan(hands[1]).all())

    def test_marked_prop(self):
        rgb = np.zeros((200,300,3),np.uint8)
        rgb[110:120,40:50] = [0,240,230]
        rgb[30:40,120:130] = [235,0,250]
        observed = markers(rgb)
        pixels = np.zeros((10,33,2))
        pixels[:,11:13,1] = 100
        pixels[:,15] = [44,114]
        xy = np.tile(observed,(10,1,1))
        xy[4:7] = np.nan
        t = np.arange(10)/10
        result = prop_track(t,xy,pixels,t)
        self.assertEqual(result['hand'],'LeftHand')
        self.assertAlmostEqual(result['frames'][2],np.pi/4,places=5)
        self.assertIsNone(result['frames'][5])
        rgb[140:150,120:130] = [235,0,250]
        self.assertTrue(np.isnan(markers(rgb)).all())
