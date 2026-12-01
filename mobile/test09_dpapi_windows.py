"""Windows DPAPI verification of the original persistent_tls.py protection class.
No Kiara production installation, no real credentials, no network.
"""
import ctypes
from ctypes import wintypes
import os
import tempfile
import subprocess
import sys
from pathlib import Path
import unittest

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

PAYLOAD=b'KIARA-DPAPI-SYNTHETIC-CREDENTIAL-NOT-A-REAL-TOKEN'
class WindowsProtection(unittest.TestCase):
    def setUp(self):
        self.p=DPAPI()
    def test_roundtrip(self):
        for size in (1,32,256,4096,65536):
            plain=os.urandom(size)
            self.assertEqual(self.p.unprotect(self.p.protect(plain)),plain)
    def test_ciphertext_not_plaintext(self):
        encrypted=self.p.protect(PAYLOAD)
        self.assertNotIn(PAYLOAD,encrypted)
        self.assertEqual(self.p.unprotect(encrypted),PAYLOAD)
    def test_independent_encryption(self):
        a,b=self.p.protect(PAYLOAD),self.p.protect(PAYLOAD)
        self.assertNotEqual(a,b)
        self.assertEqual(self.p.unprotect(a),self.p.unprotect(b))
    def test_corruption_rejected(self):
        raw=bytearray(self.p.protect(PAYLOAD))
        for i in (0,len(raw)//2,len(raw)-1):
            modified=raw.copy();modified[i]^=1
            with self.assertRaises(OSError):self.p.unprotect(bytes(modified))
    def test_invalid_inputs_rejected(self):
        for raw in (b'not-dpapi',os.urandom(512),self.p.protect(PAYLOAD)[:20]):
            with self.assertRaises(OSError):self.p.unprotect(raw)
    def test_across_processes(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'identity.dpapi'
            for step in ('write','read','read','read'):
                r=subprocess.run([sys.executable,__file__,'--child',step,str(file)],capture_output=True,timeout=20,check=True)
                self.assertEqual(r.stdout.strip(),b'PASS')
            self.assertNotIn(PAYLOAD,file.read_bytes())
            file.unlink()
            self.assertFalse(file.exists())

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--child':
        p=DPAPI();f=Path(sys.argv[3])
        if sys.argv[2]=='write':f.write_bytes(p.protect(PAYLOAD))
        elif sys.argv[2]=='read':assert p.unprotect(f.read_bytes())==PAYLOAD
        else:raise SystemExit(1)
        print('PASS')
    else:
        if os.name!='nt':raise SystemExit('Windows required, no simulated substitute')
        unittest.main(verbosity=2)
