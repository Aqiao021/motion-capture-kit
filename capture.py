"""One or two person video -> editable BVH. No source media leaves this machine."""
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

from continuity import Weapon, recover
from tracking import Cast, torso, markers, perspective, prop_track, exchange_track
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


def hand_detector(mp,count=2):
    vision = mp.tasks.vision
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model_bytes(HERE/"hand_landmarker.task")),
        running_mode=vision.RunningMode.VIDEO,num_hands=count))


def estimate(video,model,progress,fingers=False,combat=False, duo=False, prop=False, blade=None, weapon=None, *, max_seconds=None):
    import mediapipe as mp
    vision = mp.tasks.vision
    options = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=model_bytes(model)),
        running_mode=vision.RunningMode.VIDEO, num_poses=2 if duo else 1)
    times, records, marks = [], [], []
    cast = Cast()
    last_ms = -1
    with ExitStack() as stack:
        detector = stack.enter_context(vision.PoseLandmarker.create_from_options(options))
        tracker = stack.enter_context(hand_detector(mp,4 if duo else 2)) if fingers else None
        for i,(time,rgb) in enumerate(frames(video,1440 if fingers or combat else 960)):
            if max_seconds is not None and (time>=max_seconds or i>=max_seconds*120):
                raise ValueError("请使用 60 秒以内且不超过 120 fps 的视频")
            last_ms = max(last_ms+1,round(time*1000))
            frame = mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            result = detector.detect_for_video(frame,last_ms)
            detections = []
            for coords,landmarks in zip(result.pose_world_landmarks,result.pose_landmarks):
                world = np.full((33,3),np.nan)
                xy = np.full((33,2),np.nan)
                for j,(w,k) in enumerate(zip(coords,landmarks)):
                    confidence = min(a for a in [k.visibility,k.presence,1] if a is not None)
                    if confidence >= (.4 if j in CORE else .20):
                        world[j] = [w.x,w.y,w.z]
                        xy[j] = [k.x*rgb.shape[1],k.y*rgb.shape[0]]
                if np.isfinite(xy[CORE]).all():
                    detections.append((world,xy))
            chosen = cast.assign(time,[torso(xy,rgb) for _,xy in detections],i+1) if duo else (
                {0:0} if detections else {})
            times.append(time)
            size = (rgb.shape[1],rgb.shape[0])
            if prop:
                marks.append(markers(rgb))
            elif blade=="Auto":
                from unmarked import observe
                marks.append(observe(rgb,{k:detections[j][1] for k,j in chosen.items()}))
            elif blade:
                from blade import straight_prop
                mark = np.full((2,2),np.nan)
                if 0 in chosen:
                    xy = detections[chosen[0]][1]
                    mark = straight_prop(rgb,xy[15+int(blade=="Right")],torso(xy,rgb)[1])
                marks.append(mark)
            if weapon is not None and marks:
                weapon.push(time,rgb,marks[-1],blade=="Auto")
            results = tracker.detect_for_video(frame,last_ms) if tracker else None
            record = {}
            if tracker and duo and chosen:
                from fingers import assign_cast
                assignments = assign_cast(results,{k:detections[j][1] for k,j in chosen.items()},*size)

            for actor,j in chosen.items():
                world,xy = detections[j]
                hand = associate(results,xy,*size) if tracker and not duo else np.empty(0)
                if tracker and duo:
                    hand = assignments[actor]
                record[actor] = (world,xy,hand)
            records.append(record)
            if i%10==0:
                progress(f"已识别至 {time:.1f} 秒 · 第 {i+1} 帧")
    if len(times)<2:
        raise ValueError("视频过短或无法读取")
    tracks = []
    for actor in range(2 if duo else 1):
        missing = (np.full((33,3),np.nan),np.full((33,2),np.nan),
                   np.full((2,21,3),np.nan) if fingers else np.empty(0))
        tracks.append((np.array(times),*(np.array(x) for x in zip(*(r.get(actor,missing) for r in records)))))
    return tracks,size,marks,cast.uncertain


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
            foot_lock=True, combat=False, fingers=False, target=None,
            duo=False, hfov=None, prop=False, complete=False, planted=False, finger_skin=False, bone_overrides=None, blade=None, drape=False, fabric="auto", dynamic=False):
    from fabric import FABRICS
    if dynamic and (not target or drape):
        raise ValueError("动态衣发需要目标角色，不能与深蹲衣摆同时使用")
    if fabric!="auto":
        if fabric not in FABRICS or not (drape or dynamic):
            raise ValueError("布料预设需要启用深蹲衣摆或动态衣发")
    if drape:
        if not target or not foot_lock or blade or prop or combat:
            raise ValueError("深蹲衣摆仅用于已适配的空手角色，请开启防滑并关闭道具和打斗")
        planted = True
    if blade=="Auto" and not duo:
        raise ValueError("自动换手需同时开启双人模式")
    if blade and (prop or blade not in ("Left","Right","Auto")):
        raise ValueError("无标直杆请选择左手或右手，且不要同时启用双色道具")
    if finger_skin:
        complete = fingers = True
    if planted and (not target or not foot_lock):
        raise ValueError("双脚定桩需要目标角色并开启脚底防滑")
    if complete and not target:
        raise ValueError("补辅助骨需要指定目标角色")
    if target and (not blender or not Path(target).is_file() or Path(target).suffix.lower() not in (".glb",".fbx")):
        raise ValueError("重定向需要 Blender 和已绑定的 GLB 或 FBX 文件")
    video = Path(video).resolve(strict=True)
    if video.suffix.lower() not in {".mp4",".mov",".m4v",".mkv",".avi",".webm"}:
        raise ValueError("请选择 MP4、MOV、M4V、MKV、AVI 或 WebM")
    progress("准备模型，首次运行需要联网下载")
    weapon = Weapon() if prop or blade else None
    tracks,size,marks,uncertain = estimate(video,model,progress,fingers,combat,duo,prop,blade,weapon)
    prepared = []
    for i,raw in enumerate(tracks):
        observed = int(np.isfinite(raw[1][:,CORE]).all(axis=(1,2)).sum())
        count = len(raw[0])
        progress(f"人物 {i+1} 原始有效躯干帧 {observed}/{count} ({100*observed/count:.1f}%)，未计入插值和遮挡恢复")
        world,pixels,restored = recover(raw,uncertain) if duo else (raw[1],raw[2],[])
        try:
            if hfov is not None:
                root,diagnostics = perspective(world,pixels,size,hfov)
                pos,angles,report = solve(raw[0],world*[1,-1,-1],root,fps,smooth,False,
                                          combat=combat,foot_lock=foot_lock)
                report["camera"] = diagnostics
                report["camera_origin"] = root[np.isfinite(root).all(1)][0].tolist()
            else:
                pos,angles,report = convert(raw[0],world,pixels,fps,smooth,not travel,combat=combat,foot_lock=foot_lock)
        except ValueError as error:
            raise ValueError(f"人物 {i+1} 跟踪失败，请裁剪到全员在场的片段。{error}") from error
        report["observed_torso"] = {"frames": observed, "total": count}
        report["recovered_frames"] = restored
        report["lost_frames"] = sorted(set(report["lost_frames"]).union(restored))
        report["identity_uncertain"] = uncertain
        report["actor"] = i+1
        report["image_size"] = size
        if bone_overrides:
            report["bone_overrides"] = bone_overrides
        # Source observations only, before interpolation or IK.
        extremities = {"左腕":15,"右腕":16,"左踝":27,"右踝":28}
        report["occluded"] = {label:(np.flatnonzero(~np.isfinite(raw[2][:,j]).all(1))+1).tolist()
                              for label,j in extremities.items()}
        report["finger_skin"] = bool(finger_skin)
        report["planted"] = bool(planted)
        report["drape"] = bool(drape)
        report["dynamic"] = bool(dynamic)
        report["fabric"] = fabric
        report["complete_rig"] = bool(complete)
        if (prop and not duo) or (blade in ("Left","Right") and i==0):
            report["prop"] = prop_track(raw[0],marks,raw[2],np.arange(len(pos))/fps,blade)
            report["prop"]["mode"] = "straight" if blade else "markers"
        prepared.append((raw,pos,angles,report))
    if duo and hfov is not None:
        offset = np.subtract(prepared[1][3]["camera_origin"],prepared[0][3]["camera_origin"])
        offset[1] = 0
        prepared[1][1][:] += offset
        prepared[1][3]["stage_offset"] = offset.tolist()
    if duo and (prop or blade=="Auto"):
        if len(prepared[0][1])!=len(prepared[1][1]):
            raise ValueError("双人动画时间轴不一致")
        grid = np.arange(len(prepared[0][1]))/fps
        if blade=="Auto":
            from unmarked import resolve
            props,segments,_ = resolve(tracks[0][0],marks,grid,uncertain)
        else:
            props,segments = exchange_track(tracks[0][0],marks,[r[2] for r in tracks],grid,uncertain)
        for v,p in zip(prepared,props):
            v[3]['prop'] = p
            v[3]['ownership'] = segments
    folder = Path(output).resolve()/datetime.now().strftime("take-%Y%m%d-%H%M%S-%f")
    if weapon is not None:
        folder.mkdir(parents=True)
        (folder/"weapon.json").write_text(json.dumps(dict(image_size=size,frames=weapon.rows),
                                            allow_nan=False),encoding="utf8")
    for i,values in enumerate(prepared):
        dest = folder if not i else folder/"actor-2"
        export_take(dest,*values,fps,fingers,blender,target,progress)
    return folder,prepared[0][3]


def export_take(folder,raw,pos,angles,report,fps,fingers,blender,target,progress):
    rig = RIG
    if fingers:
        detailed,counts = attach(raw[0],raw[3],angles,fps,combat=report.get("combat",False))
        report["hand_frames"] = counts
        if max(counts.values())>=2:
            rig,angles = EXTENDED,detailed
    report["bones"] = len(rig)
    folder.mkdir(parents=True,exist_ok=True)
    bvh = folder/"motion.bvh"
    write_bvh(bvh,pos,angles,fps,rig)
    game = dict(fps=fps,frames=len(pos),duration_to_last_key_s=(len(pos)-1)/fps,
                events=report["speed_events"],contacts=report["contacts"])
    if "ownership" in report:
        game["ownership"] = report["ownership"]
    (folder/"game.json").write_text(json.dumps(game,indent=2),encoding="utf8")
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
    if target:
        check = json.loads((folder/"game.json").read_text(encoding="utf8"))["clothing"]
        report["clothing"] = check
        (folder/"quality.json").write_text(json.dumps(report,indent=2),encoding="utf8")
        progress({"review":f"衣物待复核 {len(check['review_frames'])} 帧，见 intersections.json",
                  "clear":"已检查的衣物组合未检出相交",
                  "unverified":"该角色没有衣物检测配置，请手动复核"}[check["status"]])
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
    parser.add_argument("--duo",action="store_true",help="双人分别输出")
    parser.add_argument("--hfov",type=float,help="固定机位水平视场角，单位度")
    parser.add_argument("--blade",choices=["Left","Right","Auto"],help="Left/Right 指定第一人的手，Auto 配合 --duo 检测单把直剑换手")
    parser.add_argument("--prop",action="store_true",help="追踪青色握柄和洋红尖端")
    parser.add_argument("--complete",action="store_true",help="为角色补充缺失的辅助骨")
    parser.add_argument("--dynamic",action="store_true",help="动态衣发、转身惯性和双支撑重心修正，不强制定桩")
    parser.add_argument("--fabric",choices=["auto","silk","cotton","denim"],default="auto",help="衣物回摆预设")
    parser.add_argument("--drape",action="store_true",help="指定版型的空手深蹲衣物修正，含定桩及手臂避让")
    parser.add_argument("--planted",action="store_true",help="整个片段双脚都不移动，仅用于站桩和深蹲")
    parser.add_argument("--finger-skin",action="store_true",help="在目标副本中试配指骨蒙皮，自动启用补骨和手指追踪")
    extract(**vars(parser.parse_args()))
