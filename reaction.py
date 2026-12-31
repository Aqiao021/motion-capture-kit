"""Local angular recoil layer. Units are seconds, radians and radians/sec."""
import math

import numpy as np
from scipy.spatial.transform import Rotation


class Recoil:
    def __init__(self, omega=19.):
        if not math.isfinite(omega) or omega <= 0:
            raise ValueError('positive angular frequency required')
        self.omega = omega
        self.offset = np.zeros(3)
        self.velocity = np.zeros(3)

    def step(self, base, dt, impulse=(0., 0., 0.), weight=1.):
        """Apply an instantaneous velocity change, then integrate a critically damped spring."""
        kick = np.asarray(impulse, dtype=float)
        if (kick.shape != (3,) or not np.isfinite(kick).all() or
                not math.isfinite(dt) or dt < 0 or not 0 <= weight <= 1):
            raise ValueError('invalid impulse, timestep or blend weight')
        velocity = self.velocity + kick
        slope = velocity + self.omega * self.offset
        decay = math.exp(-self.omega * dt)
        self.offset = (self.offset + slope * dt) * decay
        self.velocity = (velocity - self.omega * slope * dt) * decay
        return base * Rotation.from_rotvec(self.offset * weight)
