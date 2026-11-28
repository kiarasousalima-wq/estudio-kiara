"""Local recognition of authorized, operator-selected material. Never publishes."""
import csv, io, os, re, shutil, subprocess, tempfile, unicodedata, wave, threading, importlib.util
from pathlib import Path
from voice_setup import model_files_ok

class RecognitionError(ValueError): pass

ORDINALS={name:i for i,name in enumerate(('primeiro','segundo','terceiro','quarto','quinto','sexto','setimo','oitavo','nono','decimo'),1)}
DIGITS=dict(zip(('zero','um','dois','tres','quatro','cinco','seis','sete','oito','nove'),'0123456789'))
DIGITS.update({'uma':'1','duas':'2','meia':'6'})

def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD',text.lower()) if unicodedata.category(c)!='Mn')

def parse_rows(text,slots,digits):
    rows={}
    for line in normalize(text).splitlines():
        line=line.strip()
        if not line: continue
        match=re.fullmatch(r'(\d{1,2}|[a-z]+)\s*(?:[º°ªo.]\s*)?\s*premio\s*[:=,-]?\s*(.+?)\s*[.!]?',line)
        if not match: raise RecognitionError('Linha sem posição explícita ou formato ambíguo: '+line[:100])
        pos=match[1]; position=int(pos) if pos.isascii() and pos.isdigit() else ORDINALS.get(pos,0)
        raw=match[2].strip()
        if re.fullmatch(r'[0-9]+',raw): number=raw
        else:
            tokens=raw.split()
            if not tokens or not all(t in DIGITS or re.fullmatch('[0-9]',t) for t in tokens):
                raise RecognitionError('Número ambíguo. Confira o material original.')
            number=''.join(DIGITS.get(t,t) for t in tokens)
        if not 1<=position<=slots or len(number)!=digits: raise RecognitionError('Posição ou quantidade de dígitos incompatível com a sessão.')
        if position in rows and rows[position]!=number: raise RecognitionError('Duas leituras diferentes para a mesma posição.')
        rows[position]=number
    if not rows: raise RecognitionError('Nenhuma posição reconhecida.')
    return rows

def candidates(text,slots,digits):
    return [{'position':p,'number':n} for p,n in parse_rows(text,slots,digits).items()]

def tesseract_path():
    found=shutil.which('tesseract')
    if found: return found
    for root in (os.environ.get('ProgramFiles'),os.environ.get('ProgramFiles(x86)')):
        if root:
            f=Path(root)/'Tesseract-OCR'/'tesseract.exe'
            if f.is_file(): return str(f)
    return None

def scan_image(raw,slots,digits):
    from PIL import Image, ImageOps, UnidentifiedImageError
    if len(raw)>8*1024*1024: raise RecognitionError('Imagem acima de 8 MiB.')
    engine=tesseract_path()
    if not engine: raise RecognitionError('Tesseract não encontrado. Consulte LEIA_RECONHECIMENTO.txt.')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('PNG','JPEG') or im.width*im.height>12_000_000: raise RecognitionError('Use PNG/JPEG com até 12 megapixels.')
            clean=ImageOps.autocontrast(ImageOps.grayscale(im))
            if clean.height<100: clean=clean.resize((clean.width*2,clean.height*2))
            buf=io.BytesIO(); clean.save(buf,format='PNG')
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc: raise RecognitionError('Imagem inválida.') from exc
    try:
        r=subprocess.run([engine,'stdin','stdout','-l','eng','--psm','6','tsv'],input=buf.getvalue(),capture_output=True,timeout=12,check=True)
    except (OSError,subprocess.SubprocessError) as exc: raise RecognitionError('Falha ou demora excessiva no Tesseract.') from exc
    lines={}; scores=[]
    for row in csv.DictReader(io.StringIO(r.stdout.decode('utf-8',errors='replace')),delimiter='\t'):
        word=(row.get('text') or '').strip()
        if not word: continue
        score=float(row['conf']); scores.append(score)
        key=tuple(row[k] for k in ('block_num','par_num','line_num'))
        lines.setdefault(key,[]).append(word)
    text='\n'.join(' '.join(words) for words in lines.values())
    if not scores or min(scores)<60: raise RecognitionError('Leitura visual insuficiente. Recorte a posição e tente novamente.')
    return {'text':text,'min_word_confidence':round(min(scores),1),'candidates':candidates(text,slots,digits),'engine':'Tesseract','requires_review':True}

MODEL_DIR=Path(__file__).resolve().parent/'modelos'/'whisper'
_audio_lock=threading.Lock()
_model=None

def audio_ready():
    return bool(importlib.util.find_spec('faster_whisper') and model_files_ok(MODEL_DIR))

def transcribe_audio(raw,slots,digits):
    global _model
    if len(raw)>8*1024*1024: raise RecognitionError('Áudio acima de 8 MiB.')
    try:
        with wave.open(io.BytesIO(raw),'rb') as f:
            if f.getframerate()<=0 or not 0<f.getnframes()/f.getframerate()<=30: raise RecognitionError('Use trechos WAV de até 30 segundos.')
            if f.getnchannels() not in (1,2) or f.getsampwidth()!=2 or not 8000<=f.getframerate()<=48000: raise RecognitionError('Use WAV PCM 16 bits, mono/estéreo, 8–48 kHz.')
    except (wave.Error,EOFError) as exc: raise RecognitionError('Áudio WAV PCM inválido.') from exc
    if not audio_ready(): raise RecognitionError('Motor de voz indisponível. Instale o componente opcional e um modelo local autorizado.')
    if not _audio_lock.acquire(blocking=False): raise RecognitionError('Reconhecimento de voz ocupado.')
    try:
        from faster_whisper import WhisperModel
        if _model is None: _model=WhisperModel(str(MODEL_DIR),device='cpu',compute_type='int8',local_files_only=True,cpu_threads=2)
        segments,_=_model.transcribe(io.BytesIO(raw),language='pt',beam_size=1,condition_on_previous_text=False,vad_filter=True,temperature=0)
        text='\n'.join(s.text.strip() for s in segments)
    except Exception as exc: raise RecognitionError('Falha no motor de voz local: '+type(exc).__name__) from exc
    finally: _audio_lock.release()
    try: found=candidates(text,slots,digits); warning=None
    except RecognitionError as exc: found=[]; warning=str(exc)
    return {'text':text,'candidates':found,'engine':'Faster Whisper (experimental)','warning':warning,'requires_review':True}
