"""Read-only diagnosis of this installation. No network polling or file changes."""
import json
from pathlib import Path
from kiara3.build_identity import RELEASE,PORT,MOBILE_PORT,LEGACY_PORTS,bind_guard,verify_package
from kiara3.core import ANIMAL_IMAGES
ROOT=Path(__file__).resolve().parent

def main():
    print(RELEASE, ROOT)
    try:
        verify_package(ROOT)
        print("Integridade dos arquivos do programa: OK")
    except (OSError,ValueError) as exc:
        print("FALHA:",exc)
        return 1
    missing=[name for name in (*ANIMAL_IMAGES,"kiara_espera") if not (ROOT/"kiara3/static/assets"/(name+".png")).is_file()]
    print("Migração:", "presente" if (ROOT/"MIGRACAO_V13.json").is_file() else "pendente")
    print("Artes faltantes:",len(missing))
    for port in (PORT,*LEGACY_PORTS,MOBILE_PORT):
        try:
            guard=bind_guard(port,"0.0.0.0" if port==MOBILE_PORT else "127.0.0.1")
            guard.close()
            print(f"Porta {port}: livre")
        except RuntimeError:
            print(f"Porta {port}: ocupada (pode ser a própria Kiara aberta)")
    return int(bool(missing))
if __name__=="__main__":
    raise SystemExit(main())
