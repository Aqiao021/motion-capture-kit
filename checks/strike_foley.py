"""Synthetic foley, no samples. Full speed followed by half speed."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io.wavfile import write
from scipy.signal import butter, sosfilt

folder = Path(sys.argv[1])
evade = (folder/'evasion.json').exists()
events = json.loads((folder/'impacts.json').read_text())
rate = 48000
mix = np.zeros(426*1600)
rng = np.random.default_rng(57)


def noise(lo,hi):
    raw = rng.standard_normal(len(t))
    filtered = sosfilt(butter(3,[lo,hi],fs=rate,btype='band',output='sos'),raw)
    return filtered/filtered.std()


for start,scale in [(0,1),(142,2)]:
    t = np.arange(int(.46*scale*rate))/rate
    def add(frame,data):
        pos = round((start+frame*scale)*1600)
        mix[pos:pos+len(data)] += data[:len(mix)-pos]
    for j,event in enumerate(events):
        f = event['frame']-1
        weight = event['before_mps']/21
        u = t/(scale**.45)
        swipe = np.exp(-((t-.166*scale)/(.055*scale))**2)
        add(f-6,swipe*(.091*noise(105,470)+.033*noise(700,2150)))
        crack = .29*noise(820,7800)*np.exp(-u*111)
        wood = sum(.16*np.sin(hz*u*2*np.pi)*np.exp(-u*decay)
                   for hz,decay in [(587-j*42,37),(1431+j*71,51),(2622,75)])
        low = .44*np.sin(2*np.pi*(51*u+1.83*(1-np.exp(-u*54))))*np.exp(-u*16)
        hit = (low+wood+crack+.13*noise(90,330)*np.exp(-u*22))*weight
        add(f,hit)
        add(f+1.44/scale,.119*hit)
        add(f+2.5/scale,.056*hit)
    if (folder/'kick.json').exists():
        f = json.loads((folder/'kick.json').read_text())['frame']-1
        weight = np.exp(-t*18)
        add(f-5,np.exp(-((t-.12*scale)/(.055*scale))**2)*.085*noise(90,690))
        add(f,weight*(.28*noise(70,180)+.11*noise(300,870))+.215*np.exp(-t*82)*noise(1240,3800))
    if evade:
        for miss in json.loads((folder/'evasion.json').read_text()):
            envelope = np.exp(-((t-.13*scale)/(.067*scale))**2)
            add(miss['frame']-5,envelope*(.088*noise(160,650)+.031*noise(840,3300)))
    steps = (24,28,40,52,58,67,78,84,97,110,117,123,129) if evade else (20,29,32,49,62,74,90,105,111,116,124)
    for frame in steps:
        add(frame,(.065*noise(55,165)+.019*noise(310,1350))*np.exp(-t*25))
write(folder/'Strike.wav',rate,(np.tanh(mix*1.48)*30300).astype(np.int16))
