"""Original non-musical step, air and landing transients from the three motion tracks."""
import json,sys,wave
from pathlib import Path

import numpy as np
from scipy.signal import butter,sosfilt

folder = Path(sys.argv[1])
moves = json.loads((folder/'moves.json').read_text())
tracks = json.loads((folder/'root_motion.json').read_text())['actors']
rate = 48000
fps = moves['fps']
mix = np.zeros((round(moves['frames']*rate/fps),2))
rand = np.random.default_rng(71)
t = np.arange(rate//2)/rate


def noise(low,high):
    y = sosfilt(butter(2,[low,high],fs=rate,btype='bandpass',output='sos'),rand.normal(size=len(t)))
    return y/np.std(y)


def add(key,frame,sound):
    start = round(frame*rate/fps)
    pan = np.clip(tracks[key]['hips_xyz_m'][frame][2]*.18,-.65,.65)
    block = mix[start:start+len(sound)]
    block += sound[:len(block),None]*np.sqrt([1-pan,1+pan])


for key,data in tracks.items():
    for states in data['planted'].values():
        for f in np.flatnonzero(np.diff(np.array(states,int))==1)+1:
            if f==116 and key=='A':
                continue
            add(key,f,(.089*noise(74,226)+.029*noise(525,2520))*np.exp(-34*t))
for beat in moves['beats']:
    f = beat['frame']-1
    key = beat['actor']
    volume = 1.25 if beat['move']=='kick' else .78 if beat['move']=='jab' else 1.
    add(key,f-5,volume*.088*noise(195,1900)*np.exp(-((t-.114)/.065)**2))
for f in [30,73,80,110,116,155,184]:
    gain = 1 if f in (110,116,184) else .68
    thump = np.sin(2*np.pi*(52*t-1.6*np.exp(-55*t)))*np.exp(-19*t)
    add('A',f,gain*(.53*thump+.24*noise(120,510)*np.exp(-25*t)+.11*noise(950,3950)*np.exp(-58*t)))
with wave.open(str(folder/'movement.wav'),'wb') as file:
    file.setparams((2,2,rate,0,'NONE','NONE'))
    file.writeframes((np.tanh(mix)*31000).astype('<i2').tobytes())
