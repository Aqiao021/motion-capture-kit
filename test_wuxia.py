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
                self.assertEqual(len(manifest['clips']),5)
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
