"""Exercise the video decoder and tracker without downloading a pose model."""
import tempfile
import unittest
from pathlib import Path

import av
import numpy as np

from capture import frames
from tracking import markers, exchange_track
from checks import disarm


class ExchangeTests(unittest.TestCase):
    def test_marked_video_with_known_wrist_tracks(self):
        # A holds four frames, the prop moves freely, then B catches it.
        xs = [40]*4+[74,114,155]+[198]*5
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp)/'marked.mkv'
            with av.open(str(clip),'w') as video:
                stream = video.add_stream('ffv1',rate=30)
                stream.width,stream.height,stream.pix_fmt = 256,144,'yuv420p'
                for i,x in enumerate(xs):
                    rgb = np.zeros((144,256,3),np.uint8)
                    rgb[74:86,x-6:x+6] = [0,255,255]
                    if i!=9:
                        rgb[22:34,x+14:x+26] = [255,0,255]
                    for packet in stream.encode(av.VideoFrame.from_ndarray(rgb,format='rgb24')):
                        video.mux(packet)
                for packet in stream.encode():
                    video.mux(packet)
            t,marks = zip(*[(t,markers(rgb)) for t,rgb in frames(clip)])
        a,b = np.full((2,len(xs),33,2),np.nan)
        for p in (a,b):
            p[:,11:13] = [120,40]
            p[:,23:25] = [120,110]
        a[:,16] = [40,80]
        b[:,15] = [198,80]
        grid = np.arange(len(t))/30
        tracks,runs = exchange_track(t,marks,[a,b],grid)
        self.assertEqual([s['holder'] for s in runs],['1.RightHand',None,'2.LeftHand',None,'2.LeftHand'])
        self.assertEqual(tracks[0]['valid'],4)
        self.assertEqual(tracks[1]['valid'],4)
        self.assertIsNone(tracks[1]['frames'][9])
        self.assertTrue(all(x is None or y is None for x,y in zip(*(p['frames'] for p in tracks))))
        b[:,15] = a[:,16]
        self.assertEqual(exchange_track(t,marks,[a,b],grid)[1],[dict(start=1,end=12,holder=None)])

    def test_disarm(self):
        a,b = [disarm.motion(i) for i in range(2)]
        self.assertGreater(disarm.CATCH,disarm.RELEASE)
        for e in disarm.strike.impacts([a[2],b[2]],disarm.HITS):
            self.assertTrue(all(0<u<1 for u in e['fractions']))
        for q,opened,closed in [(a[1],105,111),(b[1],92,85)]:
            grip = q['LeftHandIndex2'].magnitude()
            self.assertGreater(grip[closed]-grip[opened],.65)
