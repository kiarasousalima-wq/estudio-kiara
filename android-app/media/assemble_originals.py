"""Assemble private Android candidate from CI-built APK and two authorized original MP4s.

Usage:
  python assemble_originals.py --apk app-debug.apk --espera original.mp4 --resultados original.mp4 \
      --tools /path/to/extracted-build-tools --keystore /private/kiara.p12 --alias kiara --output candidate.apk
Supply KIARA_KEYSTORE_PASSWORD via the local environment; do not commit keys or credentials.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

EXPECTED = {
    "assets/kiara/espera.mp4": "b8634829788c23a68c2277728bd99c7729653d9605e905ffee63aa4406a72e22",
    "assets/kiara/resultados.mp4": "052026c1474204715add85e7e1f65404102a0fac505d1e1583ff5f109f9b61e2",
}
def sha(b): return hashlib.sha256(b).hexdigest()
def require(condition, message):
    if not condition: raise RuntimeError(message)
def main():
    p=argparse.ArgumentParser()
    for name in ("apk","espera","resultados","tools","keystore","output"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--alias",default="kiara")
    a=p.parse_args()
    require(bool(os.environ.get("KIARA_KEYSTORE_PASSWORD")), "Missing local signing password")
    require(not a.output.exists(), "Refusing to overwrite an existing APK")
    originals = dict(zip(EXPECTED, [a.espera.read_bytes(),a.resultados.read_bytes()]))
    for name, data in originals.items():require(sha(data)==EXPECTED[name], "Wrong original: "+name)
    with tempfile.TemporaryDirectory() as work:
        repacked=Path(work)/"unsigned.apk"; aligned=Path(work)/"aligned.apk"
        with zipfile.ZipFile(a.apk) as src,zipfile.ZipFile(repacked,"w",allowZip64=False) as dst:
            require(src.testzip() is None and set(EXPECTED)<=set(src.namelist()),"Invalid APK template")
            for info in src.infolist():
                if info.filename.startswith("META-INF/") and info.filename.upper().endswith((".SF",".RSA",".DSA",".EC","/MANIFEST.MF")):continue
                if info.filename in originals:
                    data=originals[info.filename];info.compress_type=zipfile.ZIP_STORED
                else:data=src.read(info)
                info.extra=b"";dst.writestr(info,data)
        zipalign=str((a.tools/"zipalign").resolve())
        signer=str((a.tools/"apksigner.jar").resolve())
        subprocess.run([zipalign,"-p","-f","4",str(repacked),str(aligned)],check=True)
        subprocess.run(["java","-jar",signer,"sign","--ks",str(a.keystore),"--ks-key-alias",a.alias,
            "--ks-pass","env:KIARA_KEYSTORE_PASSWORD","--key-pass","env:KIARA_KEYSTORE_PASSWORD",
            "--v1-signing-enabled","true","--v2-signing-enabled","true","--out",str(a.output),str(aligned)],check=True)
        subprocess.run([zipalign,"-c","-p","4",str(a.output)],check=True)
        subprocess.run(["java","-jar",signer,"verify","--verbose","--print-certs",str(a.output)],check=True)
    with zipfile.ZipFile(a.output) as z,zipfile.ZipFile(a.apk) as src:
        require(z.testzip() is None,"Corrupt output")
        for name,digest in EXPECTED.items():
            require(z.getinfo(name).compress_type==zipfile.ZIP_STORED,"Compressed media")
            require(sha(z.read(name))==digest,"Original altered")
        for name in ("classes.dex","AndroidManifest.xml","resources.arsc"):
            require(sha(src.read(name))==sha(z.read(name)),"Core APK changed: "+name)
    print(json.dumps({"apk":str(a.output),"sha256":sha(a.output.read_bytes()),"bytes":a.output.stat().st_size,
                     "media":EXPECTED,"originals_verified":True},ensure_ascii=False))
if __name__=="__main__":main()
