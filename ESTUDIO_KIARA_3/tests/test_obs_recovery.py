"""OBS scene recovery is checked independently of the local transport tests."""
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import threading
from kiara3.obs_coordinator import ObsCoordinator
from kiara3.server import KiaraServer

class OBSRecoveryTests(unittest.TestCase):
 def build(self,manual=None,enabled=True,connected=True):
  clock=[0];obs=SimpleNamespace(config={'scene_map':{'espera':'Espera'}},_enabled=enabled,current='Outra',switches=[],checks=0,connected=connected)
  def status():
   obs.checks+=1
   return {'connected':obs.connected,'scene':obs.current,'error':'OBS desligado' if not obs.connected else None}
  def scene(name):
   if not obs.connected:raise RuntimeError('OBS desligado')
   obs.current=name;obs.switches.append(name)
  obs.status=status;obs.scene=scene
  class Stop:
   def is_set(self):return clock[0]>=12
   def wait(self,seconds):
    clock[0]+=seconds
    if clock[0]==2:obs.current='Outra após reinício'
  store=SimpleNamespace(lock=threading.RLock(),events=lambda **kw:[],setting=lambda key:key=='publishing',focus_game=lambda:'auto',screen_mode=lambda:'auto')
  server=SimpleNamespace(obs=obs,stop_event=Stop(),store=store,obs_manual_scene=manual,obs_sync_status={})
  server.obs_coordinator=ObsCoordinator(server)
  return server,clock
 def test_same_phase_rechecks_and_recovers_scene_after_restart(self):
  server,clock=self.build()
  with patch('kiara3.server.time',SimpleNamespace(monotonic=lambda:clock[0]),create=True):KiaraServer._sync_scenes(server)
  self.assertEqual(server.obs.current,'Espera')
  self.assertEqual(server.obs.switches,['Espera','Espera'])
  self.assertEqual(server.obs_sync_status['status'],'ok')
  self.assertLessEqual(server.obs.checks,4,'Only periodic verification and post-change readback')
 def test_connection_failure_is_not_reported_as_ok(self):
  server,clock=self.build(connected=False)
  with patch('kiara3.server.time',SimpleNamespace(monotonic=lambda:clock[0]),create=True):KiaraServer._sync_scenes(server)
  self.assertEqual(server.obs_sync_status['status'],'falha')
  self.assertFalse(server.obs.switches)
 def test_manual_or_disconnected_control_never_overridden(self):
  for params in ({'manual':'Manual'},{'enabled':False}):
   with self.subTest(params=params):
    server,clock=self.build(**params)
    with patch('kiara3.server.time',SimpleNamespace(monotonic=lambda:clock[0]),create=True):KiaraServer._sync_scenes(server)
    self.assertEqual(server.obs.checks,0);self.assertFalse(server.obs.switches)

class OBSLegacyConfigTests(unittest.TestCase):
 def test_local_root_url_from_previous_versions_can_start(self):
  from kiara3.obs import OBS
  for address in ('ws://127.0.0.1:4455/','ws://localhost:4455/','ws://[::1]:4455/'):
   try:obs=OBS({'url':address})
   except ValueError as exc:self.fail('Configuração local legada equivalente recusada: '+str(exc))
   self.assertEqual(obs.config['url'],address[:-1])
  for address in ('ws://127.0.0.1:4455//','ws://localhost:4455/evil','ws://localhost:4455/?secret=1'):
   with self.assertRaises(ValueError):OBS({'url':address})
