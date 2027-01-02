import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from scipy.spatial.transform import Rotation
from wuxia import build


class Wuxia(unittest.TestCase):
    def test_game_tracks_match_bvh(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(tmp)
            with ZipFile(Path(tmp)/'Wuxia.zip') as z:
                self.assertIsNone(z.testzip())
                manifest=json.loads(z.read('manifest.json'))
                self.assertEqual(len(manifest['clips']),18)
                self.assertEqual([c['id'] for c in manifest['clips'] if c['category']=='transport'],['ride'])
                self.assertEqual(len(manifest['bones']),51)
                self.assertNotIn(b'/*HANDS*/',z.read('Wuxia.html'))
                for clip in manifest['clips']:
                    n=clip['frames']
                    self.assertTrue(all(0<=i<n for i,_ in clip['events']))
                    for actor in clip['actors']:
                        track=json.loads(z.read(actor['track']))
                        rows=z.read(actor['bvh']).decode().split('Frame Time:')[1].splitlines()[1:]
                        data=np.loadtxt(rows)
                        self.assertEqual(data.shape,(n,156))
                        np.testing.assert_allclose(data[:,:3],track['root'],atol=1e-6)
                        quat=np.array(track['rotation'])
                        self.assertTrue(((quat[1:]*quat[:-1]).sum(axis=2)>=-1e-6).all())
                        expected=Rotation.from_euler('ZXY',data[:,3:].reshape(-1,3),degrees=True)
                        actual=Rotation.from_quat(quat.reshape(-1,4))
                        self.assertLess((actual.inv()*expected).magnitude().max(),1e-6)
                        if track['weapon'] is not None:
                            self.assertEqual(np.shape(track['weapon']),(n,2,3))

    def test_duel_events(self):
        from checks.arts import repertoire
        from checks.strike import impacts
        clips={key:actors for key,_,actors,_ in repertoire()}
        self.assertEqual(len(clips['vortex'][0][0]),226)
        for name,events in [('rebound',[(14,1),(31,0)]),('dodge',[(51,0)])]:
            for hit in impacts([a[2] for a in clips[name]],events):
                self.assertTrue(all(.1<t<.95 for t in hit['fractions']))
                self.assertLess(abs(hit['shaft_gap_mm']),4)
        self.assertLess(clips['finish'][1][0][-1,1],.18)
        root,q,blade=clips['summon'][0]
        from skeleton import forward
        distance=np.linalg.norm(blade[:,0]-forward(root,q)['RightHand'],axis=1)
        self.assertGreater(distance.max(),1.5)
        self.assertLess(distance[84],.18)
        np.testing.assert_allclose(np.linalg.norm(blade[:,1]-blade[:,0],axis=1),.68,atol=1e-6)

    def test_legend_contacts(self):
        from checks.legends import skills,effects
        from skeleton import forward
        for key,_,actors,_ in skills():
            root,q,rod=actors[0]
            fx=effects(key,len(root),actors)
            for b in fx['blades']:
                v=np.diff(b['points'],axis=1)
                self.assertLess(np.ptp(np.linalg.norm(v,axis=2)),.00005)
            if key=='catch':
                points=forward(*actors[1][:2])
                mid=(points['LeftHand']+points['RightHand'])/2
                for f in range(26,51):
                    base,tip=rod[f]
                    u=(mid[f]-base)@(tip-base)/np.linalg.norm(tip-base)**2
                    self.assertTrue(0<u<1)
                    self.assertLess(np.linalg.norm(mid[f]+[0,.05,0]-base-u*(tip-base)),.001)
            if key=='ride':
                points=forward(root,q)
                for side in ['Left','Right']:
                    toe=points[side+'ToeBase']
                    np.testing.assert_allclose(toe[:,1],rod[:,0,1]+.018,atol=1e-5)
                    self.assertTrue((abs(toe[:,0]-rod[:,0,0])<.12).all())
            if key=='ward':
                for b,i in zip(fx['blades'],[42,57,72]):
                    d=np.linalg.norm(np.array(b['points'][i][1])-fx['shield']['center'][i])
                    self.assertAlmostEqual(d,fx['shield']['radius'][i],places=4)
