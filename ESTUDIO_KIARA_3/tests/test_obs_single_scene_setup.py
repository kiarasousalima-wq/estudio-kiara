import json,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from kiara3.server import KiaraServer
from kiara3.storage import Store

class SingleSceneTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  self.path=self.root/'config.json';self.initial={'obs':{'scene_map':{}},'agenda':{'weekly':[]},'sentinel':{'keep':True}};self.path.write_text(json.dumps(self.initial))
  self.store=Store(self.root/'kiara.sqlite3');self.s=KiaraServer(('127.0.0.1',0),self.store,self.initial,self.path)
  self.s.obs.configure({'password':'local-test-password'});self.s.obs_manual_scene='Cena'
  self.status={'connected':True,'streaming':False,'scene':'Cena','scenes':['Cena']}
  self.p=patch.object(self.s.obs,'status',side_effect=lambda:{**self.s.obs._base_status(),**self.status});self.p.start()
  self.scene=patch.object(self.s.obs,'scene',side_effect=AssertionError('No scene switch permitted'));self.scene.start()
  self.worker=threading.Thread(target=self.s.serve_forever,kwargs={'poll_interval':.01},daemon=True);self.worker.start()
 def tearDown(self):
  self.scene.stop();self.p.stop();self.s.shutdown();self.worker.join();self.s.server_close();self.store.close();self.tmp.cleanup()
 def post(self,data=None,token=True):
  r=Request(f'http://127.0.0.1:{self.s.server_port}/api/obs/setup-single-scene',data=json.dumps({'confirm':'USAR CENA UNICA'} if data is None else data).encode(),headers={'Content-Type':'application/json','X-Kiara-Token':self.s.token if token else 'wrong'})
  try:
   with urlopen(r,timeout=5) as f:return f.status,json.load(f)
  except HTTPError as e:return e.code,json.load(e)
 def unchanged(self):
  self.assertEqual(json.loads(self.path.read_text()),self.initial);self.assertEqual(self.s.obs_coordinator.revision,0);self.assertEqual(self.s.obs_manual_scene,'Cena')
 def test_success_persists_only_map(self):
  self.store.set_setting('hold',True)
  code,result=self.post();self.assertEqual(code,200,result);self.assertEqual(set(result['config']['scene_map'].values()),{'Cena'});self.assertEqual(len(result['config']['scene_map']),4)
  conf=json.loads(self.path.read_text());self.assertEqual(conf['sentinel'],self.initial['sentinel']);self.assertEqual(conf['agenda'],self.initial['agenda']);self.assertNotIn('local-test-password',self.path.read_text());self.assertEqual(self.s.obs._password,'local-test-password');self.assertTrue(self.store.setting('hold'));self.assertEqual(self.s.obs_manual_scene,'Cena');self.assertEqual(self.s.obs_coordinator.revision,1)
  self.assertEqual(self.post()[0],400)
 def test_no_token(self):
  self.assertEqual(self.post(token=False)[0],403);self.unchanged()
 def test_no_confirmation(self):
  self.assertEqual(self.post({})[0],400);self.unchanged()
 def test_disconnected(self):
  self.status['connected']=False;self.assertEqual(self.post()[0],400);self.unchanged()
 def test_streaming(self):
  self.status['streaming']=True;self.assertEqual(self.post()[0],400);self.unchanged()
 def test_multiple_scenes(self):
  self.status['scenes']=['Cena','Outra'];self.assertEqual(self.post()[0],400);self.unchanged()
 def test_existing_map(self):
  self.s.obs.configure({'scene_map':{'espera':'Cena'}});self.assertEqual(self.post()[0],400);self.unchanged();self.assertEqual(self.s.obs.config['scene_map']['espera'],'Cena')
 def test_failed_persistence(self):
  with patch('kiara3.server.persist_config',side_effect=OSError('fixture')):
   self.assertEqual(self.post()[0],503)
  self.unchanged();self.assertFalse(any(self.s.obs.config['scene_map'].values()))
if __name__=='__main__':unittest.main(verbosity=2)
