"""Export a clean V13 package, explicitly excluding all legacy launch/update scripts."""
import hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TOP="ESTUDIO_KIARA_V13"
SCRIPTS=("INICIAR_KIARA_V13.bat","EXECUTAR_KIARA_V13.bat","PREPARAR_AMBIENTE_V13.py",
"SUPERVISOR_KIARA_V13.py","MIGRAR_DADOS_V13.py","MIGRAR_DADOS_V13.bat","INSTALAR_CAPTURA_V13.bat",
"DIAGNOSTICO_KIARA_V13.py","DIAGNOSTICO_KIARA_V13.bat","IDENTIDADE_V13.json","config.json",
"requirements-core.txt","requirements-capture.txt","requirements-obs.txt")
MEDIA=("kiara3/static/media/bingo.wav","kiara3/static/media/encerramento.mp4","kiara3/static/media/encerramento.webm")

def make():
    contents={p:(ROOT/p).read_bytes() for p in (*SCRIPTS,*MEDIA)}
    for p in sorted((ROOT/"kiara3").rglob("*")):
        if p.is_file() and p.suffix in (".py",".html",".css",".js") and "__pycache__" not in p.parts:
            contents[p.relative_to(ROOT).as_posix()]=p.read_bytes()
    contents["PACOTE_ISOLADO_V13.json"]=b'{"release":"KIARA-PC-V13","migration_required":true}\n'
    contents["LEIA_V13.txt"]=("""ESTUDIO KIARA - PC V13 / INSTALACAO LIMPA
1. Fora de transmissao e gravacao, feche todas as Kiara e o OBS.
2. Extraia o ZIP em pasta NOVA, nunca sobre a V11/V12.
3. Execute MIGRAR_DADOS_V13.bat. Informe a pasta da V11/V12 que funciona (nao o .bat).
   O preparador cria Python independente. Migra banco, agenda e midias selecionadas.
   A pasta antiga fica intacta. A nova instalacao comeca em pausa de seguranca.
4. Execute INICIAR_KIARA_V13.bat e abra http://127.0.0.1:8813/painel.
5. Abra OBS. No painel, Prepare OBS automaticamente e autorize a leitura local.
   A fonte exclusiva anterior 8790 pode ser adaptada para 8813; nao duplique fontes.
6. Verifique a imagem, audio e cena no OBS, fora de transmissao.
7. Ative conexao Mobile e gere novo codigo de pareamento no PC. Use o APK 1.7 existente.
8. Libere pausa de seguranca pelo painel quando autorizado. Retomar OBS automatico
   e um comando diferente da liberacao de emergencia.
Se houver erro, execute DIAGNOSTICO_KIARA_V13.bat. Nao reinstale o OBS.
Para voltar, feche V13, restaure manualmente a URL da fonte antiga (8790/live)
se alterada, abra a pasta anterior. Nao use as duas Kiara ao mesmo tempo.
ATENCAO: pacote candidato; arte privada depende da migracao. Nenhuma senha no ZIP.
""").encode("utf-8")
    manifest={p:hashlib.sha256(raw).hexdigest() for p,raw in contents.items()}
    out=ROOT/"saida_v13";out.mkdir(exist_ok=True)
    dest=out/"ESTUDIO_KIARA_PC_V13.zip"
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as z:
        for p,raw in sorted(contents.items()):z.writestr(TOP+"/"+p,raw)
        z.writestr(TOP+"/MANIFESTO_V13.json",json.dumps(manifest,indent=2,sort_keys=True))
    print("Package",dest.name,"files",len(manifest),"SHA256",hashlib.sha256(dest.read_bytes()).hexdigest())
    return dest
if __name__=="__main__":make()
