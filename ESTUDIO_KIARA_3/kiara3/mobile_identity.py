# Reused, exact R3 primitives; generated from verified archive.
import ctypes
import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import ssl
import tempfile
import threading
import time
from ctypes import wintypes
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID


class DPAPI:
    """Current Windows user; no machine-wide scope or interactive prompt."""
    def __init__(self):
        if os.name != 'nt': raise OSError('Windows DPAPI required')
        self.crypt = ctypes.WinDLL('crypt32', use_last_error=True)
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        class Blob(ctypes.Structure):
            _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]
        self.Blob=Blob
        args=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)]
        for name in ('CryptProtectData','CryptUnprotectData'):
            f=getattr(self.crypt,name); f.argtypes=args; f.restype=wintypes.BOOL
        self.kernel.LocalFree.argtypes=[ctypes.c_void_p];self.kernel.LocalFree.restype=ctypes.c_void_p
    def _call(self,name,data):
        buf=(ctypes.c_ubyte*len(data)).from_buffer_copy(data)
        inp=self.Blob(len(data),buf);out=self.Blob()
        if not getattr(self.crypt,name)(ctypes.byref(inp),None,None,None,None,1,ctypes.byref(out)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:return ctypes.string_at(out.data,out.size)
        finally:self.kernel.LocalFree(out.data)
    def protect(self,data):return self._call('CryptProtectData',data)
    def unprotect(self,data):return self._call('CryptUnprotectData',data)

class State:
    def __init__(self,root,protector):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.path=self.root/'identity.dpapi';self.protector=protector
        if self.path.exists():
            if self.path.stat().st_size>65536:raise ValueError('invalid state size')
            self.data=json.loads(protector.unprotect(self.path.read_bytes()))
            self.validate(self.data)
        else:
            key=ec.generate_private_key(ec.SECP256R1());password=secrets.token_urlsafe(32)
            name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Kiara operacao local persistente')])
            now=dt.datetime.now(dt.timezone.utc)
            cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                  .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(minutes=5))
                  .not_valid_after(now+dt.timedelta(days=365)).add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
                  .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
                  .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),critical=False).sign(key,hashes.SHA256()))
            self.data={'version':1,'cert':cert.public_bytes(serialization.Encoding.PEM).decode('ascii'),
                       'key':key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.BestAvailableEncryption(password.encode())).decode('ascii'),
                       'password':password,'digest':None}
            self.save(self.data)
    @staticmethod
    def validate(d):
        if type(d) is not dict or set(d)!={'version','cert','key','password','digest'} or type(d['version']) is not int or d['version']!=1:raise ValueError('invalid state')
        if not all(isinstance(d[k],str) for k in ('cert','key','password')) or not re.fullmatch('[A-Za-z0-9_-]{43}',d['password']):raise ValueError('invalid identity')
        if d['digest'] is not None and (not isinstance(d['digest'],str) or not re.fullmatch('[0-9a-f]{64}',d['digest'])):raise ValueError('invalid digest')
        if not d['key'].startswith('-----BEGIN ENCRYPTED PRIVATE KEY-----'):raise ValueError('unencrypted key rejected')
    def save(self,data):
        self.validate(data)
        encrypted=self.protector.protect(json.dumps(data,separators=(',',':')).encode())
        fd,path=tempfile.mkstemp(prefix='.kiara-',dir=self.root)
        try:
            with os.fdopen(fd,'wb') as f:f.write(encrypted);f.flush();os.fsync(f.fileno())
            os.replace(path,self.path)
        finally:
            if os.path.exists(path):os.unlink(path)
        self.data=data
    def digest(self,value):self.save({**self.data,'digest':value.hex() if value is not None else None})
    def context(self):
        d=self.data;cert=x509.load_pem_x509_certificate(d['cert'].encode());now=dt.datetime.now(dt.timezone.utc)
        if not cert.not_valid_before_utc<=now<=cert.not_valid_after_utc:raise ValueError('certificate expired: explicit new pairing required')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
        # TLS implementation needs files, but the temporary private key remains encrypted.
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            certpath=Path(tmp)/'cert.pem';keypath=Path(tmp)/'key.pem'
            certpath.write_text(d['cert'],encoding='ascii');keypath.write_text(d['key'],encoding='ascii')
            ctx.load_cert_chain(certpath,keypath,password=d['password'])
        return ctx,cert.fingerprint(hashes.SHA256()).hex()

class StateLease:
    def __init__(self, root):
        root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
        self.file=(root/'service.lock').open('a+b')
        try:
            self.file.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(self.file.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BaseException:
            self.file.close();raise
    def close(self):
        if not self.file.closed:
            self.file.close()

def sync_dir(path):
    # Windows does not expose portable directory fsync via this Python API.
    # File fsync + atomic rename are used; no claim of crash/power-loss durability.
    if os.name!='nt':
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
        try:os.fsync(fd)
        finally:os.close(fd)
