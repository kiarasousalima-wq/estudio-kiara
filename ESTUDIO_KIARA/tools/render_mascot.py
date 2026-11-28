"""Offline artwork animation. Requires OpenCV, NumPy and FFmpeg, not needed for playback."""
from pathlib import Path
import subprocess
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]/'web'/'assets'
base=cv2.imread(str(ROOT/'kiara.webp'))
h,w=base.shape[:2]
y,x=np.mgrid[:h,:w].astype('float32')
def weight(cx,cy,sx,sy): return np.exp(-.5*((x-cx)/sx)**2-.5*((y-cy)/sy)**2)
# Smooth displacement fields with fixed borders. The crop includes a background.
edge=np.minimum(1,np.minimum.reduce([x,w-1-x,y,h-1-y])/16).clip(0,1)
head=weight(206,225,105,145)*edge
hair=weight(70,385,53,128)*edge
shoulder=weight(144,530,100,108)*edge
hand=weight(289,475,43,90)*edge
mouth=weight(266,331,44,17)*edge
eye=weight(305,250,22,11)*edge

def frame(t,kind):
    if kind=='idle':
        p=2*np.pi*t/6
        pulse=np.exp(-.5*((t-2.9)/.10)**2)
        a=np.sin(p); b=np.sin(2*p)
        lift=0
    else:
        a=np.sin(np.pi*t/2.4)**2; b=a
        pulse=np.exp(-.5*((t-1.1)/.10)**2)
        lift=a
    dx=1.2*a*head+2.1*b*hair+.9*a*hand
    dy=.8*b*head+1.9*a*shoulder-2.0*lift*hand-.8*lift*mouth
    # Compress the visible eye vertically with a smooth inverse deformation.
    # This is a stylized blink; not a new fully reconstructed eyelid.
    dy+=1.65*pulse*(y-250)*eye
    return cv2.remap(base,(x-dx).astype(np.float32),(y-dy+3.3*pulse*(y-250)*eye).astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT_101)

def render(kind,duration):
    fps=30; out=ROOT/f'kiara-{kind}.webm'
    cmd=['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pixel_format','bgr24','-video_size',f'{w}x{h}','-framerate',str(fps),'-i','-','-an','-c:v','libvpx-vp9','-pix_fmt','yuv420p','-crf','27','-b:v','0','-deadline','good','-cpu-used','4',str(out)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(round(duration*fps)): proc.stdin.write(frame(i/fps,kind).tobytes())
        proc.stdin.close()
        if proc.wait(): raise RuntimeError('FFmpeg failed')
if __name__=='__main__':
    render('idle',6);render('reaction',2.4)
