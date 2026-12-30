"""Frame-rate independent secondary motion. No Blender dependency."""
from math import ceil, pi

# Frequency scale, damping ratio, maximum displacement multiplier.
FABRICS = {"silk": (.86,.54,1.15), "cotton": (1.,.71,1.), "denim": (1.25,.89,.68)}


class Springs:
    def __init__(self, fps, fabric="cotton"):
        self.steps = max(1,ceil(180/fps))
        self.dt = 1/(fps*self.steps)
        self.rate,self.damping,self.gain = FABRICS[fabric]
        self.states = {}

    def lag(self, key, target, frequency, limit):
        """Integrate the moving anchor in short steps, preserving rest and bounded lag."""
        start,x,v = self.states.get(key,(target,target,target*0))
        w = 2*pi*frequency*self.rate
        dt = self.dt
        for k in range(1,self.steps+1):
            goal = start+(target-start)*(k/self.steps)
            v = (v+dt*w*w*(goal-x))/(1+2*self.damping*w*dt+w*w*dt*dt)
            x = x+v*dt
        self.states[key] = target,x,v
        delta = (x-target)*self.gain
        norm = delta.length if hasattr(delta,"length") else abs(delta)
        return delta*(limit/max(limit,norm))
