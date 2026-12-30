"""Offline checks for a front-facing T pose, a moving wrist and tracking failure."""
import tempfile
from io import BytesIO
import zipfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from skeleton import BONES, solve, write_bvh


def samples(n=10):
    p = np.zeros((n, 33, 3))
    p[:, 0] = [0, .7, .1]
    for j, sign in enumerate([1, -1]):
        for i, x, y, z in [(7,.08,.7,0), (11,.2,.5,0), (13,.5,.5,0),
                           (15,.75,.5,0), (19,.84,.5,0), (23,.1,0,0),
                           (25,.1,-.45,0), (27,.1,-.9,0), (31,.1,-.96,.15)]:
            p[:, i+j] = [sign*x, y, z]
    p[:, [15,19], 1] += np.linspace(0,.3,n)[:, None]
    root = np.column_stack([np.linspace(0,.4,n), np.zeros(n)])
    return np.arange(n)/10, p, root


class TestMotion(unittest.TestCase):
    def test_padded_bundle(self):
        from capture import verify_model
        stream = BytesIO()
        stream.write(bytes(2))
        with zipfile.ZipFile(stream,"w") as archive:
            archive.writestr("detector.tflite",b"test")
            archive.writestr("landmarker.tflite",b"test")
        self.assertEqual(verify_model(stream.getvalue()),stream.getvalue())
        with self.assertRaises(ValueError):
            verify_model(stream.getvalue()[:20])

    def test_export(self):
        t, p, root = samples()
        pos, angles, report = solve(t, p, root, 30, 0, False)
        self.assertEqual(len(pos), 30)
        self.assertAlmostEqual(pos[-1,0], .4)
        rot = Rotation.from_euler("ZXY", angles[-1, BONES.index("LeftForeArm")], degrees=True)
        self.assertTrue(np.allclose(rot.apply([1,0,0]), [.25, .3, 0]/np.linalg.norm([.25,.3,0])))
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)/"test.bvh"
            write_bvh(out, pos, angles, 30)
            lines = out.read_text().split("Frame Time: ")[1].splitlines()[1:]
            self.assertEqual(len(lines), 30)
            self.assertTrue(all(len(line.split()) == 3+3*len(BONES) for line in lines))

    def test_missing(self):
        t,p,root = samples()
        p[3:5] = np.nan
        root[3:5] = np.nan
        pos, angles, report = solve(t,p,root,24,1,True)
        self.assertEqual(report["lost_frames"], [4,5])
        self.assertTrue(np.isfinite(angles).all())
        self.assertTrue(np.all(pos[:,0] == 0))
        p[2:9] = np.nan
        with self.assertRaises(ValueError):
            solve(t,p,root,24,1,True)
        p[:] = np.nan
        with self.assertRaises(ValueError):
            solve(t,p,root,24,1,True)

    def test_timing_and_vertical(self):
        t,p,root = samples()
        t[4:] += .1
        root[4:,1] -= .25
        pos,_,_ = solve(t,p,root,30,0,True)
        self.assertEqual(len(pos),33)
        self.assertAlmostEqual(pos[-1,1]-pos[0,1], -.25)


if __name__ == "__main__":
    unittest.main()
