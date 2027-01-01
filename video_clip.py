"""Decode a local movie segment for the browser, preserving presentation time."""
from fractions import Fraction
import math
from pathlib import Path


def prepare(path, start, seconds, progress):
    import av
    import numpy as np
    if not (0 <= start <= 86400 and .1 <= seconds <= 60):
        raise ValueError('请设置有效的起点和 0.1–60 秒的时长')
    dest=Path(path).with_suffix('.preview.mp4')
    # Explicit local file object avoids treating uploaded data as a URL.
    opts={'protocol_whitelist':'file','enable_drefs':'0'}
    with open(path,'rb') as f, av.open(f, options=opts) as src:
        if not src.streams.video or not set(src.format.name.split(',')) & {
                'avi','mov','mp4','matroska','webm','flv','asf','mpeg','mpegts','gif','m4v','h264','hevc'}:
            raise ValueError('无法读取此视频封装，请换用普通视频文件')
        stream=src.streams.video[0]
        origin=float((stream.start_time or 0)*stream.time_base)
        rate=float(stream.average_rate or 30)
        if not math.isfinite(rate) or rate<=0:
            rate=30
        if start:
            try:
                src.seek(int((origin+start)/stream.time_base),stream=stream)
            except av.error.FFmpegError:
                src.seek(0)
        with av.open(str(dest),'w') as out:
            target=out.add_stream('libx264',rate=Fraction(min(60,rate)).limit_denominator(1001))
            target.time_base=target.codec_context.time_base=Fraction(1,90000)
            target.options={'preset':'veryfast','crf':'18'}
            target.pix_fmt='yuv420p'
            first=None
            last=-1
            count=0
            for i,frame in enumerate(src.decode(stream)):
                t=frame.time-origin if frame.time is not None else i/rate
                if t<start-1e-6:
                    continue
                if t>=start+seconds-1e-6 or count>=3600:
                    break
                if t-last<1/60-1e-6:
                    continue
                if first is None:
                    first=t
                if not count%30:
                    progress(f'正在转换视频 · {t-start:.1f} 秒')
                scale=min(1,1280/max(frame.width,frame.height))
                rgb=frame.reformat(width=max(2,2*round(frame.width*scale/2)),
                                   height=max(2,2*round(frame.height*scale/2)),format='rgb24')
                pixels=np.ascontiguousarray(np.rot90(rgb.to_ndarray(),round(frame.rotation/90)))
                if not count:
                    target.height,target.width=pixels.shape[:2]
                image=av.VideoFrame.from_ndarray(pixels,format='rgb24')
                image.pts=round((t-first)*90000)
                image.time_base=Fraction(1,90000)
                for packet in target.encode(image):
                    out.mux(packet)
                count+=1
                last=t
            if count<2:
                raise ValueError('选段没有足够的视频帧，请调整起点或时长')
            for packet in target.encode():
                out.mux(packet)
    return dest.read_bytes()
