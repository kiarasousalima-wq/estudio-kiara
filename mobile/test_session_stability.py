import copy, unittest, http.client
from email.message import Message
from unittest.mock import patch
from types import SimpleNamespace
from http.server import HTTPServer, BaseHTTPRequestHandler
from rota_sessao import RouteSession
from session_stability import StableRouteSession,ts_json_utf8
from persistent_console import serve_persistent

HOST='lab.example.ts.net'
LOGIN='test@example.invalid'
BASE={'TCP':{'8444':{'HTTPS':True}},'Web':{HOST+':8444':{'Handlers':{'/':{'Proxy':'http://127.0.0.1:18793'}}}}}

class Stability(unittest.TestCase):
    def setUp(self):
        self.now=0;self.cfg=copy.deepcopy(BASE);self.fail=False;self.reasons=[]
    def config(self):
        if self.fail:raise TimeoutError()
        return self.cfg
    def new(self,cls=StableRouteSession):
        kw={'clock':lambda:self.now,'enabled':True}
        if cls is StableRouteSession:kw['report']=self.reasons.append
        self.s=cls(LOGIN,HOST,self.config,**kw);self.key=self.s.issue();self.lab=self.s._session._lab
    def call(self,path='estado',body=None,key=None,login=LOGIN):
        h=Message();h['Tailscale-User-Login']=login;h['Authorization']='Bearer '+(self.key if key is None else key)
        return self.s.dispatch(h,'127.0.0.1','/ensaio/'+path,body or {})
    def prepare(self):
        c,b=self.call('preparar',{'action':'ativar_emergencia'});self.assertEqual(c,200)
        return {'action':'ativar_emergencia','confirmation':b['confirmation']}
    def test_original_transient_revokes_key(self):
        self.new(RouteSession);self.assertEqual(self.call()[0],200)
        self.fail=True;self.assertEqual(self.call()[0],403)
        self.fail=False;self.assertEqual(self.call()[0],403)
    def test_20_recoveries_same_valid_key(self):
        self.new()
        for i in range(20):
            self.fail=True;self.assertEqual(self.call()[0],503)
            self.fail=False;self.assertEqual(self.call()[0],200)
        self.assertEqual(self.lab.backend.calls,0)
    def test_transient_invalidates_ticket(self):
        self.new();t=self.prepare();self.fail=True
        self.assertEqual(self.call('confirmar',t)[0],503)
        self.fail=False;self.assertEqual(self.call()[0],200)
        self.assertEqual(self.call('confirmar',t)[0],409);self.assertEqual(self.lab.backend.calls,0)
        t=self.prepare();self.assertEqual(self.call('confirmar',t)[0],200)
        self.assertEqual(self.call('confirmar',t)[0],409);self.assertEqual(self.lab.backend.calls,1)
    def test_unsafe_route_revokes(self):
        self.new();t=self.prepare();self.cfg['AllowFunnel']={HOST+':8444':True}
        self.assertEqual(self.call('confirmar',t)[0],403)
        self.cfg=copy.deepcopy(BASE);self.assertEqual(self.call()[0],403)
        old=self.key;self.key=self.s.issue();self.assertEqual(self.call(key=old)[0],403)
        self.assertEqual(self.call()[0],200);self.assertEqual(self.call('confirmar',t)[0],409)
    def test_expiry_and_rotation_without_recreate(self):
        self.new();t=self.prepare();self.now=301
        self.assertEqual(self.call()[0],403)
        old=self.key;self.key=self.s.issue()
        self.assertEqual(self.call(key=old)[0],403);self.assertEqual(self.call()[0],200)
        self.assertEqual(self.call('confirmar',t)[0],409);self.assertEqual(self.lab.backend.calls,0)
    def test_wrong_identity_and_key(self):
        self.new();self.assertEqual(self.call(login='other@example.invalid')[0],403)
        self.assertEqual(self.call(key='x'*43)[0],403);self.assertEqual(self.call()[0],200)
    def test_utf8_stdout_localized_stderr(self):
        with patch('session_stability.subprocess.run',return_value=SimpleNamespace(stdout=b'{"BackendState":"Running"}',stderr=b'\xe4')) as run:
            self.assertEqual(ts_json_utf8('status','--json'),{'BackendState':'Running'})
            self.assertNotIn('text',run.call_args.kwargs)
    def test_malformed_json_fails_closed(self):
        with patch('session_stability.subprocess.run',return_value=SimpleNamespace(stdout=b'\xe4')):
            with self.assertRaises(UnicodeError):ts_json_utf8('status','--json')
    def test_console_keeps_same_server_after_expiry_and_rotates(self):
        self.new();old=self.key;route=self.s
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                code,_=route.dispatch(self.headers,'127.0.0.1','/ensaio/estado',{})
                self.send_response(code);self.end_headers()
            def log_message(self,*args):pass
        server=HTTPServer(('127.0.0.1',0),Handler)
        messages=[];calls=[]
        candidate=SimpleNamespace(ingress=server,route=route,process=SimpleNamespace(poll=lambda:None))
        def request(key):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=2)
            try:
                conn.request('GET','/ensaio/estado',headers={'Authorization':'Bearer '+key,'Tailscale-User-Login':LOGIN})
                resp=conn.getresponse();resp.read();return resp.status
            finally:conn.close()
        def read(_):
            calls.append(1)
            if len(calls)==1:
                self.assertEqual(request(old),200);self.now=301
                self.assertEqual(request(old),403);return ''
            new=messages[-1].rsplit(' ',1)[-1]
            self.assertNotEqual(new,old);self.assertEqual(request(old),403);self.assertEqual(request(new),200)
            return 'S'
        try:serve_persistent(candidate,HOST,old,read=read,write=lambda x,**kw:messages.append(x))
        finally:server.server_close()
        self.assertEqual(len(calls),2);self.assertFalse(route._admitted)
    def test_no_secret_in_diagnostics(self):
        self.new();self.call();self.fail=True;self.call();self.fail=False;self.call(key='x'*43)
        self.assertNotIn(self.key,repr(self.reasons));self.assertNotIn(LOGIN,repr(self.reasons));self.assertNotIn(HOST,repr(self.reasons))

if __name__=='__main__':unittest.main(verbosity=2)
