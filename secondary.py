"""Dynamic garment and hair drivers for supported rigs, Blender world space."""
from mathutils import Vector
import numpy as np
from cloth_solver import Panel
from fabric import Springs


class Secondary:
    def __init__(self,profile,fabric,arm,rest,pose,mapping,fps):
        self.arm,self.pose,self.rest,self.mapping = arm,pose,rest,mapping
        self.profile = profile
        self.hair = [b for b in ('Hair','HairBack.L','HairBack.R','HairFront.L','HairFront.R')
                     if b in arm.pose.bones]
        self.spring = Springs(fps,'silk')
        self.peak = 0.
        self.decay = .89**(30/fps)
        self.bias = {}
        if profile=='robe':
            self.grid = np.array([[(x,y,z) for x in np.linspace(-width,width,7)]
                for y,z,width in [(.028,.51,.085),(.062,.37,.131),(.093,.225,.151),(.084,.072,.201)]])
        else:
            self.grid = np.array([[(sign*.15,y,z) for y in np.linspace(.12,-.12,9)]
                                 for z in (.793,.723,.653) for sign in (1,-1)]).reshape(3,2,9,3)
        panels = [self.grid] if profile=='robe' else [self.grid[:,i] for i in range(2)]
        self.panels = [Panel(grid,fps,fabric,.027) for grid in panels]

    def step(self,frame,hips):
        pose,rest,arm = self.pose,self.rest,self.arm
        forward = hips.to_quaternion()@Vector((0,1,0))
        for key in self.hair:
            b = arm.pose.bones[key]
            b.rotation_mode = 'QUATERNION'
            parent = b.parent.name
            base = pose(parent)@rest[parent].inverted()@rest[key]
            # Track a virtual tip, not the often very short imported glTF bone.
            length = .24 if key=='Hair' else .14
            down = pose(parent).to_quaternion()@rest[parent].to_quaternion().inverted()@Vector((0,0,-1))
            anchor = base.translation+down*length
            lag = self.spring.lag(key,anchor,2.7 if key=='Hair' else 3.8,length*.34)
            if 'Front' not in key:
                lag += forward*max(0.,-lag.dot(forward)-.009)
            turn = down.rotation_difference((down+lag/length).normalized())
            q = base.to_quaternion()
            b.rotation_quaternion = q.inverted()@turn@q
            b.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=key)
            self.peak = max(self.peak,turn.angle)
        capsules = []
        for side in ('Left','Right'):
            pts = [np.array(pose(self.mapping[side+k]).translation) for k in ('UpLeg','Leg','Foot')]
            for j in range(2):
                radius = (.050,.038)[j] if self.profile=='robe' else (.088,.066)[j]
                capsules.append((pts[j],pts[j+1],radius))
        # The train panel models the back. Its open side edges need additional
        # clearance at calf height during the return from a lateral reach.
        self.clearance = {}
        for i,sign in [(0,1),(1,-1)]:
            a,b,r = capsules[2*i+1]
            local = [hips.inverted()@Vector(pt) for pt in (a,b)]
            outer = max(p.x*sign for p in local)+r
            self.clearance[sign] = max(0,min(.076,(outer-.080)*1.52))
        matrix = np.array(hips)
        goal = self.grid@matrix[:3,:3].T+matrix[:3,3]
        self.offsets = []
        for i,panel in enumerate(self.panels):
            target = goal if self.profile=='robe' else goal[:,i]
            x = panel.step(target,capsules,np.array(forward))
            self.offsets.append(x-target)

    def offset(self,row,column,side=0):
        delta = Vector(self.offsets[side][row,column])
        # Avoid a pose discontinuity at the start, and bound correction on the mesh.
        key = row,column,side
        if key not in self.bias:
            self.bias[key] = delta.copy()
        delta -= self.bias[key]
        self.bias[key] *= self.decay
        delta.z *= .28
        limit = .055 if self.profile=='robe' else .016
        return delta*(limit/max(limit,delta.length))

    def stats(self):
        return dict(hair_bones=self.hair,max_hair_angle_deg=round(float(np.degrees(self.peak)),2),
                    proxy_particles=sum(len(p.x) for p in self.panels),
                    triangle_projections=sum(p.face_contacts for p in self.panels),
                    self_projections=sum(p.contacts for p in self.panels),
                    body_projections=sum(p.body_contacts for p in self.panels))
