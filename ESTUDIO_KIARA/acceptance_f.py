"""Local read-only acceptance report. Never stores responses, credentials or result numbers."""
import argparse
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
import platform
import socket
import time
import unicodedata

import bootstrap
import startup_g

ROOT = Path(__file__).resolve().parent
ROUTES = ('/controle', '/editor', '/preview', '/live', '/api/live')

def request(port, path):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
    try:
        conn.request('GET', path)
        response = conn.getresponse()
        body = response.read(2_000_001)
        if len(body)>2_000_000: raise ValueError('Resposta excede o limite')
        return response.status, body
    finally:
        conn.close()

def valid_payload(path, body):
    if path == '/api/live':
        try:
            p = json.loads(body)
            return (isinstance(p,dict) and p.get('scene') in ('waiting','results')
                    and isinstance(p.get('panels'),list) and isinstance(p.get('audio'),dict)
                    and isinstance(p.get('emergency'),bool))
        except (ValueError, UnicodeError): return False
    t=unicodedata.normalize('NFKD',body.decode('utf-8','replace').casefold())
    t=''.join(c for c in t if not unicodedata.combining(c))
    if path in ('/live','/preview'):
        return 'ensaio local' in t and 'estudio kiara' not in t and 'kiara-key' not in t
    return {'/controle':'central administrativa','/editor':'editor visual'}[path] in t

def probe_http(port=18900):
    rows=[]
    for path in ROUTES:
        t=time.monotonic()
        try:
            status,body=request(port,path)
            ok=status==200 and valid_payload(path,body)
            row={'route':path,'status':status,'ok':ok}
        except (OSError,http.client.HTTPException,ValueError):
            row={'route':path,'status':'sem resposta válida','ok':False}
        row['ms']=round((time.monotonic()-t)*1000)
        rows.append(row)
    return rows

def probe_obs(port=4455):
    try:
        with socket.create_connection(('127.0.0.1',port),timeout=2): reachable=True
    except OSError: reachable=False
    return {'port':port,'reachable':reachable,'authentication':'não testada'}

def collect(root=ROOT, port=4455, samples=3, interval=2):
    try: integrity=not bootstrap.check_files(root)
    except (OSError,ValueError): integrity=False
    exe=bootstrap.venv_python(root)
    checks=[('Python 3.10 a 3.13',bootstrap.supported_python(__import__('sys').version_info)),('Manifesto de arquivos',integrity),('Ambiente virtual presente',exe.is_file())]
    results=[]
    for i in range(samples):
        print(f'Rodada {i+1}/{samples} de verificação HTTP',flush=True)
        results.extend(probe_http())
        if i+1<samples:time.sleep(interval)
    return {'system':platform.system(),'python':platform.python_version(),'http':results,'obs':probe_obs(port),'checks':checks,'startup':startup_g.read_status(root)}

def write_report(root, data):
    now=datetime.now(timezone.utc)
    p=Path(root)/'RELATORIO_VALIDACAO_G.txt'
    lines=['KIARA | DIAGNÓSTICO DE ACEITAÇÃO G (ensaio local)',f'Data UTC: {now.isoformat()}',f'Sistema: {data["system"]}',f'Python: {data.get("python","não informado")}', '']
    for name,ok in data['checks']:lines.append(f'{name}: {"OK" if ok else "VERIFICAR"}')
    st=data.get('startup',{'state':'ausente'})
    lines+=['','Última tentativa de inicialização G: '+str(st.get('state','ausente'))]
    if st.get('state')!='ausente':
        for key in ('stage','reason','exit_code','python','at'):lines.append(key+': '+str(st.get(key,'')))
    lines+=['','Verificações HTTP locais (estrutura da resposta, não renderização):']
    for r in data['http']:lines.append(f'{r["route"]}: {r["status"]} | {"OK" if r["ok"] else "FALHA"} | {r["ms"]} ms')
    obs=data['obs']; lines+=['',f'Porta OBS {obs.get("port",4455)}: {"responde a TCP" if obs["reachable"] else "não respondeu"}. Autenticação não testada.', 'Porta aberta não comprova que o serviço seja OBS.', '','VERIFICAÇÕES MANUAIS (PENDENTE até observar no computador):', 'Windows: instalação e abertura [ ]', 'OBS: conexão autenticada pelo painel [ ]', 'OBS: cena de ensaio em 1920 x 1080 [ ]', 'OBS: imagem e animação 2D visíveis [ ]', 'OBS: áudio autorizado audível uma única vez [ ]', 'Editor: rascunho não altera saída até aplicar [ ]', 'Agenda: espera, resultados e retorno em ensaio [ ]', 'Estabilidade: observação local sem live pública [ ]', '','Este relatório não inclui senha, chave administrativa, respostas HTTP, números ou caminhos pessoais.', 'Nenhum resultado é publicado por este diagnóstico.']
    p.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return p

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--obs-port',type=int,default=4455);parser.add_argument('--samples',type=int,default=3);parser.add_argument('--interval',type=int,default=2);args=parser.parse_args()
    if not 1<=args.obs_port<=65535 or not 1<=args.samples<=120 or not 0<=args.interval<=60:parser.error('Parâmetros fora dos limites')
    data=collect(port=args.obs_port,samples=args.samples,interval=args.interval);p=write_report(ROOT,data)
    print('Relatório salvo: '+p.name)
    return 0 if all(r['ok'] for r in data['http']) and data['checks'][1][1] else 1

if __name__=='__main__':raise SystemExit(main())
