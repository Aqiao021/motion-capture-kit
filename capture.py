"""Single-person video -> editable BVH. No source media leaves this machine."""
import argparse
from contextlib import ExitStack
from io import BytesIO
from datetime import datetime
import json
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile
import urllib.request
import zipfile

import av
import numpy as np

from skeleton import CORE, RIG, solve, write_bvh
from fingers import associate, attach, EXTENDED

HERE = Path(__file__).resolve().parent
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             "pose_landmarker_full/float16/1/pose_landmarker_full.task")
HAND_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
            "hand_landmarker/float16/1/hand_landmarker.task")


def verify_model(data):
    # MediaPipe bundles may include alignment padding before the first ZIP entry.
    try:
        with zipfile.ZipFile(BytesIO(data)) as bundle:
            models = {n for n in bundle.namelist() if n.endswith(".tflite")}
            if len(models)>=2 and sum(i.file_size for i in bundle.infolist())<32_000_000:
                if bundle.testzip() is None:
                    return data
    except zipfile.BadZipFile:
        pass
    raise ValueError("模型下载不完整，请按说明手动放置模型")


def model_bytes(path):
    if path.is_file():
        return verify_model(path.read_bytes())
    urls = {HERE/"pose_landmarker_full.task":MODEL_URL,HERE/"hand_landmarker.task":HAND_URL}
    if path not in urls:
        raise FileNotFoundError(path)
    print("正在下载 Google",path.name,flush=True)
    with urllib.request.urlopen(urls[path],timeout=60) as response:
        data = response.read(16_000_001)
    verify_model(data)
    with NamedTemporaryFile(dir=HERE,delete=False) as tmp:
        tmp.write(data)
    Path(tmp.name).replace(path)
    return data


def frames(path,limit=960):
    with av.open(str(path),options={"protocol_whitelist":"file"}) as video:
        if not video.streams.video:
            raise ValueError("没有可解码的视频流")
        stream = video.streams.video[0]
        rate = float(stream.average_rate or 30)
        prev = None
        for frame in video.decode(stream):
            t = frame.time
            if t is None or (prev is not None and t <= prev):
                t = 0.0 if prev is None else prev+1/rate
            if prev is None:
                origin = t
            prev = t
            scale = min(1,limit/max(frame.width,frame.height))
            small = frame.reformat(width=max(1,round(frame.width*scale)),
                                   height=max(1,round(frame.height*scale)),format="rgb24")
            rgb = np.rot90(small.to_ndarray(),round(frame.rotation/90))
            yield t-origin,np.ascontiguousarray(rgb)


def hand_detector(mp):
    vision = mp.tasks.vision
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model_bytes(HERE/"hand_landmarker.task")),
        running_mode=vision.RunningMode.VIDEO,num_hands=2))


def estimate(video,model,progress,fingers=False,combat=False):
    import mediapipe as mp
    vision = mp.tasks.vision
    options = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model_bytes(model)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    times, points, pixels = [], [], []
    last_ms = -1
    hands = []
    with ExitStack() as stack:
        detector = stack.enter_context(vision.PoseLandmarker.create_from_options(options))
        tracker = stack.enter_context(hand_detector(mp)) if fingers else None
        for i,(time,rgb) in enumerate(frames(video,1440 if fingers or combat else 960)):
            last_ms = max(last_ms+1,round(time*1000))
            frame = mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            result = detector.detect_for_video(frame,last_ms)
            world = np.full((33,3),np.nan)
            xy = np.full((33,2),np.nan)
            if result.pose_world_landmarks and result.pose_landmarks:
                for j,(w,k) in enumerate(zip(result.pose_world_landmarks[0],result.pose_landmarks[0])):
                    confidence = min(a for a in [k.visibility,k.presence,1] if a is not None)
                    if confidence >= (.4 if j in CORE else .20):
                        world[j] = [w.x,w.y,w.z]
                        xy[j] = [k.x*rgb.shape[1],k.y*rgb.shape[0]]
            if tracker:
                hands.append(associate(tracker.detect_for_video(frame,last_ms),xy,rgb.shape[1],rgb.shape[0]))
            times.append(time)
            points.append(world)
            pixels.append(xy)
            if i%10==0:
                progress(f"已识别至 {time:.1f} 秒 · 第 {i+1} 帧")
    if len(times)<2:
        raise ValueError("视频过短或无法读取")
    return np.array(times), np.array(points), np.array(pixels), np.array(hands)


def convert(times, world, pixels, fps, smooth, in_place, **options):
    # Estimate a fixed orthographic scale from visible torso spans. Never infer
    # root depth from MediaPipe world points (their origin moves with the hips).
    hip = pixels[:,23:25,:2].mean(axis=1)
    delta = pixels[:,11:13,:2].mean(axis=1)-hip
    span = np.linalg.norm(delta,axis=1)
    torso = world[:,11:13].mean(axis=1)-world[:,23:25].mean(axis=1)
    xy = np.linalg.norm(torso[:,:2],axis=1)
    length = np.linalg.norm(torso,axis=1)
    valid = (span>2) & (length>.1) & (xy>.08)
    if valid.sum()<2:
        raise ValueError("未识别到稳定的人体，请确认全身可见")
    scale = np.median(.49*xy[valid]/length[valid]/span[valid])
    root = hip*[scale,-scale]
    return solve(times, world*[1,-1,-1], root, fps, smooth, in_place,**options)


def extract(video, output, fps=30, smooth=1, travel=False, blender=None,
            model=HERE/"pose_landmarker_full.task", progress=print, *,
            foot_lock=True, combat=False, fingers=False, target=None):
    if target and (not blender or not Path(target).is_file() or Path(target).suffix.lower() not in (".glb",".fbx")):
        raise ValueError("重定向需要 Blender 和已绑定的 GLB 或 FBX 文件")
    video = Path(video).resolve(strict=True)
    if video.suffix.lower() not in {".mp4",".mov",".m4v",".mkv",".avi",".webm"}:
        raise ValueError("请选择 MP4、MOV、M4V、MKV、AVI 或 WebM")
    progress("准备模型，首次运行需要联网下载")
    raw = estimate(video,model,progress,fingers,combat)
    pos,angles,report = convert(*raw[:3],fps,smooth,not travel,combat=combat,foot_lock=foot_lock)
    rig = RIG
    if fingers:
        detailed,counts = attach(raw[0],raw[3],angles,fps)
        report["hand_frames"] = counts
        if max(counts.values())>=2:
            rig,angles = EXTENDED,detailed
    report["bones"] = len(rig)
    folder = Path(output).resolve()/datetime.now().strftime("take-%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    bvh = folder/"motion.bvh"
    write_bvh(bvh,pos,angles,fps,rig)
    (folder/"quality.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    np.savez_compressed(folder/"landmarks.npz",time=raw[0],world=raw[1],pixels=raw[2],hands=raw[3])
    if blender:
        progress("正在生成 Blender 工程和 FBX")
        try:
            extra = [str(Path(target).resolve())] if target else []
            subprocess.run([str(blender),"--background","--factory-startup","--disable-autoexec","--python-exit-code","1",
                            "--python",str(HERE/"blender_export.py"),"--",str(bvh),str(fps),*extra],check=True)
        except (OSError,subprocess.CalledProcessError) as error:
            raise RuntimeError(f"Blender 导出或角色匹配失败，请检查骨架及 mapping.json。已保留 {bvh}") from error
    progress(f"输出 {len(pos)} 帧，躯干补帧 {len(report['lost_frames'])} 帧。{folder}")
    return folder, report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--output",type=Path,default=HERE/"output")
    parser.add_argument("--model",type=Path,default=HERE/"pose_landmarker_full.task")
    parser.add_argument("--fps",type=int,default=30)
    parser.add_argument("--smooth",type=float,default=1)
    parser.add_argument("--travel",action="store_true",help="保留估算横向位移")
    parser.add_argument("--blender",type=Path,help="Blender 可执行文件路径")
    parser.add_argument("--target",type=Path,help="目标角色 .glb 或 .fbx")
    parser.add_argument("--fingers",action="store_true",help="跟踪手指")
    parser.add_argument("--combat",action="store_true",help="快速挥击自适应平滑")
    parser.add_argument("--no-foot-lock",dest="foot_lock",action="store_false")
    extract(**vars(parser.parse_args()))
