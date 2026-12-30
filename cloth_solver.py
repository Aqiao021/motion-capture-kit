"""Small position-based cloth panel in world coordinates (Z up, metres)."""
import numpy as np
from math import ceil
from folds import mesh_pairs,separate


def capsule_project(x, a, b, radius, normal):
    ab = b-a
    nearest = a+np.clip((x-a)@ab/max(1e-12,ab@ab),0,1)[:,None]*ab
    ray = x-nearest
    d = np.linalg.norm(ray,axis=1,keepdims=True)
    n = np.where(d>1e-8,ray/np.maximum(d,1e-8),normal)
    return x+n*np.maximum(0,radius-d)


class Panel:
    """Top row pinned. Stretch, shear, bend and non-neighbour thickness constraints."""
    def __init__(self, rest, fps, material, thickness=.024):
        rows,cols,_ = rest.shape
        self.cols = cols
        self.n = max(1,ceil(90/fps))
        self.dt = 1/(fps*self.n)
        self.drag,self.stiffness = {"silk":(6,36),"cotton":(9,55),"denim":(13,85)}[material]
        self.thickness = thickness
        self.x = None
        self.faces = mesh_pairs(rows,cols)
        self.face_contacts = 0
        self.contacts = 0
        self.body_contacts = 0
        self.fixed = np.arange(rows*cols)<cols
        self.mobility = (~self.fixed).astype(float)
        i,j = np.triu_indices(rows*cols,1)
        diff = np.column_stack([abs(i//cols-j//cols),abs(i%cols-j%cols)])
        links = (diff.max(1)<=1) | ((diff.max(1)==2)&(diff.min(1)==0))
        self.i,self.j = i[links],j[links]
        self.a,self.b = i[~links],j[~links]
        flat = rest.reshape(-1,3)
        self.length = np.linalg.norm(flat[self.i]-flat[self.j],axis=1)
        self.k = np.where(diff[links].max(1)==2,.06,np.where(diff[links].min(1)==1,.18,.36))
        self.normals = flat[self.a]-flat[self.b]
        self.normals /= np.maximum(np.linalg.norm(self.normals,axis=1,keepdims=True),1e-9)

    def project(self,i,j,length,k,collision=False):
        d = self.x[i]-self.x[j]
        sizes = np.linalg.norm(d,axis=1)
        n = d/np.maximum(sizes[:,None],1e-9)
        w = self.mobility
        err = length-sizes
        if collision:
            close = (err>0)&((w[i]+w[j])>0)
            if not close.any():
                return
            self.contacts += int(close.sum())
            n = np.where(sizes[:,None]<1e-8,self.normals,n)[close]
            i,j,err = i[close],j[close],err[close]
        correction = n*(k*err/np.maximum(w[i]+w[j],1))[:,None]
        np.add.at(self.x,i,correction*w[i,None])
        np.add.at(self.x,j,-correction*w[j,None])

    def step(self, target, capsules=(), normal=(0,1,0)):
        goal = np.asarray(target,float).reshape(-1,3)
        if self.x is None:
            self.x = goal.copy()
            self.prev = goal.copy()
            self.v = np.zeros_like(goal)
            self.last_caps = capsules
        dt = self.dt
        for sub in range(1,self.n+1):
            u = sub/self.n
            ref = self.prev+(goal-self.prev)*u
            old = self.x.copy()
            self.v += dt*((ref-self.x)*self.stiffness-[0,0,9.81])
            self.x += dt*self.v
            self.x[self.fixed] = ref[self.fixed]
            obstacles = [(p+(a-p)*u,q+(b-q)*u,r) for (p,q,_),(a,b,r) in zip(self.last_caps,capsules)]
            for iteration in range(5):
                self.project(self.i,self.j,self.length,self.k)
                self.project(self.a,self.b,self.thickness,.55,True)
                if iteration in (0,4):
                    self.face_contacts += separate(self.x,old,self.mobility,self.faces,self.thickness*.45)
                movable = self.x[self.cols:]
                for a,b,r in obstacles:
                    resolved = capsule_project(movable,a,b,r,normal)
                    self.body_contacts += int(np.any(resolved!=movable,axis=1).sum())
                    movable[:] = resolved
                movable[:,2] = np.maximum(.006,movable[:,2])
            self.v = (self.x-old)/(dt*(1+self.drag*dt))
        self.prev = goal.copy()
        self.last_caps = capsules
        return self.x.reshape(target.shape).copy()
