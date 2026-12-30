"""Single-axis spring pad. Distances in metres, increasing toward the target."""
import math


def respond(fronts, fps, plane, stiffness=185., damping=19.):
    """Advance an unforced damped pad, then enforce unilateral contact.

    fronts is one dict per frame, containing only hands inside the pad footprint.
    Contact velocities are kinematic estimates, not measured forces.
    """
    if fps<=0 or stiffness<=0 or damping<0:
        raise ValueError("Invalid pad parameters")
    x = speed = 0.
    previous = {}
    contacts, positions = [], []
    held = None
    steps = max(1,math.ceil(240/fps))
    dt = 1/(fps*steps)
    for frame,hands in enumerate(fronts,1):
        for _ in range(steps):
            speed -= (stiffness*x+damping*speed)*dt
            x += dt*speed
        side = max(hands,key=hands.get,default=None)
        if side and hands[side]>=plane+x:
            approach = (hands[side]-previous.get(side,hands[side]))*fps
            if side!=held and approach>0:
                contacts.append(dict(side=side,frame=frame,approach_m_s=round(approach,3)))
            x = hands[side]-plane
            speed = max(speed,approach*.70)
            held = side
        else:
            held = None
        positions.append(x)
        previous = hands
    return positions,contacts
