"""Generate stereo air, blade passes, footfalls and impact Foley from the edit."""
import json
from pathlib import Path
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

folder = Path(sys.argv[-1])
data = json.loads((folder/'timeline.json').read_text())
fps = data['fps']
rate = 48000
rng = np.random.default_rng(417)
mix = np.zeros((round(rate*len(data['source'])/fps),2))


def air(t,lo,hi):
    signal = sosfilt(butter(2,[lo,hi],fs=rate,btype='bandpass',output='sos'),
                     rng.standard_normal(len(t)))
    return signal/max(.001,signal.std())


def add(frame,sound,pan=0):
    a = round(rate*(frame-1)/fps)
    count = min(len(mix)-a,len(sound))
    mix[a:a+count] += sound[:count,None]*np.sqrt([1-pan,1+pan])


t = np.arange(len(mix))/rate
add(1,.014*air(t,100,750)*np.maximum(0,np.sin(np.pi*t/t[-1]))**.4)
t = np.arange(rate*2)/rate
heavy = 'landings' in data
if heavy and not data.get("shared"):
    start,end = data['bind']
    rub = np.sin(np.pi*np.minimum(1,t*fps/(end-start)))**2
    add(start,.06*rub*(air(t,1250,4800)+.5*np.sin(2*np.pi*(1810*t+103*t*t))),.15)
    add(1+np.argmin(abs(np.array(data['source'])-64)),
        .12*np.exp(-((t-.31)/.20)**2)*air(t,180,1600),-.38)
for i,f in enumerate(data['hits']+(data['landings'] if heavy else [data['kick']])):
    pan = [-.32,-.1,.35,.13,0,-.21,.31][i]
    depth = [1,.79,.92,.88,1.26,1.04,.82][i]
    sweep = np.exp(-((t-.244)/.071)**2)
    add(f-9,depth*.14*sweep*(air(t,280,1800)+.23*air(t,2500,8400)),pan)
    hit = .83*np.sin(2*np.pi*(51*t-2.8*np.exp(-49*t)))*np.exp(-13*t)
    hit += air(t,95,460)*.61*np.exp(-24*t)+.39*air(t,2500,9300)*np.exp(-87*t)
    if i<len(data['hits']):
        for freq in [936,1452,2188,3039,4822,7140]:
            hit += .144*np.sin(2*np.pi*freq*rng.uniform(.91,1.11)*t)*np.exp(-t*(2+freq/1190))
    if f==data.get('catch'):
        depth *= .45
    if f==data.get('counter'):
        depth = 1.32
    add(f,depth*hit,pan)
    add(f+3,.125*depth*hit,-pan)
steps = (17,24,56,58,63,70,104,112,118,123,128) if heavy else (12,29,38,48,56,73,88,97,109,119,134)
if data.get('shared'):
    steps = (19,29,40,47,51,55,89,94,99,107,116,123)
    if data.get('lead'):
        steps = (13,18,22,27,31,37,40,45,48,53,57,62,70,72,79,88)+tuple(p+data['lead'] for p in steps)
        for pose in (23,44,54,69):
            f = 1+int(np.argmin(abs(np.array(data['source'])-pose)))
            add(f-6,.22*air(t,250,2800)*np.exp(-((t-.17)/.075)**2),.2)
    for event in ('catch','release'):
        add(data[event]-3,.054*air(t,390,2700)*np.exp(-((t-.11)/.07)**2),-.1)
    add(data['counter'],.068*np.exp(-6*t)*np.sin(2*np.pi*1750*t),.14)
elif 'release' in data:
    add(data['release'],.067*np.exp(-4*t)*np.sin(2*np.pi*(1750*t-360*t*t)),.13)
    steps = (17,24,56,58,63,70,77,120,125,129,133,135)
for pose in steps:
    f = 1+int(np.argmin(abs(np.array(data['source'])-pose)))
    add(f,(.21*air(t,75,240)+.065*air(t,840,2480))*np.exp(-24*t),rng.uniform(-.6,.6))
mix[-rate//3:] *= np.linspace(1,0,rate//3)[:,None]
with wave.open(str(folder/'Duel.wav'),'wb') as sound:
    sound.setparams((2,2,rate,0,'NONE','NONE'))
    sound.writeframes((np.tanh(.85*mix)*29000).astype('<i2').tobytes())
