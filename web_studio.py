"""Loopback-only motion workbench. The character stays in the browser."""
import hashlib
import json
import os
import tempfile
import threading
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from rigmap import match, REQUIRED
BODY = ['Hips','Spine','Chest','Neck','Head'] + [
    side+bone for side in ('Left','Right')
    for bone in ('Shoulder','Arm','ForeArm','Hand','UpLeg','Leg','Foot','ToeBase')]

WEB = Path(__file__).resolve().parent/'webstudio'
CACHE = WEB/'assets'
LIMIT = 128*1024**2
lock = threading.Lock()
progress = ''


DIGITS = [s+'Hand'+finger+str(j) for s in ('Left','Right')
          for finger in ('Thumb','Index','Middle','Ring','Pinky') for j in range(1,4)]


def motion(path, smooth=1, travel=False, fingers=False, combat=False):
    import numpy as np
    from scipy.spatial.transform import Rotation
    import capture
    from skeleton import RIG, write_bvh, forward
    global progress
    def update(msg):
        global progress
        progress = msg
    tracks,size,_,_ = capture.estimate(path,capture.HERE/'pose_landmarker_full.task',update,fingers=fingers,max_seconds=60)
    times,world,xy,hands = tracks[0]
    pos,angles,report = capture.convert(times,world,xy,30,smooth,not travel,foot_lock=True,combat=combat)
    rig = RIG
    if fingers:
        from fingers import attach, EXTENDED
        detail,counts = attach(times,hands,angles,30,combat=combat)
        report['hand_frames'] = counts
        if max(counts.values())>=2:
            rig,angles = EXTENDED,detail
    rotations, locals_ = {}, {}
    for i,(name,(parent,*_)) in enumerate(rig.items()):
        local = Rotation.from_euler('ZXY',angles[:,i],degrees=True)
        locals_[name] = local
        rotations[name] = rotations[parent]*local if parent else local
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'track.bvh'
        write_bvh(path,pos,angles,30,rig)
        bvh = path.read_text()
    joints = forward(pos,locals_)
    floor = np.minimum(joints["LeftToeBase"][:,1],joints["RightToeBase"][:,1])
    points = xy/np.array(size)
    # Do not steer the solved skeleton back towards discarded detections.
    for joint, frames in report.get('rejected_spikes',{}).items():
        points[np.asarray(frames)-1,int(joint)] = np.nan
    for key, frames in report.get('corrected_crossings',{}).items():
        start = 15 if key=='腕' else 27
        points[np.asarray(frames)-1,start:start+(8 if start==15 else 6)] = np.nan
    return dict(floor=floor.round(5).tolist(),report=report,root=pos.round(6).tolist(),times=times.tolist(),bvh=bvh,
                points=np.where(np.isfinite(points),points,-1).round(5).tolist(),
                turns={k:r.as_quat().round(7).tolist() for k,r in rotations.items()})


def mapping(names, partial=False):
    if not isinstance(names,list) or len(names)>2048 or any(not isinstance(n,str) for n in names):
        raise ValueError('无效骨架')
    bones = match(BODY+DIGITS,names)
    missing = REQUIRED-set(bones)
    if missing and not partial:
        raise ValueError('未匹配骨骼 · '+', '.join(sorted(missing)))
    return dict(bones=bones,required=sorted(REQUIRED),body=BODY) if partial else bones


def encode(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


class Handler(BaseHTTPRequestHandler):
    def send(self,data,mime='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get('Host')==self.server.address

    def do_GET(self):
        if not self.local():
            return self.send_error(403)
        url = urlsplit(self.path).path
        if url=='/progress':
            return self.send(encode(progress))
        if url=='/config':
            return self.send(encode(dict(preview=self.server.preview,hero=(CACHE/'hero.glb').exists(),demo=(CACHE/'sample.json').exists())))
        name = 'index.html' if url=='/' else url[1:]
        if name not in ('arena.html','arena.js','combat.mjs','techniques.mjs','replay.mjs','view-camera.mjs','assets/replay.json','fighter.js','assets/rival.glb','index.html','app.js','projection.js','fit.js','drape.js','style.css','assets/Wuxia.html','assets/Wuxia.zip','assets/sample.json','assets/sample.mp4','assets/hero.glb') and not (
                name.startswith('assets/three/') and name.endswith('.js') and all(
                    part.isidentifier() for part in name[:-3].replace('.','/').split('/'))):
            return self.send_error(404)
        path = WEB/name
        if not path.is_file() or not path.resolve().is_relative_to(WEB):
            return self.send_error(404)
        mime = {'.mjs':'text/javascript','.zip':'application/zip','.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css',
                '.json':'application/json','.glb':'model/gltf-binary','.mp4':'video/mp4'}
        return self.send(path.read_bytes(),mime[path.suffix])

    def do_POST(self):
        global progress
        if not self.local() or self.headers.get('Origin')!='http://'+self.server.address or self.headers.get('X-Studio')!='1':
            return self.send_error(403)
        try:
            self.connection.settimeout(90)
            size = int(self.headers.get('Content-Length','0'))
            url = urlsplit(self.path)
            if url.path=='/map' and 0<size<128000:
                return self.send(encode(mapping(json.loads(self.rfile.read(size)),url.query=='partial')))
            if url.path not in ('/capture','/prepare') or not 0<size<=(4*LIMIT if url.path=='/prepare' else LIMIT):
                raise ValueError('源视频最大 512 MB，转换后单段最大 128 MB')
            if self.server.preview:
                raise ValueError('请使用 WebStudio.cmd 启动完整动捕')
            if not lock.acquire(False):
                raise ValueError('已有动捕任务正在运行')
            try:
                progress = '准备姿态模型…'
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp)/'input.mp4'
                    with path.open('wb') as out:
                        while size:
                            block = self.rfile.read(min(size,1024**2))
                            if not block:
                                raise ValueError('视频传输中断')
                            out.write(block)
                            size -= len(block)
                    opts = parse_qs(url.query)
                    if url.path=='/prepare':
                        from video_clip import prepare
                        def update(msg):
                            global progress
                            progress=msg
                        data=prepare(path,float(opts['start'][0]),float(opts['seconds'][0]),update)
                    else:
                        header = path_header(path)
                        if header[4:8]!=b'ftyp' and not header.startswith(b'\x1aE\xdf\xa3'):
                            raise ValueError('请使用视频选段转换后再提取')
                        data=encode(motion(path,int(opts.get('smooth',['1'])[0]),opts.get('travel')==['1'],
                                           opts.get('fingers')==['1'],opts.get('combat')==['1']))
            finally:
                progress = ''
                lock.release()
            self.send(data,"video/mp4" if url.path=="/prepare" else "application/json")
        except (BrokenPipeError,ConnectionResetError):
            pass
        except Exception as exc:
            self.send(encode(str(exc)[:320]),status=400)


def path_header(path):
    with path.open('rb') as f:
        return f.read(16)


def sample():
    from check_video import URL
    CACHE.mkdir(exist_ok=True)
    video = CACHE/'sample.mp4'
    if not video.exists():
        with urllib.request.urlopen(URL,timeout=60) as response:
            video.write_bytes(response.read(600000))
    if hashlib.sha256(video.read_bytes()).hexdigest()!='ea9151e447b301985d5d65666551ef863b369a2e0f3a71ddd58abef2e722f96a':
        video.unlink()
        raise ValueError('示例视频校验失败')
    dest = CACHE/'sample.json'
    if not dest.exists():
        dest.write_bytes(encode(motion(video)))


if __name__=='__main__':
    import sys
    if '--sample' in sys.argv:
        sample()
    else:
        if not '--preview' in sys.argv:
            from wuxia import build
            build(CACHE)
            from replay_data import build as build_replay
            build_replay(CACHE)
        with ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('STUDIO_PORT',0))),Handler) as server:
            server.preview = '--preview' in sys.argv
            server.address = '127.0.0.1:'+str(server.server_port)
            url = 'http://'+server.address
            print(url,flush=True)
            if '--no-open' not in sys.argv:
                webbrowser.open(url)
            server.serve_forever()
