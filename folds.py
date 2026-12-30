"""Triangle-interior collision for low-resolution simulated panels."""
import numpy as np


def mesh_pairs(rows,cols):
    grid = np.arange(rows*cols).reshape(rows,cols)
    v = grid[:-1,:-1].ravel()
    tris = np.vstack([np.c_[v,v+1,v+cols],np.c_[v+cols+1,v+cols,v+1]])
    # Suppress the one-ring: nearby material is joined by construction.
    i,t = np.indices((rows*cols,len(tris)))
    d = np.maximum(abs(i[:,:,None]//cols-tris[t]//cols),abs(i[:,:,None]%cols-tris[t]%cols))
    return tris,d.min(2)>1


def separate(x,old,mobility,geometry,gap):
    """Project swept vertex/face contacts, keeping the previous side of the face."""
    faces,allowed = geometry
    tri = x[faces]
    previous = old[faces]
    hi = np.maximum(tri.max(1),previous.max(1))+gap
    lo = np.minimum(tri.min(1),previous.min(1))-gap
    overlap = allowed.copy()
    for k in range(3):
        overlap &= (np.minimum(x[:,k],old[:,k])[:,None]<=hi[:,k])
        overlap &= (np.maximum(x[:,k],old[:,k])[:,None]>=lo[:,k])
    i,t = np.nonzero(overlap)
    if not len(i):
        return 0
    a,b,c = tri[t].transpose(1,0,2)
    u,v = b-a,c-a
    cross = np.cross(u,v)
    def dot(p,q):
        return np.einsum('ij,ij->i',p,q)
    area = dot(cross,cross)
    n = cross/np.sqrt(np.maximum(area,1e-18))[:,None]
    pa,pb,pc = previous[t].transpose(1,0,2)
    old_n = np.cross(pb-pa,pc-pa)
    side = np.where(dot(old[i]-pa,old_n)<0,-1.,1.)
    depth = dot(x[i]-a,n)*side
    inside = (area>1e-16)&(depth<gap)
    if not inside.any():
        return 0
    # Barycentric coordinates at the estimated time of impact. Rechecking
    # each substep limits drift as the face itself bends.
    before = np.abs(dot(old[i]-pa,old_n))/np.maximum(np.linalg.norm(old_n,axis=1),1e-9)
    time = np.where(depth<0,before/np.maximum(before-depth,1e-9),1.)[:,None]
    p = (old[i]-pa)*(1-time)+(x[i]-a)*time
    e,f = (pb-pa)*(1-time)+u*time,(pc-pa)*(1-time)+v*time
    normal = np.cross(e,f)
    size = dot(normal,normal)
    s = dot(np.cross(p,f),normal)/np.maximum(size,1e-18)
    r = dot(np.cross(e,p),normal)/np.maximum(size,1e-18)
    bary = np.c_[1-s-r,s,r]
    idx = np.c_[i,faces[t]]
    weights = np.c_[np.ones(len(i)),-bary]
    denom = np.sum(weights**2*mobility[idx],axis=1)
    ok = inside & (size>1e-16) & (bary.min(1)>=-1e-7) & (denom>1e-8)
    if not ok.any():
        return 0
    move = n[ok]*((gap-depth[ok])*side[ok]/denom[ok])[:,None]
    ids = idx[ok]
    shifts = (weights[ok]*mobility[ids])[:,:,None]*move[:,None,:]
    # Average simultaneous contacts at shared edges.
    count = np.bincount(ids.ravel(),minlength=len(x))
    np.add.at(x,ids,shifts/count[ids,None])
    return int(ok.sum())
