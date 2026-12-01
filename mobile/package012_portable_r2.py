"""Build R2 from exact validated R1; add isolated runtime, never change APK/server."""
import hashlib, json, os, pathlib, shutil, subprocess, sys, zipfile
from pathlib import Path
BASE="7746b92cf3636e3c19fc6d8cc3494e84e6db0a5a1c32b12cea09d3c73ff46478"
APK="434fa3feadaed806b776bd0c9fcbea14ec90488f4da455c3720d2ef1736e284b"
PYHASH="90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def extract(p,d):
    with zipfile.ZipFile(p) as z:
        assert z.testzip() is None
        for i in z.infolist():assert (d/i.filename).resolve().is_relative_to(d.resolve())
        z.extractall(d)
def main():
    assert os.name=="nt"
    base=Path(sys.argv[1]);pyzip=Path(sys.argv[2]);kit=Path("kit-r2").resolve()
    assert digest(base)==BASE and digest(pyzip)==PYHASH
    extract(base,kit)
    manifest=kit/"SHA256SUMS.txt"
    old={n:h for h,n in (line.split("  ",1) for line in manifest.read_text().splitlines())}
    assert len(old)==106 and all(digest(kit/n)==h for n,h in old.items())
    runtime=kit/"runtime";runtime.mkdir()
    extract(pyzip,runtime)
    assert (runtime/"python.exe").is_file() and (runtime/"python314.zip").is_file()
    # Isolated _pth: ignore registry and environment paths. Bundle dependencies
    # with the application, not in any installed Python or global site-packages.
    (runtime/"python314._pth").write_text("python314.zip\n.\npackages\n..\\desktop\n..\\tls\n..\\lab052\n..\\mobile\n",encoding="ascii")
    subprocess.run([sys.executable,"-m","pip","install","--disable-pip-version-check","--no-compile","--only-binary=:all:","--platform","win_amd64","--implementation","cp","--python-version","3.14","--abi","cp314","--target",str(runtime/"packages"),"websockets==14.2","cryptography==46.0.4","cffi==2.1.1","pycparser==3.12"],check=True)
    bat="""@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0runtime\\python.exe" goto missing
"%~dp0runtime\\python.exe" -X utf8 -B "%~dp0mobile\\lan_homologation012.py"
if errorlevel 1 goto erro
exit /b 0
:missing
echo Runtime do Kiara ausente. Extraia TODA a pasta do ZIP R2.
goto erro
:erro
echo Falha na homologacao. O Kiara principal nao foi alterado.
pause
exit /b 1
"""
    (kit/"ABRIR_HOMOLOGACAO.bat").write_bytes(bat.replace("\n","\r\n").encode("ascii"))
    readme=kit/"LEIA.txt"
    s=readme.read_text(encoding="utf-8-sig").replace("Requer Python 3.11 e internet para dependencias e OBS portatil verificado (150 MB, uma vez).","Windows 10/11 x64. Python e dependencias ja incluidos, sem instalacao ou PATH. Internet somente para baixar o OBS portatil verificado (150 MB, uma vez).")
    readme.write_text(s,encoding="utf-8")
    assert {n for n,h in old.items() if digest(kit/n)!=h}=={"ABRIR_HOMOLOGACAO.bat","LEIA.txt"}
    assert digest(kit/"ANDROID/KIARA_MOBILE_0_12_OBS_ENSAIO.apk")==APK
    # Test actual embedded runtime, not the build interpreter.
    python=runtime/"python.exe"
    env={**os.environ,"PYTHONPATH":"Z:\\nonexistent","PYTHONHOME":"Z:\\nonexistent"}
    subprocess.run([str(python),"-X","utf8","-B","-c","import sys,ssl,sqlite3,ctypes,cryptography,websockets,lan_homologation012; assert sys.version_info[:3]==(3,14,10); assert sys.flags.isolated; assert cryptography.__version__=='46.0.4'; assert websockets.__version__=='14.2'; print('PASS: embedded runtime and all imports')"],check=True,env=env)
    files=sorted(f for f in kit.rglob("*") if f.is_file() and f!=manifest)
    manifest.write_text("".join(digest(f)+"  "+f.relative_to(kit).as_posix()+"\n" for f in files),encoding="ascii")
    # Zip before testing so no test-only state is included.
    out=Path("KIARA_MOBILE_012_HOMOLOGACAO_R2.zip")
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(x for x in kit.rglob("*") if x.is_file()):z.write(f,f.relative_to(kit).as_posix())
    print("R2 SHA256:",digest(out),flush=True)
    print("PASS: original APK and all server modules unchanged; runtime bundled",flush=True)
if __name__=="__main__":main()
