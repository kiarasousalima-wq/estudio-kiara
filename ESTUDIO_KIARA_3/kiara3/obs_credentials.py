"""Optional OBS credential persistence, Windows current user only.

No password in config, API response, or backup SQLite. Caller serializes all
operations under the OBS coordinator and OBS locks.
"""
import json
import os
import tempfile
from pathlib import Path


class OBSCredentials:
    def __init__(self, root, obs, protector=None):
        self.path = Path(root) / 'obs_password.dpapi'
        self.obs = obs
        self.protector = protector
        self.available = protector is not None or os.name == 'nt'
        self.saved = False
        self.fault = False
        if self.available and self.path.exists():
            try:
                if self.path.stat().st_size > 65536:
                    raise ValueError('size')
                value = json.loads(self._protector().unprotect(self.path.read_bytes()))
                if (type(value) is not dict or set(value) != {'version', 'url', 'password'}
                        or type(value['version']) is not int or value['version'] != 1
                        or value['url'] != obs.config['url']
                        or not isinstance(value['password'], str)
                        or not 0 < len(value['password']) <= 4096):
                    raise ValueError('credential')
                self.saved = True
                # Explicit environment settings keep precedence.
                if not os.environ.get('KIARA_OBS_PASSWORD'):
                    obs.configure({'password': value['password']})
            except Exception:
                self.fault = True

    def _protector(self):
        if self.protector is None:
            from .mobile_identity import DPAPI
            self.protector = DPAPI()
        return self.protector

    def status(self):
        return {'remember_available': self.available, 'remembered': self.saved,
                'remember_fault': self.fault}

    def remember(self):
        if not self.available:
            raise ValueError('Armazenamento protegido disponível somente no Windows.')
        password = self.obs._password
        if not password:
            raise ValueError('Conecte o OBS com a senha digitada no painel primeiro.')
        status = self.obs.status()
        if status.get('connected') is not True or status.get('streaming') is not False:
            raise ValueError('Conecte o OBS e faça isso fora da transmissão.')
        try:
            raw = json.dumps({'version': 1, 'url': self.obs.config['url'],
                              'password': password}, ensure_ascii=False).encode('utf-8')
            encrypted = self._protector().protect(raw)
            if not encrypted or len(encrypted) > 65536:
                raise ValueError('size')
            fd, temp = tempfile.mkstemp(prefix='.obs-', dir=self.path.parent)
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(encrypted); f.flush(); os.fsync(f.fileno())
                os.replace(temp, self.path)
            finally:
                if os.path.exists(temp): os.unlink(temp)
            self.saved = True
            self.fault = False
        except Exception:
            self.fault = True
            raise RuntimeError('Não foi possível proteger a senha no Windows. A conexão da sessão foi preservada.') from None
        return self.status()

    def forget(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            self.fault = True
            raise RuntimeError('Não foi possível apagar a senha protegida. Não reinicie antes de resolver esta falha.') from None
        self.saved = False
        self.fault = False
        return self.status()
