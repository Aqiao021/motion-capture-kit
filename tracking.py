"""Fixed camera projection, two-person association and marked prop tracks."""
import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import linear_sum_assignment


def perspective(world, pixels, size, hfov):
    """Fit a shared translation to u=(X+tx)/(Z+tz), using robust reprojection weights."""
    if not 20 <= hfov <= 130:
        raise ValueError("水平视场角需在 20–130 度之间")
    f = size[0]/(2*np.tan(np.radians(hfov/2)))
    ids = [11,12,13,14,15,16,23,24,25,26,27,28]
    xyz = world[:,ids]
    uv = (pixels[:,ids,:2]-np.array(size)/2)/f
    out = np.full((len(world),3),np.nan)
    errors = np.full(len(world),np.nan)
    for i,(p,q) in enumerate(zip(xyz,uv)):
        ok = np.isfinite(p).all(1)&np.isfinite(q).all(1)
        p,q = p[ok],q[ok]
        if len(q)<6 or np.ptp(q,axis=0).max()<.05:
            continue
        A = np.column_stack([np.tile(np.eye(2),(len(p),1)),-q.ravel()])
        b = (q*p[:,2:]-p[:,:2]).ravel()
        weights = np.ones(len(b))
        for _ in range(5):
            tr = np.linalg.lstsq(A*weights[:,None],b*weights,rcond=None)[0]
            residual = np.linalg.norm((A@tr-b).reshape(-1,2),axis=1)
            weights = np.repeat(1/np.sqrt(1+(residual/.045)**2),2)
        if tr[2]<.5 or tr[2]>30:
            continue
        errors[i] = np.median(residual)*f/tr[2]
        if errors[i] < size[0]*.055:
            out[i] = tr*[1,-1,-1]
    valid = np.isfinite(out[:,2])
    if valid.mean()<.7:
        raise ValueError("三维位移拟合不稳定，请检查机位、水平视场角和全身可见度")
    # Suppress single-frame depth spikes without averaging over missing samples.
    depth = np.interp(np.arange(len(out)),np.flatnonzero(valid),out[valid,2])
    out[valid,2] = ndi.median_filter(depth,3,mode="nearest")[valid]
    return out,dict(hfov=hfov,median_error_px=round(float(np.nanmedian(errors)),2),
                    rejected=(np.flatnonzero(~valid)+1).tolist())


class Cast:
    """Assign observations by predicted torso position, scale and shirt colour."""
    def __init__(self):
        self.tracks = []
        self.uncertain = []

    def assign(self,t,observations,index):
        if hasattr(self,"time") and t>self.time:
            self.cadence = min(getattr(self,"cadence",t-self.time),t-self.time)
        self.time = t
        chosen = {}
        used = set()
        if self.tracks and observations:
            cost = np.zeros((len(self.tracks),len(observations)))
            for i,(last,x,v,size,color) in enumerate(self.tracks):
                pred = x+v*min(.4,t-last)
                for j,(y,span,shirt) in enumerate(observations):
                    cost[i,j] = (np.linalg.norm(pred-y)/max(size,span,1)
                                 +.35*abs(np.log(span/size))+np.linalg.norm(shirt-color)*1.35)
            # A long absence cannot be recovered safely by velocity extrapolation.
            # Leave that slot empty. The solver rejects a continuous half-second gap.
            for i,(last,*_) in enumerate(self.tracks):
                if t-last> .50+getattr(self,"cadence",0.)+1e-6:
                    cost[i,:] = 1e4
            if cost.shape==(2,2) and abs(cost.trace()-np.fliplr(cost).trace())<.15:
                self.uncertain.append(index)
                return {}
            if cost.shape==(2,1) and abs(cost[0,0]-cost[1,0])<.12:
                self.uncertain.append(index)
                return {}
            for i,j in zip(*linear_sum_assignment(cost)):
                if cost[i,j]>1.85:
                    if not self.uncertain or self.uncertain[-1]!=index:
                        self.uncertain.append(index)
                    continue
                last,x,v,_,color = self.tracks[i]
                y,span,shirt = observations[j]
                self.tracks[i] = (t,y,.35*v+.65*(y-x)/max(.001,t-last),span,.9*color+.1*shirt)
                chosen[int(i)] = int(j)
                used.add(j)
        if self.uncertain and self.uncertain[-1]==index:
            return chosen
        for j in sorted(range(len(observations)),key=lambda k:observations[k][0][0]):
            if j not in used and len(self.tracks)<2:
                y,span,shirt = observations[j]
                chosen[len(self.tracks)] = j
                self.tracks.append((t,y,np.zeros(2),span,shirt))
        return chosen


def torso(xy,rgb):
    a,b = xy[11:13].mean(0),xy[23:25].mean(0)
    mid = (a+b)/2
    span = max(1,np.linalg.norm(a-b))
    x,y = mid.astype(int)
    r = max(2,int(span*.1))
    crop = rgb[max(0,y-r):max(0,y+r),max(0,x-r):max(0,x+r)]
    return mid,span,np.median(crop,axis=(0,1))/255 if crop.size else np.zeros(3)


def markers(rgb):
    """Cyan grip, magenta tip. Reject ambiguous colour blobs rather than inventing a tip."""
    r,g,b = rgb[::2,::2].astype(np.int16).transpose(2,0,1)
    result = []
    for hi,lo in [(np.minimum(g,b),r),(np.minimum(r,b),g)]:
        labels,n = ndi.label((hi>125)&(hi-lo>65))
        areas = np.bincount(labels.ravel())[1:]
        ids = np.flatnonzero((areas>=5)&(areas<hi.size*.01))
        if len(ids)>1:
            # Blue cloth often meets the loose cyan threshold. Require exactly
            # one blob with a strongly saturated core, never prefer size alone.
            cores = np.bincount(labels[(hi>160)&(hi-lo>130)],minlength=n+1)
            ids = ids[cores[ids+1]>=4]
        if len(ids)!=1:
            return np.full((2,2),np.nan)
        result.append(np.array(ndi.center_of_mass(labels==ids[0]+1))[::-1]*2)
    return np.array(result)


def prop_track(times, detections, pixels, grid, blade=None):
    xy = np.asarray(detections)
    valid = np.isfinite(xy).all(axis=(1,2))
    span = np.linalg.norm(pixels[:,11:13].mean(1)-pixels[:,23:25].mean(1),axis=1)
    distance = np.linalg.norm(pixels[:,15:17]-xy[:,:1],axis=2)/np.maximum(span[:,None],1)
    matches = distance<.42
    side = int(blade=="Right") if blade else int(matches.sum(0).argmax())
    direction = xy[:,1]-xy[:,0]
    valid &= matches[:,side] & (np.linalg.norm(direction,axis=1)>12)
    if valid.sum()<2:
        return dict(valid=0,frames=[],reason="未找到可靠的直杆方向" if blade else "未找到可靠的双色标记，请检查握柄和尖端")
    ts = times[valid]-times[0]
    angles = np.unwrap(np.arctan2(-direction[valid,1],direction[valid,0]))
    ix = np.searchsorted(ts,grid)
    gap = np.minimum(abs(grid-ts[np.maximum(0,ix-1)]),abs(grid-ts[np.minimum(len(ts)-1,ix)]))
    values = np.interp(grid,ts,angles)
    if blade:
        # Never bridge a rejected observation with a made-up angle.
        midpoints = .5*(times[1:]+times[:-1])-times[0]
        gap[~valid[np.searchsorted(midpoints,grid)]] = np.inf
    return dict(valid=int(valid.sum()),hand=("LeftHand","RightHand")[side],
                frames=[round(float(a),6) if d<=.08 else None for a,d in zip(values,gap)],
                endpoints_px=[v.tolist() if ok else None for v,ok in zip(xy,valid)])


def exchange_track(times, detections, actors, grid, uncertain=()):
    """One marked weapon, two actors. Reject ties, short runs and occluded grips."""
    xy = np.asarray(detections,float)
    t = np.asarray(times)-times[0]
    if xy.shape!=(len(t),2,2) or len(actors)!=2 or np.any(np.diff(t)<=0):
        raise ValueError("需要同步的双人轨迹和双色标记")
    costs,offsets = [],[]
    for pixels in actors:
        span = np.linalg.norm(pixels[:,11:13].mean(1)-pixels[:,23:25].mean(1),axis=1)
        dist = np.linalg.norm(pixels[:,15:17]-xy[:,:1],axis=2)
        offsets.append((pixels[:,15:17]-xy[:,:1])/np.maximum(1,span[:,None,None]))
        costs.append(dist/np.maximum(1,span[:,None]))
    costs = np.column_stack(costs)
    costs[~np.isfinite(costs)] = 10
    rank = np.sort(costs,axis=1)
    best = costs.argmin(axis=1)
    delta = xy[:,1]-xy[:,0]
    visible = np.isfinite(xy).all(axis=(1,2)) & (np.linalg.norm(delta,axis=1)>12)
    # A palm offset is about 0.12 torso lengths. Wider gates falsely attach a flying grip.
    decisive = (rank[:,0]<.20) & ((rank[:,1]>.24) | (rank[:,1]-rank[:,0]>.08))
    best[~visible | ~decisive | np.isin(np.arange(1,len(t)+1),uncertain)] = -1
    # Never promote a single outlier to a new holder.
    stable = (best[1:]==best[:-1]) & (np.diff(t)<=.12)
    # A passing grip must also move with the wrist before assigning ownership.
    offset = np.concatenate(offsets,axis=1)[np.arange(len(best)),best]
    stable &= np.linalg.norm(np.diff(offset,axis=0),axis=1)<.145
    best[~(np.r_[False,stable] | np.r_[stable,False])] = -1
    near = np.searchsorted((t[1:]+t[:-1])*.5,grid)
    owner = best[near].copy()
    owner[abs(grid-t[near])>.06] = -1
    labels = ('LeftHand','RightHand')
    tracks = []
    for i in range(2):
        ok = owner//2==i
        hands = [labels[k%2] if k//2==i else None for k in owner]
        angles = np.arctan2(-delta[:,1],delta[:,0])[near]
        tracks.append(dict(mode='markers',valid=int(ok.sum()),hands=hands,
                           hand=next((h for h in hands if h),None),
                           frames=[round(float(a),6) if valid else None for a,valid in zip(angles,ok)],
                           endpoints_px=[p.tolist() if k//2==i else None for p,k in zip(xy,best)]))
    segments = []
    for f,k in enumerate(owner,1):
        name = None if k<0 else str(1+k//2)+'.'+labels[k%2]
        if not segments or segments[-1]['holder']!=name:
            segments.append(dict(start=f,holder=name))
        segments[-1]['end'] = f
    return tracks,segments
