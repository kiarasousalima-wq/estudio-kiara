"""Approved local illustration media, separate from the data pipeline."""
import io, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageStat, UnidentifiedImageError
from fastapi import HTTPException
from historical import NAMES

LIMIT=8*1024*1024

def target(root,group,kind):
    if not 1<=group<=25 or kind not in ('png','webm'): raise HTTPException(422,'Grupo ou formato inválido.')
    return root/f'{group:02d}.{kind}'

def asset(root,group,kind):
    p=target(root,group,kind)
    try: stamp=p.stat().st_mtime_ns
    except FileNotFoundError: return None
    return f'/media/animals/{group}/{kind}?v={stamp}'

def row(root,group):
    return {'group':group,'name':NAMES[group-1],'poster':asset(root,group,'png'),'video':asset(root,group,'webm')}

def catalog(root): return [row(root,i) for i in range(1,26)]

def validate_png(raw):
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format!='PNG' or getattr(im,'n_frames',1)!=1 or not all(128<=n<=2048 for n in im.size): raise ValueError('PNG estático de 128 a 2048 pixels por lado.')
            im.load(); lo,hi=im.convert('RGBA').getchannel('A').getextrema()
            if lo==255 or hi==0: raise ValueError('PNG precisa de fundo transparente e conteúdo visível.')
    except (OSError,ValueError,Image.DecompressionBombError) as e: raise HTTPException(422,f'Imagem inválida: {e}') from e

def validate_webm(path,raw):
    if not raw.startswith(b'\x1a\x45\xdf\xa3'): raise HTTPException(422,'WebM inválido.')
    probe=shutil.which('ffprobe'); ffmpeg=shutil.which('ffmpeg')
    if not probe or not ffmpeg: raise HTTPException(503,'Instale FFmpeg e FFprobe no PATH para conferir vídeos.')
    try:
        r=subprocess.run([probe,'-v','error','-show_streams','-show_format','-of','json',str(path)],capture_output=True,check=True,timeout=15)
        info=json.loads(r.stdout); streams=info['streams']; fmt=info['format']; v=streams[0]
        if len(streams)!=1 or v['codec_type']!='video' or v['codec_name']!='vp9' or 'webm' not in fmt['format_name'] or str(v.get('tags',{}).get('alpha_mode'))!='1': raise ValueError('Use WebM VP9 com transparência, sem áudio.')
        if not all(128<=v[k]<=1080 for k in ('width','height')) or not 1<=float(fmt['duration'])<=15: raise ValueError('Vídeo de 1 a 15 segundos, 128 a 1080 pixels por lado.')
        # Sample the entire clip at 4 fps, bounded to 61 small decoded frames.
        # This is a technical screening, not a guarantee of artistic motion.
        out=subprocess.run([ffmpeg,'-v','error','-c:v','libvpx-vp9','-i',str(path),'-an','-frames:v','61','-vf','fps=4,scale=128:128,format=rgba','-f','rawvideo','-pix_fmt','rgba','-'],capture_output=True,check=True,timeout=25).stdout
        size=128*128*4
        if len(out)%size or not 2<=len(out)//size<=61: raise ValueError('Não foi possível decodificar as amostras do vídeo.')
        first=None; moved=False
        for start in range(0,len(out),size):
            frame=Image.frombytes('RGBA',(128,128),out[start:start+size])
            alpha=frame.getchannel('A'); lo,hi=alpha.getextrema()
            if lo==255 or hi==0: raise ValueError('Todas as amostras precisam de transparência e conteúdo visível.')
            # Ignore invisible RGB differences; include the alpha itself in motion.
            visible=Image.new('RGB',frame.size); visible.paste(frame,mask=alpha)
            visible.putalpha(alpha)
            if first is None: first=visible
            elif max(ImageStat.Stat(ImageChops.difference(first,visible)).mean)>=0.35: moved=True
        if not moved: raise ValueError('Movimento visível insuficiente nas amostras. Confira o clipe; use PNG para imagens estáticas.')
    except (subprocess.SubprocessError,ValueError,KeyError,IndexError,TypeError,OSError) as e: raise HTTPException(422,f'Vídeo inválido ou incompatível: {e}') from e

def save(root,group,kind,raw):
    p=target(root,group,kind)
    if not raw or len(raw)>LIMIT: raise HTTPException(422,'Arquivo vazio ou acima de 8 MiB.')
    if kind=='png': validate_png(raw)
    with tempfile.NamedTemporaryFile(dir=root,suffix='.'+kind,delete=False) as f:
        temp=Path(f.name); f.write(raw)
    try:
        if kind=='webm': validate_webm(temp,raw)
        os.replace(temp,p)
    finally: temp.unlink(missing_ok=True)
    return row(root,group)

def selection(root,view):
    if view.get('scene')!='results':return None
    items=[]
    for p in view.get('panels',[]):
        event=p['event']; label=event['label']
        if event['digits']!=4 or not re.match(r'^(RIO|LOOK)(?:\b|_)',label.strip(),re.I): continue
        for e in p['entries']:
            if e['position']==1 and e['status'] in ('confirmado','corrigido') and e.get('verification')!='conflict' and re.fullmatch(r'[0-9]{4}',e['number']):
                items.append((e.get('updated',''),event['id'],label,e['number']))
    if not items:return None
    _,_,label,n=max(items); group=((int(n[-2:])-1)%100)//4+1
    return {**row(root,group),'label':label,'number':n}
