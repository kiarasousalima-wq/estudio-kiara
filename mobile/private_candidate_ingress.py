"""HTTPS ingress reserved for the owned portable OBS candidate."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from rota_sessao import RouteSession
from session_stability import StableRouteSession
from diagnostico import PORT, PUBLIC

def create_private_candidate(session,host,candidate,port=PORT):
    from isolated_candidate import Candidate,OwnedOBS
    if (type(session) not in (RouteSession,StableRouteSession) or not isinstance(candidate,Candidate)
        or candidate.route is not session or session._session._lab.backend is not candidate.backend
        or type(candidate.obs) is not OwnedOBS or candidate.fx.server.obs is not candidate.obs
        or candidate.process.poll() is not None):
        raise TypeError("Candidato portatil obrigatorio")
    if not re.fullmatch(r'[a-z0-9][a-z0-9.-]*\.ts\.net',host) or session._host!=host:
        raise ValueError("DNS incompatível")
    class Handler(BaseHTTPRequestHandler):
        protocol_version="HTTP/1.0"
        def setup(self):
            super().setup();self.connection.settimeout(3)
        def log_message(self,*args):pass
        def reply(self,code,obj):
            raw=json.dumps(obj,ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers();self.wfile.write(raw)
        def route(self,post):
            external={host,f"{host}:{PUBLIC}"}
            hosts=self.headers.get_all("Host") or []
            forwards=self.headers.get_all("X-Forwarded-Host") or []
            proto=self.headers.get_all("X-Forwarded-Proto") or []
            direct=(len(hosts)==1 and hosts[0].lower() in external and
                (not forwards or len(forwards)==1 and forwards[0].lower() in external) and
                (not proto or proto==["https"]))
            rewritten=(hosts in ([f"127.0.0.1:{self.server.server_port}"],[f"localhost:{self.server.server_port}"]) and
                len(forwards)==1 and forwards[0].lower() in external and proto==["https"])
            if (self.client_address[0]!="127.0.0.1" or not (direct or rewritten)
                or self.headers.get_all("Origin") or self.headers.get_all("Transfer-Encoding")):
                return self.reply(403,{"error":"transporte não autorizado"})
            if self.path not in (("/ensaio/preparar","/ensaio/confirmar") if post else ("/ensaio/estado",)):
                return self.reply(404,{"error":"rota inexistente"})
            body={}
            if post:
                if self.headers.get_all("Content-Type")!=["application/json"]:
                    return self.reply(415,{"error":"JSON obrigatório"})
                try:
                    lengths=self.headers.get_all("Content-Length") or []
                    if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,4}",lengths[0]):raise ValueError()
                    n=int(lengths[0])
                    if not 0<n<=1024:return self.reply(413,{"error":"tamanho inválido"})
                    raw=self.rfile.read(n)
                    if len(raw)!=n:raise ValueError()
                    def unique(pairs):
                        obj={}
                        for k,v in pairs:
                            if k in obj:raise ValueError()
                            obj[k]=v
                        return obj
                    def no_constant(_):raise ValueError()
                    body=json.loads(raw.decode("utf-8"),object_pairs_hook=unique,parse_constant=no_constant)
                    if type(body) is not dict:raise ValueError()
                except (ValueError,TimeoutError,RecursionError):
                    return self.reply(400,{"error":"solicitação inválida"})
            elif self.headers.get_all("Content-Length") not in (None,["0"]):
                return self.reply(400,{"error":"GET sem corpo obrigatório"})
            if candidate.process.poll() is not None:
                session.revoke()
                return self.reply(403,{"error":"OBS de teste encerrado"})
            code,obj=session.dispatch(self.headers,self.client_address[0],self.path,body)
            self.reply(code,obj)
        def do_GET(self):self.route(False)
        def do_POST(self):self.route(True)
    class Server(ThreadingHTTPServer):
        daemon_threads=False
        block_on_close=True
    return Server(("127.0.0.1",port),Handler)
