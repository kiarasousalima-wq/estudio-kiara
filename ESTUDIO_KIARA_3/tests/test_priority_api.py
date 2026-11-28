import base64,json,io,threading,tempfile,unittest
from datetime import datetime
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from kiara3.core import TZ
from kiara3.server import KiaraServer
from kiara3.storage import Store
class PriorityAPI(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'k.db');self.server=KiaraServer(('127.0.0.1',0),self.s,{'sources':[],'obs':{}});self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join();self.s.close();self.tmp.cleanup()
 def req(self,path,data=None,token=True):
  h={};body=None
  if data is not None:
   body=json.dumps(data).encode();h={'Content-Type':'application/json','X-Kiara-Token':self.server.token if token else 'invalid'}
  return json.load(urlopen(Request(f'http://127.0.0.1:{self.server.server_port}'+path,data=body,headers=h),timeout=10))
 def test_prediction_import_register_confirmation_and_public_state(self):
  e=self.req('/api/events',{'game':'rio','draw_at':datetime.now(TZ).isoformat(),'label':'Ensaio7'})['id']
  parsed=self.req('/api/palpites/parse',{'text':'Milhares: 0001\nDezenas: 01'})
  self.req('/api/palpites/save',{'event_id':e,'items':parsed['items']})
  self.req('/api/settings',{'key':'publishing','value':True})
  prizes=['0001','0002','0003','0004','0005','0006','558']
  for source in ('site-a','site-b'):self.req('/api/observations',{'event_id':e,'source_id':source,'prizes':prizes})
  state=self.req('/api/state');self.assertEqual(state['events'][0]['verification']['confirmed_count'],7);self.assertTrue(state['palpites'][0]['bingo'])
  self.req('/api/palpites/visibility',{'event_id':e,'visible':False});self.assertEqual(self.req('/api/state')['palpites'],[])
 def test_capture_and_pdf_routes_require_token_and_reject_bad_media(self):
  with self.assertRaises(HTTPError) as e:self.req('/api/capture',{'kind':'image','payload':'AA=='},False)
  self.assertEqual(e.exception.code,403)
  with self.assertRaises(HTTPError) as e:self.req('/api/palpites/parse',{'pdf':base64.b64encode(b'not PDF').decode()})
  self.assertEqual(e.exception.code,400)
  self.assertIn('image',self.req('/api/capture/status'))
 def test_actual_pdf_extraction(self):
  try:from reportlab.pdfgen import canvas
  except ImportError:self.skipTest('reportlab apenas para gerar fixture')
  b=io.BytesIO();c=canvas.Canvas(b);c.drawString(72,720,'Milhares: 0001 4825');c.drawString(72,690,'Centenas: 825');c.save()
  result=self.req('/api/palpites/parse',{'pdf':base64.b64encode(b.getvalue()).decode()})
  self.assertIn({'kind':'milhar','value':'0001'},result['items']);self.assertIn({'kind':'centena','value':'825'},result['items'])
