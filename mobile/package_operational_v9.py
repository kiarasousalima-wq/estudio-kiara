"""Build one V9 candidate kit from validated APK and existing release/updater.
Run only in CI, no production data in the ZIP.
"""
import hashlib,json,os,shutil,sys,tempfile,zipfile
from pathlib import Path
from kiara3.release import build
from kiara3.updater import verify_archive
from instalar_kiara import promote_install
from local_upgrade import upgrade,preflight
APK_SHA="60647c1ec055aebff8638af4ce8bab2c28060f3ac0e0f0c7189357465283ea21"
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    source=Path(sys.argv[1]).resolve();apk=Path(sys.argv[2]).resolve();original=Path(sys.argv[3]).resolve()
    assert digest(apk)==APK_SHA
    kit=Path("kit-operacional").resolve();kit.mkdir()
    archive,meta=build(source,kit)
    manifest=verify_archive(archive.read_bytes(),9,meta["sha256"])
    required={"kiara3/mobile_lan.py","kiara3/mobile_identity.py","kiara3/mobile_admin.py","kiara3/mobile_control.py","kiara3/obs_coordinator.py","kiara3/static/mobile_operational.js","PREPARAR_AMBIENTE.py"}
    assert required<=set(manifest)
    assert not any(p.startswith(("dados/","assets/","modelos/","kiara3/static/assets/")) for p in manifest)
    engine=kit/"engine";(engine/"kiara3").mkdir(parents=True)
    for f in ("__init__.py","updater.py","release.py"):
        shutil.copy2(source/"kiara3"/f,engine/"kiara3"/f)
    shutil.copy2(source/"instalar_kiara.py",engine/"instalar_kiara.py")
    shutil.copy2(Path(__file__).with_name("local_upgrade.py"),kit/"ATUALIZAR_LOCAL.py")
    (kit/"ANDROID").mkdir()
    shutil.copy2(apk,kit/"ANDROID"/apk.name)
    bat="""@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
if exist "%LOCALAPPDATA%\\PalpitesHojeDaKiara\\runtime-py312\\Scripts\\python.exe" goto runtime
where py >nul 2>nul
if not errorlevel 1 goto py
where python >nul 2>nul
if not errorlevel 1 goto python
echo Ambiente Python da instalacao atual nao localizado. Nada foi alterado.
pause
exit /b 1
:runtime
"%LOCALAPPDATA%\\PalpitesHojeDaKiara\\runtime-py312\\Scripts\\python.exe" "%~dp0ATUALIZAR_LOCAL.py" %*
goto done
:py
py -3 "%~dp0ATUALIZAR_LOCAL.py" %*
goto done
:python
python "%~dp0ATUALIZAR_LOCAL.py" %*
:done
set "KIARA_EXIT=%ERRORLEVEL%"
pause
exit /b %KIARA_EXIT%
"""
    (kit/"ATUALIZAR_KIARA_LOCAL.bat").write_bytes(bat.replace("\n","\r\n").encode("ascii"))
    (kit/"VOLTAR_VERSAO_ANTERIOR.bat").write_bytes(b'@echo off\r\ncall "%~dp0ATUALIZAR_KIARA_LOCAL.bat" --rollback\r\nexit /b %ERRORLEVEL%\r\n')
    (kit/"LEIA.txt").write_text("""ESTUDIO KIARA | V9 candidato operacional
Base 4.2.1 / V8, contrato de consulta preservado. APK 0.13 operacional.
Nao execute durante uma live. Nao desinstale os APKs anteriores.
1. Extraia TODA esta pasta. Feche o programa principal.
2. Abra ATUALIZAR_KIARA_LOCAL.bat. O assistente confere a instalacao V8 e pede ATUALIZAR.
3. Se a base divergir, nada sera alterado. Nao tente contornar o bloqueio.
4. A nova pasta fica ao lado da anterior, com copia dos dados e artes. Abra o novo INICIAR_KIARA_3.bat ou o atalho atualizado.
5. No painel Conectar OBS, mantenha o mapa de cenas e a fonte Navegador reais. Em Kiara Mobile operacional, Iniciar conexao. Gere o codigo e pareie o APK 0.13. O codigo e privado.
6. Instale somente o APK da pasta ANDROID. Nao substitui 0.6 ou 0.12.
7. Fora da live, confirme a imagem oficial no OBS e habilite o controle real explicitamente. Teste Retomar automatico e, se autorizado, a emergencia. O controle nao inicia nem encerra stream.
8. Apos reiniciar, o controle fica bloqueado ate nova autorizacao local. Internet so para dependencias da instalacao existente, se faltarem. Use Wi-Fi privado; nunca abra o roteador nem desative o firewall.
9. Se precisar voltar, feche o programa e abra VOLTAR_VERSAO_ANTERIOR.bat. Os dados criados na versao nova permanecem nela; nao ha mesclagem automatica.
Candidato validado em CI; a aceitacao na instalacao fisica e indispensavel.
""",encoding="utf-8")
    # Use original updater against a disposable actual official source tree.
    with tempfile.TemporaryDirectory(prefix="kiara-v9-test-") as tmp:
        home=Path(tmp).resolve();base=home/"programa";shutil.copytree(original,base)
        (base/"dados").mkdir(exist_ok=True)
        data=base/"dados/kiara.sqlite3";data.write_bytes(b"opaque-db-preservation-test")
        for rel in ("kiara3/static/assets/arte-privada.bin","modelos/modelo-privado.bin","dados/production.json","kiara3/static/media/encerramento.mp4"):
            f=base/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"private:"+rel.encode())
        config=base/"config.json";config.write_text('{"operator":"preserve"}',encoding="utf-8")
        preserved={p:digest(base/p) for p in ("dados/kiara.sqlite3","kiara3/static/assets/arte-privada.bin","modelos/modelo-privado.bin","dados/production.json","kiara3/static/media/encerramento.mp4","config.json")}
        promote_install(base,home=home)
        preflight(base)
        new=upgrade(base,kit)
        assert new.samefile(home/"ESTUDIO_KIARA_3_V9"),(str(new),str(home))
        assert Path((home/"current_program.txt").read_text().strip()).samefile(new)
        assert all(digest(base/p)==h==digest(new/p) for p,h in preserved.items())
        assert (new/"kiara3/mobile_lan.py").is_file() and not (base/"kiara3/mobile_lan.py").exists()
        promote_install(base,home=home)
        assert Path((home/"current_program.txt").read_text().strip()).samefile(base)
        assert all(digest(base/p)==h==digest(new/p) for p,h in preserved.items())
        print("PASS: existing updater preserved actual V8 tree, data, config, media and pointer rollback",flush=True)
    files=sorted(p for p in kit.rglob("*") if p.is_file())
    (kit/"SHA256SUMS.txt").write_text("".join(digest(p)+"  "+p.relative_to(kit).as_posix()+"\n" for p in files),encoding="ascii")
    out=Path("KIARA_OPERACIONAL_V9_CANDIDATO.zip")
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(x for x in kit.rglob("*") if x.is_file()):z.write(p,p.relative_to(kit).as_posix())
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for line in z.read("SHA256SUMS.txt").decode().splitlines():
            h,n=line.split("  ",1);assert hashlib.sha256(z.read(n)).hexdigest()==h
    print("PACKAGE SHA256:",digest(out),"manifest entries:",len(files),flush=True)
    Path("v9-package-report.json").write_text(json.dumps({"sha256":digest(out),"manifest_entries":len(files),"desktop_manifest":len(manifest),"apk_sha256":APK_SHA,"preservation":True,"rollback":True,"physical":False},indent=2))
if __name__=="__main__":main()
