"""Isolated homologation session: fail closed, recover transient checks.
No network credential renewal, no automatic command retries, no production adapter.
"""
from rota_sessao import RouteSession
from diagnostico import private_mapping, ts_exe
import json
import subprocess

def ts_json_utf8(*args):
    r=subprocess.run([ts_exe(),*args],capture_output=True,timeout=8,check=True)
    data=json.loads(r.stdout.decode('utf-8-sig',errors='strict'))
    if data is None:return {}
    if not isinstance(data,dict):raise ValueError('invalid CLI JSON')
    return data

class StableRouteSession(RouteSession):
    """Unknown route blocks I/O, clears tickets; confirmed unsafe route revokes key."""
    def __init__(self,*args,report=lambda reason:None,**kwargs):
        super().__init__(*args,**kwargs)
        self._report=report
        self._last_reason=None
    def _record(self,reason):
        if reason!=self._last_reason:
            self._last_reason=reason
            try:self._report(reason)
            except Exception:pass
    def _probe(self):
        try:return 'confirmed' if private_mapping(self._config(),self._host) is True else 'unsafe'
        except Exception:return 'unavailable'
    def _private_now(self):
        return self._probe()=='confirmed'
    def _clear_tickets(self):
        with self._session._lock:self._session._lab.policy.tickets.clear()
    def dispatch(self,headers,peer,path,body):
        with self._lock:
            verdict=self._probe()
            if verdict=='unavailable':
                self._clear_tickets()
                self._record('verificacao_rota_indisponivel')
                return 503,{'error':'verificação da rota temporariamente indisponível'}
            if verdict!='confirmed':
                self._invalidate()
                self._record('rota_insegura_ou_ausente')
                return 403,{'error':'rota privada não confirmada'}
            if not self._admitted:
                self._record('nova_sessao_necessaria')
                return 403,{'error':'nova sessão necessária'}
            if headers.get_all('Origin') or headers.get_all('Transfer-Encoding'):
                self._record('transporte_rejeitado')
                return 403,{'error':'transporte não autorizado'}
            if path not in ('/ensaio/estado','/ensaio/preparar','/ensaio/confirmar'):
                return 404,{'error':'rota inexistente'}
            code,obj=self._session.dispatch(headers,peer,path,body)
            if code==403:self._record('identidade_chave_ou_validade_recusada')
            elif code==200:self._record('conexao_autorizada')
            elif code==409:self._record('confirmacao_rejeitada')
            elif code==503:self._record('resultado_incerto_sem_reenvio')
            return code,obj
