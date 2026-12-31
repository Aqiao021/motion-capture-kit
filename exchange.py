"""Two-person, one-dimensional impact response in the receiver's local frame.

The input is a stream of validated strikes, not measured forces. Feed one
event per attack. Foot placement and facing belong to the motion controller.
"""
import math


class Exchange:
    def __init__(self):
        self.displacement = [0.,0.]
        self.velocity = [0.,0.]

    def strike(self,attacker,speed,guard):
        if attacker not in (0,1) or not math.isfinite(speed) or speed<0:
            raise ValueError("Invalid actor or closing speed")
        # Use different coupling for forearm contact and direct hits.
        # Add to the current state so that a follow-up inherits momentum.
        speed = min(6.,speed)
        self.velocity[attacker] += speed*(.29 if guard else .048)
        self.velocity[1-attacker] += speed*(.23 if guard else .49)

    def advance(self,dt):
        if not math.isfinite(dt) or dt<=0:
            raise ValueError("Expected a positive timestep")
        steps = max(1,math.ceil(120*dt))
        h = dt/steps
        for i in range(2):
            x,v = self.displacement[i],self.velocity[i]
            for _ in range(steps):
                v -= (11*v+62*x)*h
                x += v*h
            self.displacement[i],self.velocity[i] = x,v
        return tuple(self.displacement)


def simulate(events,frames,fps):
    """One-based frames. Recoil begins after the contact sample."""
    timeline = {}
    for event in events:
        if not 1<=event['frame']<=frames:
            raise ValueError('Strike outside clip')
        timeline.setdefault(event['frame'],[]).append(event)
    pair = Exchange()
    samples = []
    for frame in range(1,frames+1):
        samples.append(pair.advance(1/fps))
        for event in timeline.get(frame,[]):
            pair.strike(event['attacker'],event['speed'],event['guard'])
    return samples


def verified_events(contacts,collisions):
    """Suppress events for misses and reject intersecting animation pairs."""
    if collisions:
        raise ValueError('Resolve actor intersections before exporting hit events')
    result = []
    for contact in contacts:
        gap = contact['gap_mm']
        frame = contact['nearest_frame']
        if not 0<=gap<=6 or abs(frame-contact['frame'])>2:
            continue
        result.append(dict(frame=frame,attacker=contact['attacker'],side=contact['side'],
                           guard=contact['guard'],speed=contact['speed']))
    return result
