"""Functional boundaries for new control-panel APIs, using an isolated database."""
import base64
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from kiara3.server import KiaraServer
from kiara3.storage import Store

class CentralIntegration(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=Store(self.root/'test.sqlite3')
  self.server=KiaraServer(('127.0.0.1',0),self.store,{'sources':[],'obs':{}})
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join();self.store.close();self.tmp.cleanup()
 def req(self,path,data=None,token=True):
  headers={};raw=None
  if data is not None:raw=json.dumps(data).encode();headers={'Content-Type':'application/json','X-Kiara-Token':self.server.token if token else 'wrong'}
  with urlopen(Request(f'http://127.0.0.1:{self.server.server_port}'+path,data=raw,headers=headers),timeout=15) as r:return json.load(r)
 def test_lab_real_png_has_expected_comparison_and_no_draw_writes(self):
  from PIL import Image,ImageDraw,ImageFont
  import shutil
  if not shutil.which('tesseract'):self.skipTest('Tesseract indisponível neste executor')
  im=Image.new('RGB',(1000,180),'white');draw=ImageDraw.Draw(im)
  font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',48)
  draw.text((30,40),'1 premio 0001',font=font,fill='black');b=io.BytesIO();im.save(b,format='PNG')
  before=self.store.events(limit=None);audit=self.store.audit()
  out=self.req('/api/capture/test',{'kind':'ocr','payload':base64.b64encode(b.getvalue()).decode(),'expected':[{'position':1,'number':'0001'}]})
  self.assertTrue(out['comparison']['pass'],out);self.assertFalse(out['evidence']['live_validated'])
  self.assertEqual(self.store.events(limit=None),before);self.assertEqual(self.store.audit(),audit)
 def test_production_persistence_music_roundtrip_and_token(self):
  data={'layout':{'theme':'glass','fontScale':1.2}}
  with self.assertRaises(HTTPError) as e:self.req('/api/production',data,False)
  self.assertEqual(e.exception.code,403)
  self.req('/api/production',data);self.assertEqual(self.req('/api/production')['layout']['theme'],'glass')
  import wave
  out=io.BytesIO()
  with wave.open(out,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\x00\x00'*800)
  raw=out.getvalue();track=self.req('/api/music',{'name':'Teste autorizado.wav','payload':base64.b64encode(raw).decode()})
  self.assertEqual(len(self.req('/api/music')['items']),1)
  with urlopen(f'http://127.0.0.1:{self.server.server_port}'+track['url']) as r:self.assertEqual(r.read(),raw)
  with self.assertRaises(HTTPError) as e:self.req('/api/music',{'name':'x.wav','payload':'AA=='})
  self.assertEqual(e.exception.code,400)
 def test_panel_areas_are_separate_and_link_real_modules(self):
  with urlopen(f'http://127.0.0.1:{self.server.server_port}/painel') as r:html=r.read().decode()
  for area in ('live','palpites','captura','laboratorio','obs','producao','sistema'):self.assertIn('id="panel-'+area+'"',html)
  self.assertIn('id="recognition-lab-panel"',html);self.assertIn('id="obs-connection-panel"',html)
  self.assertIn('preview=1',html)
