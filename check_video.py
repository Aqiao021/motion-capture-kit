"""Opt-in integration check on the TensorFlow.js BlazePose squat test clip."""
import hashlib
import json
import tempfile
import urllib.request
from pathlib import Path

import numpy as np

from capture import extract,hand_detector
from fingers import associate,attach
from studio import preview

URL = ("https://raw.githubusercontent.com/tensorflow/tfjs-models/"
       "c731b9ebbd6f4c9e8bf99b0df76bbdbf9c25b07f/pose-detection/test_data/pose_squats.mp4")


def check():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"squats.mp4"
        with urllib.request.urlopen(URL,timeout=45) as response:
            data = response.read(600000)
        assert hashlib.sha256(data).hexdigest() == (
            "ea9151e447b301985d5d65666551ef863b369a2e0f3a71ddd58abef2e722f96a")
        path.write_bytes(data)
        folder,report = extract(path,tmp)
        bvh = folder/"motion.bvh"
        rows = np.loadtxt(bvh.read_text().split("Frame Time: ")[1].splitlines()[1:])
        game = json.loads((folder/"game.json").read_text(encoding="utf8"))
        assert game["frames"]==390 and game["fps"]==30
        assert game["contacts"]==report["contacts"]
        assert report["input_frames"] == 65 and rows.shape == (390,66)
        assert np.isfinite(rows).all() and np.ptp(rows[:,1]) > .1
        assert np.max(np.ptp(rows[:,3:],axis=0)) > 20
        joints = preview(bvh)
        assert len(joints) == 21 and joints["Hips"].shape == (390,3)
        assert np.allclose(joints["Hips"],rows[:,:3])
        print("PASS: video -> MediaPipe -> BVH",report["input_frames"],report["frames"],
              "hip range (m)",round(float(np.ptp(rows[:,1])),3),
              "lost frames",report["lost_frames"])
        folder,quick = extract(path,tmp,fps=60,fingers=True,combat=True)
        assert quick["frames"]==780 and quick["combat"] and quick["foot_lock"]
        assert len(preview(folder/"motion.bvh"))==quick["bones"]
        assert quick["contacts"] and sum(c["after_mm"] for c in quick["contacts"]) < sum(
            c["before_mm"] for c in quick["contacts"])
        print("PASS: combined",quick["bones"],quick["hand_frames"],quick["contacts"])
        check_pair(path,tmp)


def check_pair(path,tmp):
    import av
    from capture import frames
    pair = Path(tmp)/"duet.mp4"
    with av.open(str(pair),"w") as dst:
        stream = dst.add_stream("mpeg4",rate=5)
        stream.width,stream.height = 1080,960
        stream.pix_fmt = "yuv420p"
        for i,(_,rgb) in enumerate(frames(path)):
            if i>=15:
                break
            joined = np.concatenate([rgb,rgb[:,::-1]],axis=1)
            for packet in stream.encode(av.VideoFrame.from_ndarray(joined,format="rgb24")):
                dst.mux(packet)
        for packet in stream.encode():
            dst.mux(packet)
    folder,report = extract(pair,tmp,duo=True,hfov=65)
    other = folder/"actor-2"
    assert len(preview(other/"motion.bvh")["Hips"]) == report["frames"]
    right = json.loads((other/"quality.json").read_text())
    assert right["camera_origin"][0]>report["camera_origin"][0]
    assert preview(other/"motion.bvh")["Hips"][0,0] > .4
    print("PASS: paired fixture",report["frames"],report["camera"],right["camera"])


def check_hand():
    import mediapipe as mp
    # An isolated hand checks the real detector without requiring a body.
    with tempfile.TemporaryDirectory() as tmp,hand_detector(mp) as tracker:
        image = Path(tmp)/"thumb.jpg"
        with urllib.request.urlopen("https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg",timeout=45) as f:
            image.write_bytes(f.read(2000000))
        frame = mp.Image.create_from_file(str(image))
        samples = []
        for ms in [0,33,67]:
            result = tracker.detect_for_video(frame,ms)
            assert result.hand_landmarks
            wrist = result.hand_landmarks[0][0]
            xy = np.full((33,2),np.nan)
            xy[15] = [wrist.x*frame.width,wrist.y*frame.height]
            samples.append(associate(result,xy,frame.width,frame.height))
        angles,counts = attach(np.arange(3)/30,np.array(samples),np.zeros((3,21,3)),30)
        assert counts["Left"]==3 and angles.shape==(3,51,3)
        assert np.isfinite(angles).all() and np.max(abs(angles[:,9:24]))>10
        print("PASS: hand detector and finger chains",counts)


if __name__ == "__main__":
    check()
    check_hand()
