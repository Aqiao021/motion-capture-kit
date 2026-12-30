"""Controlled signals for fast strikes, planted feet, occlusion and rig aliases."""
import unittest
import numpy as np
from scipy.spatial.transform import Rotation as R

from test_motion import samples
from skeleton import BONES, solve, forward


def joints(result):
    pos, angles, _ = result
    return forward(pos,{k:R.from_euler("ZXY",angles[:,i],degrees=True)
                       for i,k in enumerate(BONES)})


class Upgrades(unittest.TestCase):
    def test_strike(self):
        _,p,root = samples(60)
        t = np.arange(60)/60
        a = np.exp(-((t-.5)/.041)**2)*1.24
        direction = np.stack([np.cos(a),np.sin(a),a*0],1)
        p[:,15] = p[:,13]+.25*direction
        p[:,19] = p[:,13]+.34*direction
        normal = solve(t,p,root,60,1,True)
        quick = solve(t,p,root,60,1,True,combat=True)
        def err(res):
            j = joints(res)
            v = j['LeftHand']-j['LeftForeArm']
            return abs(a.max()-np.arctan2(v[:,1],v[:,0]).max())
        print("peak error deg",np.degrees(err(normal)),np.degrees(err(quick)))
        self.assertLess(err(quick),err(normal)*.5)
        p[45,15] += 2
        self.assertIn(46,solve(t,p,root,60,1,True,combat=True)[2]['rejected_spikes']['15'])

    def test_lock(self):
        _,p,root = samples(60)
        t = np.arange(60)/60
        root[:,0] = .012*np.sin(6*t)
        p[:,25:27,2] += .09
        raw = solve(t,p,root,60,0,False)
        fixed = solve(t,p,root,60,0,False,foot_lock=True)
        def drift(r):
            return np.ptp(joints(r)['LeftToeBase'][:,0])
        print("toe spread mm",drift(raw)*1000,drift(fixed)*1000)
        self.assertLess(drift(fixed),drift(raw)*.15)
        root[20:40,1] = .35
        air = solve(t,p,root,60,0,False,foot_lock=True)
        self.assertGreater(joints(air)['LeftToeBase'][30,1],.30)
        self.assertTrue(all(not (s['first']<=31<=s['last']) for s in air[2]['contacts']))

    def test_map(self):
        from rigmap import match
        names = ['mixamorig:'+k for k in BONES]
        self.assertEqual(len(match(BONES,names)),21)
        for alias in ['forearm.L','J_Bip_L_LowerArm','lowerarm_l','Elbow_L','DEF-forearm.L']:
            self.assertEqual(match(['LeftForeArm'],[alias]),{'LeftForeArm':alias})
        self.assertNotIn('LeftHand',match(['LeftHand'],['LeftHand','hand.L']))
        self.assertEqual(match(['RightHandPinky3'],['LittleDistal.R'])['RightHandPinky3'],'LittleDistal.R')

    def test_contact_transition(self):
        _,p,root = samples(90)
        t = np.arange(90)/30
        p[:,25:27,2] = .09
        root[:,0] = .04*np.sin(2*t)
        root[:,1] = .22*np.maximum(0,np.sin(np.pi*(t-1)))**2
        raw = solve(t,p,root,30,0,False)
        fixed = solve(t,p,root,30,0,False,foot_lock=True)
        correction = joints(fixed)["LeftLeg"]-joints(raw)["LeftLeg"]
        self.assertLess(np.linalg.norm(np.diff(correction,n=2,axis=0),axis=1).max(),.015)
        self.assertLess(np.linalg.norm(correction[45]),1e-7)
        self.assertGreater(len(fixed[2]["contacts"]),0)

    def test_hands(self):
        from fingers import attach, EXTENDED, pair
        self.assertEqual(pair(np.array([[100,50],[20,40]]),[[19,42],[101,54]],30),{0:1,1:0})
        self.assertEqual(pair(np.array([[100,50],[20,40]]),[[200,250]],30),{})
        t,p,root = samples(10)
        _,angles,_ = solve(t,p,root,30,0,True)
        hands = fake_hand(10)
        hands[3:8,0] = np.nan
        result,info = attach(t,hands,angles,30)
        self.assertEqual(result.shape,(30,51,3))
        self.assertEqual(info['Left'],5)
        self.assertTrue(np.isfinite(result).all())
        ix = list(EXTENDED).index('LeftHandIndex2')
        self.assertGreater(abs(result[1,ix]).max(),20)
        self.assertTrue(np.allclose(result[15,ix],0))
        self.assertTrue(np.allclose(result[:,list(EXTENDED).index('RightHandIndex2')],0))


def fake_hand(n):
    h = np.full((n,2,21,3),np.nan)
    h[:,0,0] = 0
    for i in range(5):
        for j in range(4):
            h[:,0,1+i*4+j] = [.08+.025*min(j,1),-.02*max(0,j-1),.02*(2-i)]
    return h
