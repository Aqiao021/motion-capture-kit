"""Render diagnostic markers into a video, then re-detect using the capture path."""
import sys
import json
from pathlib import Path
import av
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import frames
from tracking import markers, exchange_track

folder = Path(sys.argv[-1])
rows = json.loads((folder/'projection.json').read_text())
clip = folder/'marked.mkv'
a,b = np.full((2,len(rows),33,2),np.nan)
with av.open(str(clip),'w') as video:
    stream = video.add_stream('ffv1',rate=30)
    stream.width,stream.height,stream.pix_fmt = 960,426,'yuv420p'
    for i,row in enumerate(rows):
        with av.open(str(folder/'frames'/('%04d.jpg'%(i+1)))) as src:
            image = next(src.decode(video=0)).reformat(width=960,height=426,format='rgb24').to_ndarray()
        for p,k in [(a,'A'),(b,'B')]:
            p[i,[11,12,15,16,23,24]] = row[k]
        for k,c in [('grip',[0,255,255]),('tip',[255,0,255])]:
            x,y = np.rint(row[k]).astype(int)
            if 6<=x<954 and 6<=y<420:
                image[y-6:y+6,x-6:x+6] = c
        for packet in stream.encode(av.VideoFrame.from_ndarray(image,format='rgb24')):
            video.mux(packet)
    for packet in stream.encode():
        video.mux(packet)
t,marks = zip(*[(t,markers(rgb)) for t,rgb in frames(clip)])
tracks,runs = exchange_track(t,marks,[a,b],np.arange(len(rows))/30)
truth = ['2.LeftHand']*89+[None]*19+['1.LeftHand']*34
pred = [v['holder'] for v in runs for _ in range(v['start'],v['end']+1)]
stats = dict(frames=len(rows),known_wrists=True,segments=runs,
             correct_held=sum(x==y and x is not None for x,y in zip(truth,pred)),
             wrong_held=sum(x!=y and y is not None for x,y in zip(truth,pred)),
             airborne_clear=pred[89:108].count(None))
print(stats)
(folder/'benchmark.json').write_text(json.dumps(stats,indent=2))
