"""Experimental single rigid blade search around the four projected wrists."""
import numpy as np
from scipy.ndimage import map_coordinates

theta = np.radians(np.arange(0,360,2))
dirs = np.column_stack((np.cos(theta),np.sin(theta)))
normals = dirs[:,::-1]*[-1,1]
dist = np.arange(.16,2.33,.04)
cross = np.arange(-10,11)*.032
strip = dirs[:,None,None,:]*dist[None,:,None,None]+normals[:,None,None,:]*cross[None,None,:,None]


def locate(rgb,wrists,span):
    """Vote on narrow contrast ridges, then fit the strongest axis at subpixel offsets."""
    if not np.isfinite(span) or span<24:
        return None
    gray = (.299*rgb[:,:,0]+.587*rgb[:,:,1]+.114*rgb[:,:,2]).astype('f')
    best = None
    for wrist in wrists:
        if not np.isfinite(wrist).all():
            continue
        coords = strip*span+wrist
        lum = map_coordinates(gray,[coords[...,1],coords[...,0]],order=1,mode='nearest')
        mid = lum[:,:,3:-3]
        left,right = mid-lum[:,:,:-6],mid-lum[:,:,6:]
        contrast = np.where(left*right>0,np.sign(left)*np.minimum(abs(left),abs(right)),0)
        votes = np.clip(contrast/52,-1,1)
        scores = abs(votes.cumsum(1))-.40*np.arange(1,len(dist)+1)[None,:,None]
        scores[:,:14] = -1
        a,r,k = np.unravel_index(scores.argmax(),scores.shape)
        score = scores[a,r,k]
        if score<5 or (best and score<=best[0]):
            continue
        sign = np.sign(votes[a,:r+1,k].sum())
        hits = sign*votes[a,:r+1,k]>.3
        if hits.mean()<.56:
            continue
        weights = np.maximum(0,sign*contrast[a,:r+1])
        weights[:,abs(np.arange(len(weights[0]))-k)>2] = 0
        offsets = weights@cross[3:-3]/np.maximum(weights.sum(1),1e-5)
        slope,bias = np.polyfit(dist[:r+1][hits],offsets[hits],1)
        axis = dirs[a]+slope*normals[a]
        axis /= np.linalg.norm(axis)
        tip = wrist+span*(bias*normals[a]+dist[r]*axis)
        best = (float(score),tip,axis)
    return best


def observe(rgb,poses):
    wrists = np.full((4,2),np.nan)
    spans = []
    for i,p in poses.items():
        wrists[2*i:2*i+2] = p[15:17]
        length = np.linalg.norm(p[11:13].mean(0)-p[23:25].mean(0))
        if np.isfinite(length):
            spans.append(length)
    span = max(spans,default=0)
    return locate(rgb,wrists,span),wrists,span


def resolve(times,observations,grid,uncertain=()):
    """Offline association. No prop markers, frame-specific rules or reference poses."""
    t = np.asarray(times)-times[0]
    n = len(t)
    if len(observations)!=n or n<2 or np.any(np.diff(t)<=0):
        raise ValueError("需要逐帧同步且时间递增的观测数据")
    errors = np.full((n,4),np.inf)
    angle = np.full(n,np.nan)
    offsets = np.full((n,4),np.nan)
    tips = np.full((n,2),np.nan)
    lengths = np.full((n,4),np.nan)
    invalid = set(uncertain)
    for i,(det,w,s) in enumerate(observations):
        if det is None or i+1 in invalid:
            continue
        score,tip,u = det
        tips[i] = tip
        angle[i] = np.arctan2(-u[1],u[0])
        rel = (tip-w)/s
        offsets[i] = rel@np.array([-u[1],u[0]])
        lengths[i] = rel@u
    raw = angle.copy()
    # A line has two possible orientations. Resolve short runs of reversed
    # rays only between consistent, observed endpoint directions.
    for left in range(n-2):
        if not np.isfinite(raw[left]) or angle[left]!=raw[left]:
            continue
        for right in range(left+2,min(left+5,n)):
            if t[right]-t[left]>.12:
                break
            anchors = (raw[left],raw[right])
            mid = raw[left+1:right]
            if not (np.cos(anchors[0]-anchors[1])>.4 and
                    all(np.all(np.cos(mid-a)<-.6) for a in anchors)):
                continue
            for i in range(left+1,right):
                angle[i] = np.arctan2(-np.sin(raw[i]),-np.cos(raw[i]))
                w,s = observations[i][1:]
                u = np.array([np.cos(angle[i]),-np.sin(angle[i])])
                fraction = (t[i]-t[left])/(t[right]-t[left])
                estimate = tips[left]+fraction*(tips[right]-tips[left])
                # Keep the measured perpendicular offset. Only project the
                # longitudinal estimate back onto the detected line.
                tips[i] += u*np.dot(estimate-tips[i],u)
                lengths[i] = (tips[i]-w)@u/s
                offsets[i] *= -1
            break
    candidate = (abs(offsets)<.22)&(lengths>1.13)&(lengths<2.38)
    # A held wrist stays near the same signed blade offset through changes of direction.
    for i in range(n):
        around = np.arange(*np.searchsorted(t,[t[i]-.14,t[i]+.14]))
        for k in np.flatnonzero(candidate[i]):
            ok = around[candidate[around,k] & (abs(offsets[around,k]-offsets[i,k])<.068)
                        & (abs(lengths[around,k]-lengths[i,k])<.35)]
            if len(ok)>=min(4,len(around)) and len(ok)>=2:
                errors[i,k] = np.std(offsets[ok,k])+.25/len(ok)
    # A glint can extend a measured tip for one or two frames. Only bridge
    # the axial outlier if the wrist still sits on the same measured line.
    for k in range(4):
        known = np.flatnonzero(np.isfinite(errors[:,k]))
        for a,b in zip(known,known[1:]):
            if 1<b-a<=3 and t[b]-t[a]<=.12:
                gap = slice(a+1,b)
                if np.all(candidate[gap,k] & (abs(offsets[gap,k]-offsets[a,k])<.055)):
                    errors[gap,k] = errors[a,k]
    # Suppress fleeting passes of the free hand. Two sustained grips may coexist.
    held = np.isfinite(errors)
    for k in range(4):
        for run in np.split(np.flatnonzero(held[:,k]),np.where(np.diff(np.flatnonzero(held[:,k]))>1)[0]+1):
            if len(run)<3:
                held[run,k] = False
            elif run[0]>0:
                # Wait for the hand to settle against the handle after approach.
                lead = run[0]
                if abs(offsets[lead,k]-np.median(offsets[run[1:4],k]))>.04:
                    held[lead,k] = False
    # Within one actor a free hand can sweep across the grip. Require a clear
    # advantage in temporal consistency, otherwise leave the frame ambiguous.
    for k in (0,2):
        for i in np.flatnonzero(held[:,k]&held[:,k+1]):
            prior = held[max(i-4,0):i,k:k+2].sum(axis=0)
            if abs(int(prior[0])-int(prior[1]))>=3:
                held[i,k+int(np.argmin(prior))] = False
            elif abs(errors[i,k]-errors[i,k+1])>.015:
                held[i,k+int(errors[i,k+1]>errors[i,k])] = False
    # Two hands holding one rigid hilt should maintain a stable separation.
    # Reject the later arrival if the hands continue sliding past each other.
    for first in (0,1):
        for second in (2,3):
            pair = [first,second]
            shared = np.flatnonzero(held[:,first]&held[:,second])
            for run in np.split(shared,np.flatnonzero(np.diff(shared)>1)+1):
                if len(run)<3:
                    continue
                start = run[0]
                window = run[t[run]-t[start]<=.16]
                if len(window)<3:
                    continue
                span = np.median([observations[i][2] for i in window])
                gap = [np.linalg.norm(observations[i][1][first]-observations[i][1][second])
                       for i in window]
                if np.ptp(gap)>.1*span:
                    prior = held[start-1,pair] if start else np.zeros(2,bool)
                    if prior.sum()==1:
                        held[run,pair[int(prior[0])]] = False
                    else:
                        held[np.ix_(run,pair)] = False
    # Backtrack the onset of a separation. In the last apparent shared frame
    # the releasing wrist can still project onto the handle despite accelerating away.
    for i in range(3,n-2):
        pair = np.flatnonzero(held[i])
        if len(pair)!=2 or pair[0]//2==pair[1]//2 or not held[i-3:i,pair].all():
            continue
        remaining = held[i+2,pair]
        if remaining.sum()!=1 or not held[i+1,pair][remaining].all():
            continue
        hand = pair[~remaining][0]
        gaps = np.diff(t[i-3:i+3])
        if gaps.max()>.08 or gaps.max()>1.5*gaps.min() or i+2 in invalid or i+3 in invalid:
            continue
        distances = np.array([np.linalg.norm(w[pair[0]]-w[pair[1]])
                              for _,w,_ in observations[i-3:i+3]])
        change = np.diff(distances)/observations[i][2]
        if (np.max(abs(change[:3]))<.025 and change[3]>.04 and change[4]>change[3]
                and abs(offsets[i+1,hand])>abs(offsets[i,hand])):
            held[i:i+2,hand] = False
    near = np.searchsorted((t[1:]+t[:-1])*.5,grid)
    held = held[near]
    held[abs(grid-t[near])>.06] = False
    tracks = []
    owners = [[] for _ in grid]
    for actor in range(2):
        hands,frames = [],[]
        for i,j in enumerate(near):
            slots = np.flatnonzero(held[i,actor*2:actor*2+2])
            hand = None
            if len(slots)==1:
                hand = ('LeftHand','RightHand')[slots[0]]
                owners[i].append(str(actor+1)+'.'+hand)
            hands.append(hand)
            frames.append(float(angle[j]) if hand else None)
        tracks.append(dict(mode='unmarked',valid=sum(h is not None for h in hands),
                           hand=next((h for h in hands if h),None),hands=hands,frames=frames))
    segments = []
    for frame,names in enumerate(owners,1):
        name = '+'.join(names) or None
        if not segments or segments[-1]['holder']!=name:
            segments.append(dict(start=frame,holder=name))
        segments[-1]['end'] = frame
    return tracks,segments,angle
