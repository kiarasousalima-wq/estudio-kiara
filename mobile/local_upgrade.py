"""Local adapter for the existing official updater. No download, no new installer.
Uses only the known V8 base and never overwrites the original program.
"""
import argparse,hashlib,io,json,os,sys,zipfile
from pathlib import Path
from urllib.parse import urlsplit
KIT=Path(__file__).resolve().parent
BASE_BLOB="c724cadef3e896a1abe14aa876123aa50cee6aaf"
def preflight(root):
    root=Path(root).resolve()
    version=json.loads((root/"VERSAO3.json").read_text(encoding="utf-8"))
    if version.get("product")!="estudio-kiara-3" or version.get("sequence")!=8 or version.get("version")!="4.2.1":
        raise RuntimeError("A instalação não corresponde à base oficial V8 / 4.2.1.")
    raw=(root/"kiara3/server.py").read_text(encoding="utf-8").encode("utf-8")
    blob=hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()
    if blob!=BASE_BLOB:raise RuntimeError("O servidor local foi modificado ou pertence a outra revisão. Nada será atualizado.")
    if not (root/"dados/kiara.sqlite3").is_file() or not (root/"config.json").is_file():
        raise RuntimeError("Banco ou configuração não encontrados na instalação selecionada.")
    return root
def locate():
    home=Path(os.environ["LOCALAPPDATA"])/"PalpitesHojeDaKiara"
    pointer=home/"current_program.txt"
    if pointer.is_file():
        root=Path(pointer.read_text(encoding="utf-8-sig").strip())
        # If the active pointer is invalid or a different version, fail closed.
        return preflight(root)
    default=home/"programa"
    if (default/"VERSAO3.json").is_file():return preflight(default)
    print("Instalação portátil: informe a pasta que contém VERSAO3.json e dados.")
    return preflight(Path(input("Pasta atual da Kiara: ").strip().strip('"')))
class Response(io.BytesIO):
    def __init__(self,data,url):super().__init__(data);self.url=url
    def geturl(self):return self.url
def upgrade(root,kit=KIT):
    # Existing verified updater and its side-by-side install/rollback logic.
    from kiara3.updater import install,_port_open
    root=preflight(root);kit=Path(kit)
    meta=(kit/"LATEST3.json").read_bytes()
    info=json.loads(meta)
    if info.get("sequence")!=9 or info.get("product")!="estudio-kiara-3":raise RuntimeError("Metadados do candidato inválidos.")
    archive=(kit/"ESTUDIO_KIARA_3_V9.zip").read_bytes()
    if hashlib.sha256(archive).hexdigest()!=info.get("sha256"):raise RuntimeError("Integridade do pacote não confirmada.")
    def opener(request,timeout=20):
        url=request.full_url
        allowed={"https://raw.githubusercontent.com/kiarasousalima-wq/estudio-kiara/main/publicacao3/LATEST3.json":meta,
            "https://github.com/kiarasousalima-wq/estudio-kiara/releases/download/kiara3-v9/ESTUDIO_KIARA_3_V9.zip":archive}
        if url not in allowed:raise RuntimeError("Nenhuma consulta externa autorizada.")
        return Response(allowed[url],url)
    return install(root,opener=opener,running=lambda:_port_open(8790))
def main():
    sys.path.insert(0,str(KIT/"engine"))
    from kiara3.updater import _port_open
    from instalar_kiara import promote_install
    if _port_open(8790):raise RuntimeError("Feche a Kiara principal antes de continuar.")
    receipt=KIT/"INSTALACAO_LOCAL.json"
    if len(sys.argv)>1 and sys.argv[1]=="--rollback":
        data=json.loads(receipt.read_text(encoding="utf-8"))
        old=preflight(data["previous"]);new=Path(data["candidate"]).resolve()
        pointer=old.parent/"current_program.txt"
        if pointer.is_file() and Path(pointer.read_text(encoding="utf-8").strip()).resolve()!=new:
            raise RuntimeError("O ponteiro ativo não é o candidato desta atualização.")
        print("Voltar ao programa anterior. Os dados modificados no candidato permanecem na pasta nova; não serão mesclados.")
        if input("Digite VOLTAR para confirmar: ").strip()!="VOLTAR":return
        if pointer.is_file():promote_install(old,home=old.parent)
        print("Abra a versão anterior em:",old)
        return
    root=locate()
    print("Base V8 confirmada:",root)
    print("O candidato será instalado em outra pasta, com cópia de dados, configuração, artes e modelos.")
    print("Não faça isso durante uma transmissão. A versão anterior será preservada.")
    if input("Digite ATUALIZAR para confirmar: ").strip()!="ATUALIZAR":return
    # Confirm receipt can be written before switching program.
    if receipt.exists():raise RuntimeError("Já existe registro desta atualização. Preserve-o; não instale novamente.")
    with receipt.open("x",encoding="utf-8") as f:
        json.dump({"previous":str(root),"candidate":str(root.parent/"ESTUDIO_KIARA_3_V9"),"status":"pending"},f,indent=2)
    try:
        target=upgrade(root)
    except BaseException:
        receipt.unlink(missing_ok=True);raise
    receipt.write_text(json.dumps({"previous":str(root),"candidate":str(target),"status":"installed"},indent=2),encoding="utf-8")
    print("Candidato preparado em:",target)
    print("Abra a versão nova pelo atalho ou INICIAR_KIARA_3.bat dessa pasta.")
if __name__=="__main__":
    try:main()
    except (OSError,ValueError,RuntimeError,KeyError) as exc:
        print("Atualização não realizada:",exc);raise SystemExit(1)
