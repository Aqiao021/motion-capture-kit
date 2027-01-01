import unittest
import json
import numpy as np
from unittest.mock import patch
import web_studio as web
from skeleton import RIG


class BrowserStudio(unittest.TestCase):
    def test_compact_rig(self):
        names = ['Hips','Spine','Head','Hair','Coat']+[
            name+'_'+side for side in 'LR'
            for name in ('Arm','Elbow','Hand','Thigh','Knee','Foot')]
        self.assertEqual(web.mapping(names)['LeftForeArm'],'Elbow_L')
        self.assertEqual(set(web.mapping(list(RIG))),set(RIG))

    def test_missing_wrist(self):
        with self.assertRaisesRegex(ValueError,'LeftHand'):
            web.mapping([k for k in RIG if k!='LeftHand'])

    def test_web_coordinates(self):
        pixels = np.full((3,33,2),np.nan)
        pixels[:,11] = [32,20]
        tracks = [(np.arange(3)/30,None,pixels,None)]
        pose = (np.zeros((3,3)),np.zeros((3,len(RIG),3)),{'frames':3})
        with patch('capture.estimate',return_value=(tracks,(64,80),[],[])), \
                patch('capture.convert',return_value=pose):
            result = json.loads(web.encode(web.motion('sample.mp4')))
        self.assertEqual(result['points'][0][11],[.5,.25])
        self.assertEqual(result['points'][0][12],[-1,-1])
        self.assertEqual(result['turns']['Hips'][0],[0,0,0,1])
        self.assertIn('Frames: 3',result['bvh'])

    def test_extended_rig(self):
        from fingers import EXTENDED
        names=['mixamorig'+name for name in EXTENDED]
        self.assertEqual(len(web.mapping(names)),51)

    @patch('capture.estimate')
    @patch('capture.convert')
    def test_hand_fallback(self,convert,estimate):
        missing=np.full((3,2,21,3),np.nan)
        tracks=[(np.arange(3)/30,None,np.zeros((3,33,2)),missing)]
        estimate.return_value=(tracks,(64,80),[],[])
        convert.return_value=(np.zeros((3,3)),np.zeros((3,len(RIG),3)),{'frames':3})
        result=web.motion('clip.mp4',fingers=True)
        self.assertEqual(len(result['turns']),21)
        self.assertEqual(result['report']['hand_frames'],{'Left':0,'Right':0})
        self.assertTrue(estimate.call_args.kwargs['fingers'])
