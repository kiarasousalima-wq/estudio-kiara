"""Render silent graphic idents using supplied Kiara art; needs Pillow and FFmpeg.
Set KIARA_FONT_DIR to a directory containing Lato-Black.ttf and Lato-Bold.ttf.
No font files are redistributed. The finished MP4s are bundled.
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, os, subprocess, tempfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'web/assets/vinhetas'
FONT=Path(os.environ.get('KIARA_FONT_DIR','/usr/share/fonts/truetype/lato'))
W,H=1920,1080

def font(size, heavy=True):
    return ImageFont.truetype(str(FONT/('Lato-Black.ttf' if heavy else 'Lato-Bold.ttf')),size)

def text(draw,xy,content,size,color,heavy=True):
    draw.text(xy,content,font=font(size,heavy),fill=color,anchor='lm')

def backdrop(name,headline,sub,path):
    im=Image.new('RGB',(W,H)); d=ImageDraw.Draw(im)
    # diagonal gradients and rays with softened luminous accents
    for y in range(H):
        k=y/(H-1); d.line((0,y,W,y),fill=(int(81+48*k),int(5+7*k),int(68+30*k)))
    ray=Image.new('RGBA',(W,H)); r=ImageDraw.Draw(ray)
    for i in range(-3,9):
        x=i*305; r.polygon([(x,0),(x+45,0),(x-520,H),(x-565,H)],fill=(245,28,143,33 if i%2 else 57))
    r.polygon([(0,0),(270,0),(0,270)],fill=(255,185,51,255)); r.polygon([(W,H),(W-285,H),(W,H-285)],fill=(255,185,51,255))
    im=Image.alpha_composite(im.convert('RGBA'),ray)
    light=Image.new('RGBA',(W,H)); l=ImageDraw.Draw(light);l.ellipse((430,10,1990,1080),fill=(255,13,146,62));im=Image.alpha_composite(im,light.filter(ImageFilter.GaussianBlur(135)))
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((60,70,568,1010),radius=54,fill='#47042e',outline='#ffcc62',width=7)
    d.rounded_rectangle((619,70,1860,1010),radius=52,fill='#600840',outline='#c83c89',width=3)
    d.rounded_rectangle((661,116,1817,965),radius=38,outline='#ffce67',width=3)
    d.rounded_rectangle((706,170,1125,230),radius=28,fill='#ffcc58')
    text(d,(738,200),'ENSAIO VISUAL',28,'#52103b')
    text(d,(708,325),'KIARA',160,'#ffda70');text(d,(1260,325),'AO VIVO',66,'#fff3f9')
    d.rounded_rectangle((709,426,1760,433),radius=3,fill='#f8c35c')
    text(d,(710,570),headline,76,'#fff6fd')
    text(d,(712,690),sub,37,'#ffd77e',False)
    d.rounded_rectangle((709,827,1760,884),radius=25,fill='#a61d67')
    text(d,(742,856),'INFORMAÇÃO  •  CLAREZA  •  KIARA',30,'#fff4ff',False)
    im.convert('RGB').save(path)

OUT.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    for name,title,sub in [('abertura','BEM-VINDOS!','Acompanhe a próxima sessão.'),('encerramento','ATÉ A PRÓXIMA!','Obrigada pela companhia.')]:
        bg=Path(tmp)/f'{name}.png';backdrop(name,title,sub,bg)
        # 2D mascot already bundled, reused in a fixed frame; no claim of new anatomy.
        cmd=['ffmpeg','-y','-v','error','-loop','1','-framerate','30','-i',str(bg),'-stream_loop','-1','-i',str(ROOT/'web/assets/kiara-idle.webm'),'-filter_complex_threads','2','-filter_complex',"[1:v]scale=390:920:force_original_aspect_ratio=decrease,setsar=1[mascot];[0:v][mascot]overlay=x=60+(508-overlay_w)/2:y=70+(940-overlay_h)/2,drawbox=x=706:y=772:w=1054:h=4:color=0xe3ae50:t=fill,fade=t=in:st=0:d=0.45,fade=t=out:st=4.55:d=0.45,format=yuv420p[out]",'-map','[out]','-an','-t','5','-r','30','-c:v','libx264','-preset','fast','-crf','19','-threads','4','-movflags','+faststart',str(OUT/f'{name}.mp4')]
        subprocess.run(cmd,check=True)
