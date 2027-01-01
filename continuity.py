"""Time-bounded two-body reconstruction and an independent image-space weapon track."""
import numpy as np

CORE = [11,12,23,24]


def recover(track,uncertain):
    """Bridge bracketed gaps on this identity only, never borrowing the other pose."""
    t,world,xy = track[:3]
    good = np.isfinite(xy[:,CORE]).all((1,2)) & np.isfinite(world[:,CORE]).all((1,2))
    ids = np.flatnonzero(good)
    w,p = world.copy(),xy.copy()
    restored = []
    inputs = (world,xy)
    for a,b in zip(ids,ids[1:]):
        if b==a+1 or t[b]-t[a]>.34 or not a or b+1>=len(t):
            continue
        if not (good[a-1] and good[b+1]) or a+1 in uncertain or b+1 in uncertain:
            continue
        # Reject cuts and scale discontinuities, even when both people are visible again.
        torso = xy[[a,b]][:,CORE]
        widths = np.linalg.norm(torso[:,:2].mean(1)-torso[:,2:].mean(1),axis=1)
        if min(widths)<4 or max(widths)>1.5*min(widths):
            continue
        if np.linalg.norm(torso.mean(1)[0]-torso.mean(1)[1])>2*max(widths):
            continue
        duration = t[b]-t[a]
        for src,dst in zip(inputs,(w,p)):
            delta = src[b]-src[a]
            slopes = [(src[a]-src[a-1])*duration/(t[a]-t[a-1]),
                      (src[b+1]-src[b])*duration/(t[b+1]-t[b])]
            # Limit overshoot during fast reversals and fall back to linear on absent neighbours.
            v,u = [np.where(np.isfinite(s),np.sign(delta)*np.clip(s*np.sign(delta),0,1.5*abs(delta)),delta)
                   for s in slopes]
            for i in range(a+1,b):
                x = (t[i]-t[a])/duration
                fill = src[a]+delta*x*x*(3-2*x)+x*(1-x)*((1-x)*v-x*u)
                missing = ~np.isfinite(src[i]).all(1)
                dst[i,missing] = fill[missing]
        restored.extend(range(int(a+2),int(b+1)))
    return w,p,restored


class Weapon:
    def __init__(self):
        self.last = None
        self.velocity = np.zeros(2)
        self.rows = []

    def push(self,t,rgb,detection,auto):
        segment = None
        method = "missing"
        if not auto:
            if np.isfinite(detection).all() and np.linalg.norm(detection[1]-detection[0])>12:
                segment = np.asarray(detection)
                method = "endpoints"
        else:
            from unmarked import locate
            det,wrists,span = detection
            # Re-detect around a moving image anchor when wrists disappear. Never
            # feed these extra observations into hand ownership inference.
            if self.last is not None and t-self.last[0]<=.24:
                _,prev,scale = self.last
                guess = prev[0]+self.velocity*(t-self.last[0])
                if det is None or not np.isfinite(wrists).any():
                    candidate = locate(rgb,guess[None],scale)
                    if candidate is not None:
                        _,tip,axis = candidate
                        old = prev[1]-prev[0]
                        length = np.linalg.norm(old)
                        if (axis@old>.75*length and abs(np.linalg.norm(tip-guess)-length)<.32*scale
                                and np.linalg.norm(tip-prev[1])<.68*scale):
                            segment = np.array([tip-length*axis,tip])
                            method,span = "image",scale
            if segment is None and det is not None:
                _,tip,axis = det
                along = (tip-wrists)@axis
                lateral = np.linalg.norm(tip-wrists-along[:,None]*axis,axis=1)
                ok = (along>.55*span)&(along<2.6*span)&(lateral<.34*span)
                if ok.any():
                    k = np.argmin(np.where(ok,lateral,np.inf))
                    segment = np.array([tip-along[k]*axis,tip])
                    method = "wrist-seeded"
            if segment is not None:
                if self.last is not None and 0<t-self.last[0]<.12:
                    self.velocity = np.clip((segment[0]-self.last[1][0])/(t-self.last[0]),-5*span,5*span)
                else:
                    self.velocity[:] = 0
                self.last = (t,segment,span)
        self.rows.append(dict(time=float(t),method=method,
                              endpoints_px=segment.tolist() if segment is not None else None))
