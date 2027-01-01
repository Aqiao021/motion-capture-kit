"""Score an unmarked single-sword video against projected rig coordinates."""
import sys
from pathlib import Path
import json
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from capture import frames
from unmarked import observe,resolve


def benchmark(folder):
    rows = json.loads((folder/'projection.json').read_text())
    times,obs = [],[]
    for i,(t,image) in enumerate(frames(folder/'study.mp4')):
        if i>=len(rows) or image.shape[:2]!=(426,960):
            raise ValueError('Expected a synchronized 960 x 426 master')
        points = np.full((2,33,2),np.nan)
        for j,name in enumerate('AB'):
            points[j,[11,12,15,16,23,24]] = rows[i][name]
        times.append(t)
        obs.append(observe(image,dict(enumerate(points))))
    if len(rows)!=len(times) or len(times)!=142:
        raise ValueError('Incomplete clinch take')
    _,segments,angle = resolve(times,obs,np.asarray(times))
    # Only the scoring stage accesses sword coordinates and event labels.
    axes = np.array([np.subtract(r['tip'],r['grip']) for r in rows])
    true = np.arctan2(-axes[:,1],axes[:,0])
    errors = np.degrees(np.arccos(np.clip(np.cos(angle-true),-1,1)))
    labels = ['2.LeftHand']*57+['1.RightHand+2.LeftHand']*25+['1.RightHand']*60
    predicted = [r['holder'] for r in segments for _ in range(r['start'],r['end']+1)]
    match = np.equal(labels,predicted)
    ok = errors<=5
    report = dict(frames=len(times),known_body_points=True,markers=False,angle_threshold_deg=5,
                  correct_direction=int(ok.sum()),correct_grip=int(match.sum()),
                  both_correct=int((match&ok).sum()),unassigned=predicted.count(None),
                  failed_frames=(np.flatnonzero(~(match&ok))+1).tolist(),segments=segments,
                  errors_deg=[round(float(e),3) if np.isfinite(e) else None for e in errors])
    (folder/'evaluation.json').write_text(json.dumps(report,indent=2))
    print({k:v for k,v in report.items() if k!='errors_deg'})


if __name__=='__main__':
    benchmark(Path(sys.argv[1]))
