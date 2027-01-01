"""Exercise local media conversion and partial skeleton mapping without model downloads."""
from pathlib import Path
import tempfile
import unittest
import av
import numpy as np
from web_studio import mapping
from video_clip import prepare


class Interchange(unittest.TestCase):
    def test_unknown_names_keep_partial_matches(self):
        result=mapping(['mixamorigHips','custom_arm','Elbow_L'],partial=True)
        self.assertEqual(result['bones'],{'Hips':'mixamorigHips','LeftForeArm':'Elbow_L'})
        self.assertIn('LeftArm',result['required'])

    def test_duration_limits(self):
        for start,end in ((-1,5),(1,0),(1,61),(float('nan'),2)):
            with self.assertRaises(ValueError):
                prepare('invalid',start,end,print)

    def test_local_avi_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'clip.avi'
            with av.open(str(source),'w') as f:
                stream=f.add_stream('mpeg4',rate=10)
                stream.width=64
                stream.height=48
                for i in range(20):
                    frame=av.VideoFrame.from_ndarray(np.full((48,64,3),10*i,dtype=np.uint8),format='rgb24')
                    for packet in stream.encode(frame):
                        f.mux(packet)
                for packet in stream.encode():
                    f.mux(packet)
            out=prepare(source,.5,.8,lambda _:None)
            self.assertEqual(out[4:8],b'ftyp')
            with av.open(str(source.with_suffix('.preview.mp4'))) as f:
                frames=list(f.decode(video=0))
                self.assertEqual(len(frames),8)
                self.assertAlmostEqual(frames[0].time,0)
                self.assertAlmostEqual(frames[-1].time,.7,places=3)
                self.assertAlmostEqual(frames[0].to_ndarray(format='rgb24').mean(),50,delta=6)
