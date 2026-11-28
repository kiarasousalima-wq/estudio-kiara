"""Original short synthesized cues, no sampled recordings or external music."""
from pathlib import Path
import math, wave, struct
ROOT=Path(__file__).resolve().parents[1]
RATE=48000
CUES={'opening':(.76,[(0,523.25),(.12,659.25),(.24,783.99),(.37,1046.50)]),'arrival':(.42,[(0,880),(.10,1318.51)]),'closing':(.76,[(0,783.99),(.14,659.25),(.29,523.25)])}
def render(name,duration,notes):
    frames=[]
    for i in range(round(duration*RATE)):
        t=i/RATE;v=0
        for start,hz in notes:
            age=t-start
            if age<0:continue
            attack=min(1,age/.012);release=min(1,max(0,(duration-t)/.045));env=attack*math.exp(-age*8)*release
            v+=env*(math.sin(2*math.pi*hz*age)+.19*math.sin(2*math.pi*hz*2*age))
        frames.append(v)
    scale=.45/max(abs(v) for v in frames)
    with wave.open(str(ROOT/'web/assets/audio'/f'{name}.wav'),'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        f.writeframes(b''.join(struct.pack('<h',round(v*scale*32767)) for v in frames))
if __name__=='__main__':
    for name,(duration,notes) in CUES.items():render(name,duration,notes)
