import os,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet
from kiara3.obs import OBS
from kiara3.obs_credentials import OBSCredentials

class Protector:
 def __init__(self):self.f=Fernet(Fernet.generate_key())
 def protect(self,b):return self.f.encrypt(b)
 def unprotect(self,b):return self.f.decrypt(b)

class CredentialTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.p=Protector();self.env=patch.dict(os.environ,{'KIARA_OBS_PASSWORD':''});self.env.start()
  self.obs=OBS({});self.obs.configure({'password':'fixture-secret-8f3'});self.v=OBSCredentials(self.root,self.obs,self.p)
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def save(self):
  with patch.object(self.obs,'status',return_value={'connected':True,'streaming':False}):self.v.remember()
 def test_default_off(self):self.assertFalse(self.v.path.exists());self.assertFalse(self.v.saved)
 def test_restore(self):
  self.save();self.assertNotIn(b'fixture-secret-8f3',self.v.path.read_bytes());fresh=OBS({});v=OBSCredentials(self.root,fresh,self.p);self.assertTrue(v.saved);self.assertEqual(fresh._password,'fixture-secret-8f3');self.assertNotIn('fixture-secret',json.dumps(v.status()))
 def test_forget(self):
  self.save();self.v.forget();self.assertFalse(self.v.path.exists());fresh=OBS({});self.assertFalse(OBSCredentials(self.root,fresh,self.p).saved);self.assertIsNone(fresh._password)
 def test_endpoint_changed(self):
  self.save();fresh=OBS({'port':4456});v=OBSCredentials(self.root,fresh,self.p);self.assertTrue(v.fault);self.assertIsNone(fresh._password)
 def test_wrong_user(self):
  self.save();fresh=OBS({});v=OBSCredentials(self.root,fresh,Protector());self.assertTrue(v.fault);self.assertIsNone(fresh._password)
 def test_corrupt(self):
  self.v.path.write_bytes(b'bad');fresh=OBS({});v=OBSCredentials(self.root,fresh,self.p);self.assertTrue(v.fault);self.assertIsNone(fresh._password)
 def test_no_connection_or_streaming(self):
  for status in ({'connected':False,'streaming':False},{'connected':True,'streaming':True}):
   with patch.object(self.obs,'status',return_value=status),self.assertRaises(ValueError):self.v.remember()
  self.assertFalse(self.v.path.exists())
 def test_no_password(self):
  self.obs._password=None
  with self.assertRaises(ValueError):self.v.remember()
 def test_environment_precedence(self):
  self.save();fresh=OBS({})
  with patch.dict(os.environ,{'KIARA_OBS_PASSWORD':'explicit-env'}):v=OBSCredentials(self.root,fresh,self.p)
  self.assertTrue(v.saved);self.assertIsNone(fresh._password)
 def test_protection_failure(self):
  with patch.object(self.obs,'status',return_value={'connected':True,'streaming':False}),patch.object(self.p,'protect',side_effect=RuntimeError('fixture-secret-8f3')):
   with self.assertRaisesRegex(RuntimeError,'Não foi possível proteger') as e:self.v.remember()
  self.assertNotIn('fixture-secret',str(e.exception));self.assertEqual(self.obs._password,'fixture-secret-8f3');self.assertFalse(self.v.path.exists());self.assertTrue(self.v.fault)
 @unittest.skipUnless(os.name=='nt','Windows DPAPI required')
 def test_native_dpapi(self):
  self.v=OBSCredentials(self.root,self.obs);self.save();fresh=OBS({});v=OBSCredentials(self.root,fresh);self.assertTrue(v.saved);self.assertEqual(fresh._password,'fixture-secret-8f3');self.assertNotIn(b'fixture-secret-8f3',v.path.read_bytes());v.forget();self.assertFalse(v.path.exists())
if __name__=='__main__':unittest.main(verbosity=2)
