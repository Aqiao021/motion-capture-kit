"""Experimental screen-space prop direction for an isolated straight, contrasting rod."""
import numpy as np
from scipy.ndimage import map_coordinates


def straight_prop(rgb,wrist,span):
    """Search both bright and dark ridges. Require support near the grip and down the shaft."""
    missing = np.full((2,2),np.nan)
    if not np.isfinite(wrist).all() or not np.isfinite(span) or span<30:
        return missing
    # Keep memory independent of the frame size. A short offset accommodates a grip
    # slightly to either side of the wrist without using the other actor's wrist.
    angles = np.arange(360)*np.pi/180
    u = np.array([np.cos(angles),np.sin(angles)]).T
    v = u[:,::-1]*[-1,1]
    radius = np.arange(.18,2.51,.04)
    x,y = np.asarray(wrist)
    xx = x+span*u[:,0,None]*radius
    yy = y+span*u[:,1,None]*radius
    # Vectorized sampling of a strip perpendicular to each candidate ray.
    step = max(1.5,.025*span)
    offsets = np.arange(-6,7)*step
    coords = [yy[:,:,None]+v[:,1,None,None]*offsets,xx[:,:,None]+v[:,0,None,None]*offsets]
    lum = sum(w*map_coordinates(rgb[:,:,i],coords,order=1,output=np.float32,
                                 mode="constant",cval=np.nan)
              for i,w in enumerate((.299,.587,.114)))
    centre = lum[:,:,3:-3]
    left,right = centre-lum[:,:,:-6],centre-lum[:,:,6:]
    contrast = np.where(left*right>0,np.sign(left)*np.minimum(abs(left),abs(right)),0)
    # Score the longest well-supported continuous prefix. Clipping the votes
    # prevents a bright glint from winning over a coherent, lower-contrast rod.
    votes = np.clip(contrast/60,-1,1)
    score = abs(np.cumsum(votes,axis=1))-.52*np.arange(1,len(radius)+1)[None,:,None]
    score[:,:14] = 0
    a,r,k = np.unravel_index(score.argmax(),score.shape)
    best = score[a,r,k]
    competitors = abs((np.arange(360)-a+180)%360-180)>12
    if best<5 or score[competitors].max()>.76*best:
        return missing
    sign = np.sign(votes[a,:r+1,k].sum())
    support = votes[a,:r+1,k]*sign>.45
    if support[:9].sum()<4 or support.mean()<.7:
        return missing
    # Subpixel centre of the ridge at each radius, then fit the axis.
    weights = np.maximum(0,sign*contrast[a,:r+1,:])
    weights[:,abs(np.arange(7)-k)>2] = 0
    centres = weights@offsets[3:-3]/np.maximum(weights.sum(1),1e-6)
    distance = span*radius[:r+1]
    slope,intercept = np.polyfit(distance[support],centres[support],1)
    start = wrist+v[a]*intercept
    return np.array([start,start+(u[a]+v[a]*slope)*distance[-1]])
