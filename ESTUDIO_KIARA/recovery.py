"""Local recovery. Backups contain SQLite only, not media or inbox files."""
from contextlib import contextmanager, closing
from pathlib import Path
from datetime import datetime, timezone
import sqlite3, threading, uuid, re, os, time, socket
import logging
from logging.handlers import RotatingFileHandler

class RecoveryError(Exception): pass

@contextmanager
def instance_lock(path):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with open(str(path)+'.lock','a+b') as f:
        f.seek(0,2)
        if not f.tell(): f.write(b'0');f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as e: raise RecoveryError('Banco em uso. Encerre o programa antes de continuar.') from e
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f.fileno(),fcntl.LOCK_UN)

@contextmanager
def reserve_port(port):
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
        if os.name=='nt': sock.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        else: sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        try: sock.bind(('127.0.0.1',port));sock.listen(128)
        except OSError as e: raise RecoveryError(f'Porta {port} ocupada. Feche a versão anterior; nenhum processo foi encerrado.') from e
        yield sock

def initialize(c):
    c.execute('CREATE TABLE IF NOT EXISTS recovery_state(id INTEGER PRIMARY KEY CHECK(id=1), emergency INTEGER NOT NULL CHECK(emergency IN (0,1)))')
    c.execute('INSERT OR IGNORE INTO recovery_state VALUES(1,0)')

def emergency(c): return bool(c.execute('SELECT emergency FROM recovery_state WHERE id=1').fetchone()[0])
def set_emergency(c,value): c.execute('UPDATE recovery_state SET emergency=? WHERE id=1',(int(value),))

def validate(c):
    if c.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise RecoveryError('Banco não passou na verificação de integridade.')
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'events','entries','audit','state','recovery_state','sources','receipts'}<=tables: raise RecoveryError('Backup não pertence à base compatível da Fase 14.')
    if c.execute('PRAGMA foreign_key_check').fetchone(): raise RecoveryError('Referências internas inválidas.')

class Backups:
    def __init__(self,path):
        self.path=Path(path).resolve(); self.folder=self.path.parent/'backups'; self.folder.mkdir(exist_ok=True)
        self.lock=threading.Lock();self.last_error=None;self.next_auto=0
    def list(self):
        return sorted([{'name':p.name,'bytes':p.stat().st_size,'at':datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat()} for p in self.folder.glob('*.sqlite') if p.is_file() and not p.is_symlink() and re.fullmatch(r'(auto|manual|safety)-[0-9TZ-]+-[a-f0-9]{8}\.sqlite',p.name)],key=lambda r:r['at'],reverse=True)
    def target(self,name):
        if not re.fullmatch(r'(auto|manual|safety)-[0-9TZ-]+-[a-f0-9]{8}\.sqlite',name): raise RecoveryError('Nome de backup inválido.')
        p=self.folder/name
        if not p.is_file() or p.is_symlink(): raise RecoveryError('Backup não encontrado.')
        return p
    def create(self,kind='manual'):
        if kind not in ('manual','auto','safety'): raise RecoveryError('Tipo inválido.')
        with self.lock:
            name=kind+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'.sqlite'
            target=self.folder/name; tmp=target.with_suffix('.tmp')
            deadline=time.monotonic()+20
            def progress(status,remaining,total):
                if time.monotonic()>deadline: raise RecoveryError('Tempo limite de backup excedido.')
            try:
                with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(tmp)) as dst:
                    src.backup(dst,pages=128,progress=progress);validate(dst)
                tmp.replace(target)
                if kind=='auto':
                    for old in [r for r in self.list() if r['name'].startswith('auto-')][10:]: (self.folder/old['name']).unlink(missing_ok=True)
                self.last_error=None
                return {'name':name,'bytes':target.stat().st_size}
            except (OSError,sqlite3.Error,RecoveryError) as e:
                self.last_error=type(e).__name__;raise RecoveryError('Falha ao criar backup. O banco original foi preservado.') from e
            finally: tmp.unlink(missing_ok=True)
    def tick(self):
        if time.monotonic()<self.next_auto:return
        self.next_auto=time.monotonic()+6*3600
        try:self.create('auto')
        except RecoveryError:self.next_auto=time.monotonic()+60;raise

def restore(path,name):
    path=Path(path).resolve()
    with instance_lock(path):
        b=Backups(path); source=b.target(name)
        try:
            with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as src:
                validate(src)
                if path.exists(): b.create('safety')
                with closing(sqlite3.connect(path)) as dst:
                    src.backup(dst);validate(dst)
                    with dst: set_emergency(dst,True)
        except sqlite3.Error as e: raise RecoveryError('Restauração interrompida: banco inválido ou inacessível.') from e

def logger(path):
    log=logging.getLogger('kiara.recovery.'+str(Path(path).resolve()));log.setLevel(logging.INFO);log.propagate=False
    if not log.handlers:
        h=RotatingFileHandler(Path(path).parent/'operacao.log',maxBytes=512*1024,backupCount=3,encoding='utf-8');h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'));log.addHandler(h)
    return log

if __name__=='__main__':
    p=Path(os.environ.get('KIARA_DB',Path(__file__).resolve().parent/'dados'/'estudio.sqlite'))
    try:
        print('Feche o Estúdio Kiara antes de restaurar. Somente o banco será restaurado.')
        names=[r['name'] for r in Backups(p).list()]
        for i,n in enumerate(names,1):print(i,n)
        if not names:raise RecoveryError('Nenhum backup disponível.')
        i=int(input('Número do backup (0 cancela): '))
        if not i:raise SystemExit(0)
        if not 1<=i<=len(names):raise RecoveryError('Seleção inválida.')
        if input('Digite RESTAURAR para confirmar: ')!='RESTAURAR':raise SystemExit(0)
        restore(p,names[i-1]);print('Banco restaurado; saída em emergência até liberação manual. Mídias não foram alteradas.')
    except (RecoveryError,ValueError,OSError) as e:print(str(e));raise SystemExit(1)
