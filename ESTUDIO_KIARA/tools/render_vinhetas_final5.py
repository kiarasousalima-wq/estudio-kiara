"""Five-second silent motion graphics. Optional rebuild: Pillow, numpy, FFmpeg, Lato fonts."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import os, math, subprocess, tempfile
ROOT=Path(__file__).resolve().parents[1]
W,H=1920,1080
FONTS=Path(os.environ.get('KIARA_FONT_DIR','/usr/share/fonts/truetype/lato'))
def font(sz,style='Black'): return ImageFont.truetype(str(FONTS/f'Lato-{style}.ttf'),sz)
def title(layer, xy, words, size, top, bottom):
    mask=Image.new('L',(W,H)); d=ImageDraw.Draw(mask); d.text(xy,words,font=font(size),fill=255,anchor='lt',stroke_width=0)
    box=mask.getbbox(); y0,y1=box[1],box[3]; shadow=Image.new('RGBA',(W,H),(0,0,0,0)); shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(9)).point(lambda p:int(p*.8))); layer.alpha_composite(shadow,(3,9))
    grad=Image.new('RGBA',(W,H)); g=ImageDraw.Draw(grad)
    for y in range(y0,y1):
        t=(y-y0)/max(1,y1-y0-1); c=tuple(round(a+(b-a)*t) for a,b in zip(top,bottom));g.line((0,y,W,y),fill=c+(255,))
    grad.putalpha(mask);layer.alpha_composite(grad)
def background(path):
    yy,xx=np.mgrid[0:H,0:W].astype(np.float32); x=xx/W;y=yy/H
    light=np.exp(-((x-.23)**2/.045+(y-.42)**2/.37)); pink=np.exp(-((x-.90)**2/.11+(y-.09)**2/.19)); floor=np.exp(-((y-.94)**2/.004))
    bands=(.5+.5*np.cos((x*.9+y*.30)*math.pi*22))**13
    arr=np.stack([18+78*light+63*pink+30*floor+10*bands,3+5*light+7*pink+5*floor,23+55*light+38*pink+17*floor+9*bands],-1).clip(0,255).astype('uint8')
    im=Image.fromarray(arr).convert('RGBA');glow=Image.new('RGBA',(W,H)); d=ImageDraw.Draw(glow)
    for i in range(4):
        d.arc((-240+i*65,-410+i*50,1130+i*90,1530+i*25),-55,92,fill=(255,24,146,175-i*32),width=5)
    d.rounded_rectangle((64,63,572,1017),50,outline=(255,27,151,220),width=20)
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(18)));im.alpha_composite(glow)
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((65,64,571,1016),50,fill='#1e0822',outline='#f4bb5c',width=7)
    d.rounded_rectangle((75,74,561,1006),43,outline='#ffe2a3',width=2)
    d.line((640,160,640,930),fill='#ee489e',width=2)
    d.line((680,144,1825,144),fill='#6f2c55',width=2)
    d.line((680,943,1825,943),fill='#6f2c55',width=2)
    for x in range(680,1826,26):
        if x%3: d.line((x,943,x+7,943),fill='#e9b85e',width=2)
    # small framing accents
    for x,y,s in [(680,144,1),(1825,144,-1),(680,943,1),(1825,943,-1)]:
        d.line((x,y,x+54*s,y),fill='#f6d28c',width=5)
    im.convert('RGB').save(path)
def text_layer(name,path):
    im=Image.new('RGBA',(W,H));d=ImageDraw.Draw(im)
    d.rounded_rectangle((700,191,1020,249),29,fill='#431236',outline='#f4bc68',width=2)
    d.ellipse((724,211,740,227),fill='#ff66ae');d.text((760,219),'ENSAIO VISUAL',font=font(26,'Bold'),fill='#ffdfb0',anchor='lm')
    title(im,(694,288),'KIARA',190,(255,244,189),(215,126,34))
    d=ImageDraw.Draw(im); d.text((1315,384),'AO VIVO',font=font(66),fill='#fff2f9',anchor='lm')
    d.line((700,512,1765,512),fill='#df9552',width=3);d.line((700,512,1000,512),fill='#ffdc8b',width=6)
    headline,sub=('BEM-VINDOS!','Acompanhe a próxima sessão.') if name=='abertura' else ('ATÉ A PRÓXIMA!','Obrigada pela companhia.')
    d.text((700,592),headline,font=font(83),fill='#fff8fb',anchor='lt')
    d.text((703,722),sub,font=font(39,'Bold'),fill='#ecc5de',anchor='lt')
    d.text((703,866),'KIARA  /  INFORMAÇÃO E CLAREZA',font=font(26,'Bold'),fill='#eebf76',anchor='lm')
    im.save(path)
def sweep(path):
    w=310;xx=np.arange(w,dtype=np.float32);g=np.exp(-((xx-w/2)/(w*.17))**2); arr=np.zeros((H,w,4),dtype='uint8');arr[:,:,:3]=[255,174,91];arr[:,:,3]=(g[None,:]*15).astype('uint8');Image.fromarray(arr).save(path)
def main():
    out=ROOT/'web/assets/vinhetas';out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp);bg=t/'bg.png';beam=t/'beam.png';background(bg);sweep(beam)
        for name in ['abertura','encerramento']:
            label=t/'label.png';text_layer(name,label)
            # 2D motion of existing Kiara asset, not newly articulated. Text has an independent entrance and a moving soft reflection.
            filters="[1:v]scale=392:924:force_original_aspect_ratio=decrease,setsar=1[m];[0:v][m]overlay=x=65+(506-overlay_w)/2:y=64+(952-overlay_h)/2[base];[2:v]format=rgba,fade=t=in:st=0.12:d=0.55:alpha=1[txt];[base][txt]overlay=x='34*max(0,1-t/0.75)*max(0,1-t/0.75)':y=0[panel];[panel][3:v]overlay=x='-310+560*t':y=0,fade=t=in:st=0:d=0.25,fade=t=out:st=4.65:d=0.35,format=yuv420p[out]"
            args=['ffmpeg','-y','-v','error','-loop','1','-framerate','30','-i',str(bg),'-stream_loop','-1','-i',str(ROOT/'web/assets/kiara-idle.webm'),'-loop','1','-framerate','30','-i',str(label),'-loop','1','-framerate','30','-i',str(beam),'-filter_complex_threads','2','-filter_complex',filters,'-map','[out]','-an','-t','5','-r','30','-c:v','libx264','-preset','fast','-crf','18','-threads','4','-movflags','+faststart',str(out/f'{name}.mp4')];subprocess.run(args,check=True)
if __name__=='__main__':main()
