from contextlib import closing, contextmanager, asynccontextmanager
from datetime import date, datetime, time, timezone, timedelta
from pathlib import Path
from typing import Literal
import secrets, sqlite3, re, os, threading, json, uuid
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, ValidationError
from starlette.concurrency import run_in_threadpool
import recognition
import scheduling
import historical
import layout
import broadcast_visual
import animal_media
import audio_media
import obs_bridge
import recovery
import federal_source
import multimodal
import source_health
import stability
import palpites
import results_rotation
import public_results
import external_delays
import announcements
import online_updates
from time import monotonic

ROOT=Path(__file__).resolve().parent
PORT=18900
ORIGINS={f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'}
HOSTS={f'127.0.0.1:{PORT}',f'localhost:{PORT}'}

def stamp(): return datetime.now(timezone.utc).isoformat(timespec='milliseconds')
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid')
class Event(Strict):
    label:str=Field(min_length=1,max_length=80)
    date:date
    time:time
    slots:int=Field(ge=1,le=20)
    digits:int=Field(ge=1,le=8)
class Entry(Strict):
    position:int=Field(ge=1,le=20)
    number:str=Field(min_length=1,max_length=8)
    source:str=Field(min_length=1,max_length=120)
    action:Literal['receive','confirm']
class Announcement(Strict):
    position:int=Field(ge=1,le=20)
    number:str=Field(pattern=r'^[0-9]{4}$')
    source:str=Field(min_length=1,max_length=120)
class UpdateChannel(Strict):
    repository:str=Field(min_length=3,max_length=150)
class Selection(Strict):
    event_id:int|None

class PalpiteSettings(Strict):
    show:bool=Field(strict=True)
    window_minutes:int=Field(ge=30,le=1440,strict=True)

class PalpiteActivation(Strict):
    selected:list[int]=Field(min_length=1,max_length=200)

class FederalMonitor(Strict):
    enabled:bool=Field(strict=True)
    interval_seconds:int=Field(ge=300,le=3600,strict=True)

class PublicMonitor(Strict):
    enabled:bool=Field(strict=True)
    interval_seconds:int=Field(ge=30,le=300,strict=True)

class DelaySettings(Strict):
    enabled:bool=Field(strict=True)
    mode:Literal['auto','rio','look']

class SourceEnabled(Strict):
    enabled:bool=Field(strict=True)

class RecognitionText(Strict):
    event_id:int=Field(ge=1)
    text:str=Field(min_length=1,max_length=4000)

class Source(Strict):
    code:str=Field(pattern=r'^[a-z0-9][a-z0-9_-]{0,39}$')
    name:str=Field(min_length=1,max_length=120)
    role:Literal['preliminary','verifier']='preliminary'
    origin:str=Field(default='',max_length=80,pattern=r'^[a-z0-9_-]*$')
class Intake(Strict):
    source:str=Field(pattern=r'^[a-z0-9][a-z0-9_-]{0,39}$')
    message_id:str=Field(pattern=r'^[a-zA-Z0-9._:-]{1,120}$')
    event_id:int=Field(ge=1)
    label:str=Field(min_length=1,max_length=80)
    date:date
    time:str=Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')
    position:int=Field(ge=1,le=20)
    number:str=Field(pattern=r'^[0-9]{1,8}$')

def create_app(db_path=None,inbox_path=None,clock=None,federal_fetch=None,public_fetch=None,delays_fetch=None,update_root=None):
    now=clock or (lambda: datetime.now(timezone.utc))
    updates_root=Path(update_root or ROOT)
    def stamp(): return now().isoformat(timespec="milliseconds")
    path=Path(db_path or os.environ.get('KIARA_DB',ROOT/'dados'/'estudio.sqlite'))
    path.parent.mkdir(parents=True,exist_ok=True)
    inbox=Path(inbox_path or path.parent/'entrada')
    for d in (inbox,inbox/'processados',inbox/'rejeitados',inbox/'em_processamento'):
        d.mkdir(parents=True,exist_ok=True)
    animals_root=path.parent/'animais'
    animals_root.mkdir(exist_ok=True)
    audio_root=path.parent/'audio'; audio_root.mkdir(exist_ok=True)
    audio_bundled=ROOT/'web'/'assets'/'audio'
    obs=obs_bridge.Bridge()
    fetch_federal=federal_fetch or federal_source.fetch
    fetch_public=public_fetch or public_results.fetch
    fetch_delays=delays_fetch or external_delays.fetch
    federal_lock=threading.Lock()
    public_lock=threading.Lock()
    delays_lock=threading.Lock()
    backups=recovery.Backups(path)
    log=recovery.logger(path)
    stop=threading.Event()
    monitor={'state':'parado','last_scan':None,'last_error':None}
    local_health=stability.WorkerHealth(45); federal_health=stability.WorkerHealth(90)
    process_metrics=stability.ProcessMetrics()
    @contextmanager
    def db(write=False):
        with closing(sqlite3.connect(path,timeout=5)) as conn:
            conn.row_factory=sqlite3.Row
            conn.execute('PRAGMA foreign_keys=ON')
            if write: conn.execute('BEGIN IMMEDIATE')
            with conn: yield conn
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,label TEXT NOT NULL,date TEXT NOT NULL,time TEXT NOT NULL,slots INTEGER NOT NULL,digits INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS entries(event_id INTEGER REFERENCES events(id),position INTEGER,number TEXT NOT NULL,status TEXT NOT NULL,source TEXT NOT NULL,updated TEXT NOT NULL,PRIMARY KEY(event_id,position));
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,event_id INTEGER REFERENCES events(id),position INTEGER,action TEXT,old_number TEXT,new_number TEXT,source TEXT,at TEXT);
        CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1),event_id INTEGER REFERENCES events(id));
        INSERT OR IGNORE INTO state(id,event_id) VALUES(1,NULL);
        CREATE TABLE IF NOT EXISTS sources(code TEXT PRIMARY KEY,name TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS receipts(id INTEGER PRIMARY KEY,source TEXT NOT NULL REFERENCES sources(code),message_id TEXT NOT NULL,event_id INTEGER NOT NULL REFERENCES events(id),position INTEGER NOT NULL,number TEXT NOT NULL,payload TEXT NOT NULL,outcome TEXT NOT NULL,at TEXT NOT NULL,UNIQUE(source,message_id));
        CREATE TABLE IF NOT EXISTS intake_errors(id INTEGER PRIMARY KEY,filename TEXT,reason TEXT,at TEXT NOT NULL);''')
        columns={r['name'] for r in c.execute('PRAGMA table_info(sources)')}
        if 'role' not in columns: c.execute("ALTER TABLE sources ADD COLUMN role TEXT NOT NULL DEFAULT 'preliminary'")
        if 'origin' not in columns: c.execute("ALTER TABLE sources ADD COLUMN origin TEXT NOT NULL DEFAULT ''")
        scheduling.initialize(c)
        announcements.initialize(c)
        historical.initialize(c)
        external_delays.initialize(c)
        layout.initialize(c)
        audio_media.initialize(c)
        recovery.initialize(c)
        federal_source.initialize(c)
        federal_source.initialize_archive(c)
        federal_source.initialize_monitor(c)
        multimodal.initialize(c)
        source_health.initialize(c)
        c.execute('''CREATE TABLE IF NOT EXISTS public_monitor(id INTEGER PRIMARY KEY CHECK(id=1),enabled INTEGER NOT NULL,interval_seconds INTEGER NOT NULL,last_check TEXT)''')
        c.execute('INSERT OR IGNORE INTO public_monitor(id,enabled,interval_seconds) VALUES(1,0,30)')
        c.execute('''CREATE TABLE IF NOT EXISTS public_fetches(code TEXT PRIMARY KEY,checked TEXT,observations INTEGER NOT NULL DEFAULT 0,matched INTEGER NOT NULL DEFAULT 0,error TEXT)''')
        for provider in ('resultadofacil','bichocerto'):
            for market in ('rio','look'):
                code=('rf' if provider=='resultadofacil' else 'bc')+'_'+market
                c.execute('INSERT OR IGNORE INTO sources(code,name,created,role,origin,enabled) VALUES(?,?,?,?,?,1)',
                          (code,provider+' · '+market.upper(),stamp(),'verifier',provider))
                c.execute('INSERT OR IGNORE INTO public_fetches(code) VALUES(?)',(code,))
        c.executescript('''CREATE TABLE IF NOT EXISTS palpite_settings(id INTEGER PRIMARY KEY CHECK(id=1),show INTEGER NOT NULL DEFAULT 0,window_minutes INTEGER NOT NULL DEFAULT 120);
        INSERT OR IGNORE INTO palpite_settings(id,show,window_minutes) VALUES(1,0,120);
        CREATE TABLE IF NOT EXISTS palpite_imports(id INTEGER PRIMARY KEY,event_id INTEGER NOT NULL REFERENCES events(id),name TEXT NOT NULL,candidates TEXT NOT NULL,selected TEXT,status TEXT NOT NULL,created TEXT NOT NULL);''')
    def verification(c,eid,pos):
        votes=[dict(r) for r in c.execute("""SELECT r.source,s.origin,r.number,r.at,r.id AS receipt_id FROM receipts r
            JOIN sources s ON s.code=r.source WHERE s.role='verifier' AND r.event_id=? AND r.position=?
            AND r.id=(SELECT max(x.id) FROM receipts x WHERE x.source=r.source AND x.event_id=r.event_id AND x.position=r.position)
            ORDER BY r.source""",(eid,pos))]
        locked=bool(c.execute("SELECT 1 FROM audit WHERE event_id=? AND position=? AND action IN ('confirm','correct') LIMIT 1",(eid,pos)).fetchone())
        origins={r['origin'] for r in votes}; numbers={r['number'] for r in votes}
        state='manual_locked' if locked else 'conflict' if len(numbers)>1 else 'consensus' if len(origins)>=2 else 'pending'
        return {'position':pos,'state':state,'origins':len(origins),'votes':votes}
    def receive(p: Intake):
        payload=json.dumps(p.model_dump(mode='json'),sort_keys=True,ensure_ascii=False)
        with db(True) as c:
            source=c.execute('SELECT * FROM sources WHERE code=?',(p.source,)).fetchone()
            if not source: raise HTTPException(404,'Fonte não cadastrada.')
            if not source['enabled']: raise HTTPException(409,'Fonte pausada pelo operador.')
            previous=c.execute('SELECT * FROM receipts WHERE source=? AND message_id=?',(p.source,p.message_id)).fetchone()
            if previous:
                if previous['payload']!=payload: raise HTTPException(409,'Identificador já utilizado com conteúdo diferente.')
                return {'outcome':'duplicate','original_outcome':previous['outcome']}
            event=c.execute('SELECT * FROM events WHERE id=?',(p.event_id,)).fetchone()
            if not event: raise HTTPException(404,'Sessão inexistente.')
            if (event['label'],event['date'],event['time'])!=(p.label,p.date.isoformat(),p.time):
                raise HTTPException(400,'Identificação, data ou horário divergem da sessão.')
            if p.position>event['slots'] or len(p.number)!=event['digits']:
                raise HTTPException(400,'Posição ou quantidade de dígitos incorreta.')
            old=c.execute('SELECT * FROM entries WHERE event_id=? AND position=?',(p.event_id,p.position)).fetchone()
            at=stamp(); origin=source['name']+' ['+p.source+']'
            if not old:
                outcome='accepted'; action='receive'
                c.execute('INSERT INTO entries VALUES(?,?,?,?,?,?)',(p.event_id,p.position,p.number,'preliminar',origin,at))
            elif old['number']!=p.number:
                outcome='conflict'; action='conflict'
            else:
                outcome='agreement'; action='agreement'
            c.execute('INSERT INTO receipts(source,message_id,event_id,position,number,payload,outcome,at) VALUES(?,?,?,?,?,?,?,?)',(p.source,p.message_id,p.event_id,p.position,p.number,payload,outcome,at))
            c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',(p.event_id,p.position,action,old['number'] if old else None,p.number,origin,at))
            checked=verification(c,p.event_id,p.position)
            if source['role']=='verifier' and checked['state']=='consensus':
                agreed=checked['votes'][0]['number']
                current=c.execute('SELECT * FROM entries WHERE event_id=? AND position=?',(p.event_id,p.position)).fetchone()
                if current['number']!=agreed or current['status']=='preliminar':
                    corrected=current['number']!=agreed
                    status='corrigido' if corrected else 'confirmado'
                    action='auto_correct' if corrected else 'auto_confirm'
                    origin='Conferência local: '+', '.join(sorted({v['source'] for v in checked['votes']}))
                    c.execute('UPDATE entries SET number=?,status=?,source=?,updated=? WHERE event_id=? AND position=?',(agreed,status,origin,at,p.event_id,p.position))
                    c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',(p.event_id,p.position,action,current['number'],agreed,origin,at))
            return {'outcome':outcome,'event_id':p.event_id,'position':p.position,'number':p.number,'verification':checked['state']}
    def scan():
        # Producers must write a .tmp then rename to .json in the same directory.
        # Claim before reading; interrupted claims are retried with durable receipt IDs.
        for f in sorted(inbox.glob('*.json'))[:100]:
            if f.is_symlink() or not f.is_file(): continue
            target=inbox/'em_processamento'/(uuid.uuid4().hex+'_'+f.name)
            try: f.rename(target)
            except OSError: continue
        for f in sorted((inbox/'em_processamento').glob('*.json'))[:100]:
            if f.is_symlink() or not f.is_file(): continue
            dest='processados'
            try:
                with f.open('rb') as stream: raw=stream.read(32769)
                if len(raw)>32768: raise ValueError('Arquivo acima de 32 KiB.')
                receive(Intake.model_validate_json(raw))
            except (HTTPException, ValidationError, ValueError) as exc:
                dest='rejeitados'
                reason=str(exc.detail) if isinstance(exc,HTTPException) else 'JSON inválido ou acima do limite.'
                with db(True) as c:
                    c.execute('INSERT INTO intake_errors(filename,reason,at) VALUES(?,?,?)',(f.name,reason,stamp()))
            f.rename(inbox/dest/f.name)
        monitor['last_scan']=stamp()
    def watch():
        monitor['state']='monitorando'; local_health.start()
        try:
            while not stop.is_set():
                local_health.begin(); ok=True
                try:
                    scan()
                    with db(True) as c: scheduling.generate(c,now())
                    monitor['last_error']=None
                except Exception as exc:
                    ok=False; error=type(exc).__name__+': '+str(exc)[:200]
                    if monitor['last_error']!=error: log.error('Falha no monitor local: %s',type(exc).__name__)
                    monitor['last_error']=error
                try: backups.tick()
                except recovery.RecoveryError:
                    ok=False; log.warning('Falha no backup automático; nova tentativa em 60 segundos.')
                local_health.finish(ok)
                stop.wait(.75)
        finally:
            local_health.stop(); monitor['state']='parado'

    def public_status(c):
        row=c.execute('SELECT enabled,interval_seconds,last_check FROM public_monitor WHERE id=1').fetchone()
        return {'enabled':bool(row['enabled']),'interval_seconds':row['interval_seconds'],'last_check':row['last_check'],
                'busy':public_lock.locked(),'scope':'portais_publicos_nao_oficiais',
                'sources':[dict(r) for r in c.execute('''SELECT f.code,s.name,s.enabled,f.checked,f.observations,f.matched,f.error
                    FROM public_fetches f JOIN sources s ON s.code=f.code ORDER BY f.code''')]}

    def refresh_public(markets=None):
        if not public_lock.acquire(blocking=False): raise HTTPException(409,'Consulta de portais em andamento.')
        accepted=0; observed=0; matched=0; errors=[]
        try:
            with db() as c:
                events=[dict(r) for r in c.execute('SELECT * FROM events WHERE date>=? ORDER BY date,time,id',
                                                   ((now().astimezone(scheduling.LOCAL).date()-timedelta(days=1)).isoformat(),))]
                sources={r['code']:dict(r) for r in c.execute('SELECT code,enabled,role,origin FROM sources')}
            for (provider,market),url in public_results.URLS.items():
                if markets is not None and market not in markets: continue
                code=('rf' if provider=='resultadofacil' else 'bc')+'_'+market
                source=sources.get(code)
                if not source or not source['enabled']: continue
                if source['role']!='verifier' or source['origin']!=provider:
                    errors.append(code)
                    with db(True) as c:
                        c.execute('UPDATE public_fetches SET checked=?,error=? WHERE code=?',
                                  (stamp(),'Cadastro da fonte diverge do portal esperado; consulta bloqueada.',code))
                    continue
                count=0; linked=0; problem=None
                try:
                    cards=public_results.parse_page(fetch_public(provider,market),provider,market)
                    count=len(cards);observed+=count
                    for card in cards:
                        event=public_results.match_event(card,events)
                        if event is None: continue
                        linked+=1;matched+=1
                        for position,number in enumerate(card.prizes,1):
                            message_id=f'{card.date}:{card.time}:{position}:{number}'
                            result=receive(Intake(source=code,message_id=message_id,event_id=event['id'],
                                                  label=event['label'],date=date.fromisoformat(event['date']),time=event['time'],
                                                  position=position,number=number))
                            if result['outcome']!='duplicate': accepted+=1
                except (public_results.SourceError,HTTPException,ValueError) as exc:
                    problem=str(exc)[:200];errors.append(code)
                with db(True) as c:
                    c.execute('UPDATE public_fetches SET checked=?,observations=?,matched=?,error=? WHERE code=?',
                              (stamp(),count,linked,problem,code))
            with db(True) as c:
                c.execute('UPDATE public_monitor SET last_check=? WHERE id=1',(stamp(),))
            return {'accepted':accepted,'observed':observed,'matched':matched,'errors':errors,
                    'scope':'portais_publicos_nao_oficiais'}
        finally:
            public_lock.release()

    def watch_public():
        while not stop.is_set():
            try:
                with db() as c:
                    state=public_status(c)
                    events=[dict(r) for r in c.execute('SELECT label,date,time,digits FROM events WHERE date>=?',
                                      ((now().astimezone(scheduling.LOCAL).date()-timedelta(days=1)).isoformat(),))]
                markets=public_results.active_markets(events,now())
                last=datetime.fromisoformat(state['last_check']) if state['last_check'] else None
                delay=max(state['interval_seconds'],90) if any(s['error'] for s in state['sources']) else state['interval_seconds']
                if state['enabled'] and markets and (last is None or now()>=last+timedelta(seconds=delay)):
                    refresh_public(markets)
            except Exception as exc:
                log.warning('Monitor de portais: %s',type(exc).__name__)
            stop.wait(1)

    def refresh_delays():
        if not delays_lock.acquire(blocking=False):
            raise HTTPException(409,'Consulta de atrasados em andamento.')
        updated=[];errors=[]
        try:
            for market in external_delays.MARKETS:
                checked=now()
                try:
                    parsed=external_delays.parse(fetch_delays(market),market)
                    with db(True) as c: external_delays.save(c,parsed,checked)
                    updated.append(market)
                except (external_delays.DelayError,ValueError) as exc:
                    errors.append(market)
                    with db(True) as c: external_delays.failure(c,market,checked,str(exc))
            with db(True) as c:
                c.execute('UPDATE delays_config SET last_check=? WHERE id=1',(now().isoformat(),))
                current=external_delays.status(c,now())
            return {'updated':updated,'errors':errors,'status':current}
        finally:
            delays_lock.release()

    def watch_delays():
        while not stop.is_set():
            try:
                with db() as c: state=external_delays.status(c,now())
                previous=datetime.fromisoformat(state['last_check']) if state['last_check'] else None
                if state['enabled'] and (previous is None or now()>=previous+timedelta(seconds=state['interval_seconds'])):
                    refresh_delays()
            except Exception as exc:
                log.warning('Monitor de atrasados: %s',type(exc).__name__)
            stop.wait(2)
    @asynccontextmanager
    async def lifespan(app):
        stop.clear(); worker=threading.Thread(target=watch,daemon=True); worker.start()
        external_worker=threading.Thread(target=watch_federal,daemon=True); external_worker.start()
        public_worker=threading.Thread(target=watch_public,daemon=True); public_worker.start()
        delays_worker=threading.Thread(target=watch_delays,daemon=True); delays_worker.start()
        try: yield
        finally: stop.set(); worker.join(timeout=6); external_worker.join(timeout=10); public_worker.join(timeout=35); delays_worker.join(timeout=20); obs.disconnect()
    app=FastAPI(title='Kiara local',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.key=secrets.token_urlsafe(32)
    @app.exception_handler(RequestValidationError)
    async def safe_validation(request,exc):
        if request.url.path=='/api/obs/connect': return JSONResponse({'detail':'Porta ou senha inválida.'},422)
        from fastapi.exception_handlers import request_validation_exception_handler
        return await request_validation_exception_handler(request,exc)
    @app.middleware('http')
    async def local_only(request:Request,call_next):
        if request.headers.get('host') not in HOSTS:
            return JSONResponse({'detail':'Endereço local inválido'},400)
        if request.method not in ('GET','HEAD') and request.headers.get('origin') not in ORIGINS|{None}:
            return JSONResponse({'detail':'Origem não autorizada'},403)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        if request.url.path == '/preview':
            response.headers['X-Frame-Options']='SAMEORIGIN'
            response.headers['Content-Security-Policy']=response.headers['Content-Security-Policy'].replace("frame-ancestors 'none'","frame-ancestors 'self'")
        elif request.url.path in ('/', '/controle', '/editor'):
            response.headers['Content-Security-Policy'] += "; frame-src 'self'"
            if request.url.path in ('/', '/controle'):
                response.headers['Content-Security-Policy'] += "; media-src 'self' blob:"
        return response
    def auth(request:Request):
        if not secrets.compare_digest(request.headers.get('x-kiara-key',''),app.state.key):
            raise HTTPException(403,'Abra a central local e atualize a página.')
    def page(name):
        return HTMLResponse((ROOT/'web'/name).read_text(encoding='utf-8').replace('__KEY__',app.state.key))
    @app.get('/')
    @app.get('/controle')
    def control(): return page('control.html')
    @app.get('/editor')
    def editor(): return page('editor.html')
    @app.get('/api/layout',dependencies=[Depends(auth)])
    def get_layout():
        with db() as c: return layout.read(c)
    @app.put('/api/layout',dependencies=[Depends(auth)])
    def set_layout(p:layout.Layout):
        with db(True) as c: return layout.write(c,p)
    @app.post('/api/layout/reset',dependencies=[Depends(auth)])
    def reset_layout():
        with db(True) as c: return layout.write(c,layout.default())
    @app.get('/live')
    def live():
        return HTMLResponse((ROOT/'web'/'live.html').read_text(encoding='utf-8').replace('__FEED__','/api/saida'))
    @app.get('/preview')
    def preview():
        return HTMLResponse((ROOT/'web'/'live.html').read_text(encoding='utf-8').replace('__FEED__','/api/live'))
    @app.get('/api/startup')
    def startup_status():
        return {'startup':os.environ.get('KIARA_STARTUP_TOKEN',''), 'ready':True}

    @app.get('/api/updates/status',dependencies=[Depends(auth)])
    def update_status():
        try: return {'current':online_updates.version(updates_root),'repository':online_updates.read_channel(updates_root)}
        except online_updates.UpdateError as exc: raise HTTPException(400,str(exc)) from exc

    @app.put('/api/updates/channel',dependencies=[Depends(auth)])
    def update_channel(p:UpdateChannel):
        try: repo=online_updates.save_channel(updates_root,p.repository)
        except online_updates.UpdateError as exc: raise HTTPException(400,str(exc)) from exc
        return {'current':online_updates.version(updates_root),'repository':repo}

    @app.post('/api/updates/check',dependencies=[Depends(auth)])
    def update_check():
        try:
            repo=online_updates.read_channel(updates_root)
            if not repo: raise HTTPException(409,'Canal ainda não configurado.')
            return online_updates.fetch_release(repo,online_updates.version(updates_root))
        except online_updates.UpdateError as exc: raise HTTPException(502,str(exc)) from exc

    @app.get('/api/live')
    def snapshot():
        with db(True) as c:
            t=now(); scheduling.generate(c,t)
            view=scheduling.view(c,t,verification)
            view['historical']=historical.public_cards(c,view,t,verification)
            view['layout']=layout.read(c)
            view['last_federal']=broadcast_visual.last_federal(c,t,verification)
            view['animal']=animal_media.selection(animals_root,view)
            view['audio']=audio_media.public(c,audio_root,audio_bundled)
            view['emergency']=recovery.emergency(c)
            if view['emergency']:
                view.update(scene='waiting',panels=[],event=None,entries=[],next_event=None,expired=[],historical=None,animal=None,last_federal=None)
                view['audio'].update(enabled=False,muted=True,url=None)
            options=dict(c.execute('SELECT show,window_minutes FROM palpite_settings WHERE id=1').fetchone())
            awaiting=bool(view['panels']) and any(
                p['phase'] in ('countdown','awaiting') or
                (p['phase']=='manual' and len([r for r in p['entries'] if r['position']<=5 and r['status'] in ('confirmado','corrigido') and r['verification'] in ('consensus','manual_locked')])<5)
                for p in view['panels'])
            view['results_history']=results_rotation.build(c,t,awaiting,options['window_minutes'],verification)
            if not view['emergency'] and (view['panels'] or view['results_history']['rotation']):
                external_cards=external_delays.cards(c,t)
                delay_mode=c.execute('SELECT mode FROM delays_config WHERE id=1').fetchone()[0]
                if external_cards or delay_mode!='auto':
                    view['historical']={'rotation_seconds':60,'cards':external_cards,
                                        'active_index':int(t.timestamp()//60)%len(external_cards) if external_cards else None}
            chosen=(view['panels'][0]['event']['id'] if view['panels'] else
                    view['results_history']['rotation'][view['results_history']['active_index']]['event']['id'] if view['results_history']['rotation'] else
                    view['next_event']['event']['id'] if view['next_event'] else None)
            imported=c.execute("SELECT selected FROM palpite_imports WHERE event_id=? AND status='active' ORDER BY id DESC LIMIT 1",(chosen,)).fetchone() if chosen else None
            predictions=json.loads(imported['selected']) if imported else []
            verified=[];numbers=[]
            if chosen:
                for pos in range(1,6):
                    row=c.execute('SELECT number,status FROM entries WHERE event_id=? AND position=?',(chosen,pos)).fetchone()
                    ok=bool(row and row['status'] in ('confirmado','corrigido') and verification(c,chosen,pos)['state'] in ('consensus','manual_locked'))
                    numbers.append(row['number'] if ok else None);verified.append(ok)
            assessed=palpites.evaluate(predictions,numbers,verified)
            view['palpites']={'visible':bool(options['show']) and not view['emergency'],'event_id':chosen,
                              'items':assessed if options['show'] and not view['emergency'] else [],
                              'bingo':bool(options['show'] and not view['emergency'] and any(x['bingo'] for x in assessed)),
                              'scope':'Conferência local; confirmação oficial externa não comprovada.'}
            return view

    @app.get('/api/saida')
    def output_snapshot():
        # Same local rehearsal state, but no unconfirmed or contested numbers
        # in the OBS-facing feed. Preserve position markers for transitions.
        view=snapshot()
        with db() as c:
          for panel in view['panels']:
            rows=[{
                'position':r['position'],
                'number':r['number'] if r['status'] in ('confirmado','corrigido') and r['verification'] in ('consensus','manual_locked') else None,
                'status':r['status'] if r['verification'] in ('consensus','manual_locked') else 'preliminar',
                'verification':r['verification'],
            } for r in panel['entries']]
            panel['entries']=announcements.overlay(c,panel,rows,now())
        view['entries']=view['panels'][0]['entries'] if view['panels'] else []
        view['output_policy']='operator_announcements' if any(r['status']=='anunciado' for p in view['panels'] for r in p['entries']) else 'confirmed_only_local'
        return view

    @app.get('/api/palpites/settings',dependencies=[Depends(auth)])
    def get_palpite_settings():
        with db() as c:
            row=c.execute('SELECT show,window_minutes FROM palpite_settings WHERE id=1').fetchone()
            return {'show':bool(row['show']),'window_minutes':row['window_minutes']}

    @app.put('/api/palpites/settings',dependencies=[Depends(auth)])
    def set_palpite_settings(p:PalpiteSettings):
        with db(True) as c:
            c.execute('UPDATE palpite_settings SET show=?,window_minutes=? WHERE id=1',(int(p.show),p.window_minutes))
        return p.model_dump()

    @app.post('/api/palpites/import',dependencies=[Depends(auth)])
    async def import_palpites(request:Request,event_id:int):
        if request.headers.get('content-type','').split(';')[0].strip()!='application/pdf':
            raise HTTPException(415,'Envie um PDF.')
        with db() as c:
            event=c.execute('SELECT id,digits FROM events WHERE id=?',(event_id,)).fetchone()
        if not event: raise HTTPException(404,'Sessão inexistente.')
        if event['digits']!=4: raise HTTPException(422,'Palpites desta modalidade exigem prêmios de quatro dígitos.')
        raw=await request.body()
        try: candidates=palpites.extract_pdf(raw)
        except ValueError as exc: raise HTTPException(422,str(exc)) from None
        if len(candidates)>200: raise HTTPException(422,'Mais de 200 palpites; divida o arquivo.')
        with db(True) as c:
            pid=c.execute('INSERT INTO palpite_imports(event_id,name,candidates,selected,status,created) VALUES(?,?,?,?,?,?)',
                          (event_id,'PDF de palpites',json.dumps(candidates,ensure_ascii=False),None,'draft',stamp())).lastrowid
        return {'id':pid,'event_id':event_id,'candidates':candidates,'status':'draft'}

    @app.put('/api/palpites/{pid}/activate',dependencies=[Depends(auth)])
    def activate_palpites(pid:int,p:PalpiteActivation):
        with db(True) as c:
            row=c.execute('SELECT * FROM palpite_imports WHERE id=?',(pid,)).fetchone()
            if not row: raise HTTPException(404,'Importação não encontrada.')
            if row['status']!='draft': raise HTTPException(409,'Esta importação já foi revisada.')
            candidates=json.loads(row['candidates'])
            if len(set(p.selected))!=len(p.selected) or any(i<0 or i>=len(candidates) for i in p.selected):
                raise HTTPException(422,'Seleção de palpites inválida.')
            chosen=[candidates[i] for i in p.selected]
            c.execute("UPDATE palpite_imports SET status='archived' WHERE event_id=? AND status='active'",(row['event_id'],))
            c.execute("UPDATE palpite_imports SET selected=?,status='active' WHERE id=?",(json.dumps(chosen,ensure_ascii=False),pid))
        return {'id':pid,'event_id':row['event_id'],'selected':chosen,'status':'active'}

    @app.get('/api/palpites',dependencies=[Depends(auth)])
    def list_palpites(event_id:int):
        with db() as c:
            if not c.execute('SELECT 1 FROM events WHERE id=?',(event_id,)).fetchone(): raise HTTPException(404,'Sessão inexistente.')
            return [{'id':r['id'],'status':r['status'],'created':r['created'],
                     'candidates':json.loads(r['candidates']),'selected':json.loads(r['selected']) if r['selected'] else []}
                    for r in c.execute('SELECT * FROM palpite_imports WHERE event_id=? ORDER BY id DESC LIMIT 20',(event_id,))]

    def obs_call(fn,*args):
        try: return fn(*args)
        except obs_bridge.BridgeError as e: raise HTTPException(409,str(e)) from None
    @app.get('/api/federal',dependencies=[Depends(auth)])
    def federal_status():
        with db() as c: return federal_source.read(c,now())
    def refresh_federal():
        if not federal_lock.acquire(blocking=False): raise HTTPException(409,'Consulta em andamento.')
        started=monotonic()
        try:
            try:
                raw=fetch_federal()
                result=federal_source.parse(raw,now())
                with db(True) as c:
                    federal_source.record(c,result,now())
                    federal_source.archive(c,result,raw,now())
                    source_health.federal_attempt(c,round((monotonic()-started)*1000),True)
            except federal_source.SourceError as exc:
                with db(True) as c:
                    federal_source.fail(c,exc,now())
                    source_health.federal_attempt(c,round((monotonic()-started)*1000),False)
            with db() as c: return federal_source.read(c,now())
        finally: federal_lock.release()
    def watch_federal():
        federal_health.start()
        try:
            while not stop.is_set():
                federal_health.begin(); ok=True
                try:
                    with db() as c: state=federal_source.monitor_state(c,now())
                    if state['due'] and not stop.is_set():
                        try: refresh_federal()
                        except HTTPException as exc:
                            if exc.status_code!=409: raise
                except Exception as exc:
                    ok=False; log.warning('Monitor Federal: %s',type(exc).__name__)
                federal_health.finish(ok)
                stop.wait(1 if ok else 60)
        finally: federal_health.stop()
    @app.post('/api/federal/refresh',dependencies=[Depends(auth)])
    def federal_refresh(): return refresh_federal()
    @app.get('/api/federal/monitor',dependencies=[Depends(auth)])
    def federal_monitor():
        with db() as c: state=federal_source.monitor_state(c,now())
        return dict(state,busy=federal_lock.locked())
    @app.put('/api/federal/monitor',dependencies=[Depends(auth)])
    def configure_federal_monitor(p:FederalMonitor):
        with db(True) as c:
            c.execute('UPDATE federal_monitor SET enabled=?, interval_seconds=? WHERE id=1',(int(p.enabled),p.interval_seconds))
            return federal_source.monitor_state(c,now())
    @app.get('/api/federal/history',dependencies=[Depends(auth)])
    def federal_history():
        with db() as c: return federal_source.history(c,now())
    @app.get('/api/federal/compare/{eid}',dependencies=[Depends(auth)])
    def federal_compare(eid:int,contest:int):
        with db() as c:
            try: result=federal_source.compare(c,eid,contest)
            except federal_source.SourceError as e: raise HTTPException(409,str(e)) from None
            if result is None: raise HTTPException(404,'Sessão ou concurso não encontrado.')
            return result
    @app.get('/api/obs',dependencies=[Depends(auth)])
    def obs_status(): return obs.status()
    @app.post('/api/obs/connect',dependencies=[Depends(auth)])
    def obs_connect(p:obs_bridge.Connect): return obs.configure(p.port,p.password.get_secret_value())
    @app.post('/api/obs/disconnect',dependencies=[Depends(auth)])
    def obs_disconnect(): obs.disconnect();return obs.status()
    @app.post('/api/obs/setup',dependencies=[Depends(auth)])
    def obs_setup(): return obs_call(obs.setup)
    @app.post('/api/obs/activate',dependencies=[Depends(auth)])
    def obs_activate(): return obs_call(obs.activate)
    @app.post('/api/obs/audio',dependencies=[Depends(auth)])
    def obs_audio(p:obs_bridge.Audio): return obs_call(obs.audio,p.muted,p.volume)
    @app.get('/api/audio',dependencies=[Depends(auth)])
    def audio_catalog():
        with db() as c: return {'settings':audio_media.read(c),'tracks':audio_media.catalog(audio_root,audio_bundled)}
    @app.put('/api/audio',dependencies=[Depends(auth)])
    def audio_config(s:audio_media.Settings):
        if s.enabled and (not s.rights_confirmed or not audio_media.target(audio_root,audio_bundled,s.track).is_file()):
            raise HTTPException(422,'Confirme os direitos de uso e selecione um MP3 disponível.')
        with db(True) as c: return audio_media.write(c,s)
    @app.put('/api/audio/{track}',dependencies=[Depends(auth)])
    async def audio_upload(track:audio_media.Track,request:Request):
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>audio_media.LIMIT: raise HTTPException(413,'Arquivo acima de 20 MiB.')
            raw.extend(chunk)
        # Disable old authorization before replacing selected media, even if validation fails.
        with db(True) as c:
            s=audio_media.read(c)
            if s.track==track and track!='cover': audio_media.write(c,s.model_copy(update={'enabled':False,'rights_confirmed':False}))
        await run_in_threadpool(audio_media.save,audio_root,audio_bundled,track,bytes(raw))
        return {'tracks':audio_media.catalog(audio_root,audio_bundled)}
    @app.get('/media/audio/{track}')
    def audio_file(track:audio_media.Track):
        p=audio_media.target(audio_root,audio_bundled,track)
        if not p.is_file(): raise HTTPException(404,'Música não cadastrada.')
        return FileResponse(p,media_type='audio/mpeg')
    @app.get('/api/animals',dependencies=[Depends(auth)])
    def animals_catalog(): return animal_media.catalog(animals_root)
    @app.put('/api/animals/{group}/{kind}',dependencies=[Depends(auth)])
    async def animals_upload(group:int,kind:Literal['png','webm'],request:Request):
        animal_media.target(animals_root,group,kind)
        raw=await bounded_media(request)
        return await run_in_threadpool(animal_media.save,animals_root,group,kind,raw)
    @app.delete('/api/animals/{group}/{kind}',dependencies=[Depends(auth)])
    def animals_delete(group:int,kind:Literal['png','webm']):
        animal_media.target(animals_root,group,kind).unlink(missing_ok=True)
        return animal_media.row(animals_root,group)
    @app.get('/media/animals/{group}/{kind}')
    def animals_file(group:int,kind:Literal['png','webm']):
        f=animal_media.target(animals_root,group,kind)
        if not f.is_file(): raise HTTPException(404,'Arte ainda não cadastrada.')
        return FileResponse(f,media_type='image/png' if kind=='png' else 'video/webm')
    @app.post('/api/history/import',dependencies=[Depends(auth)])
    def history_import(p:historical.Import):
        with db(True) as c: return historical.import_csv(c,p.csv,now())
    @app.get('/api/history',dependencies=[Depends(auth)])
    def history_view(label:str,time:str):
        with db() as c: return historical.summary(c,label,time,now(),verification=verification)
    @app.get('/api/atrasados',dependencies=[Depends(auth)])
    def delays_status():
        with db() as c: return external_delays.status(c,now())
    @app.put('/api/atrasados',dependencies=[Depends(auth)])
    def delays_settings(p:DelaySettings):
        with db(True) as c:
            c.execute('UPDATE delays_config SET enabled=?,mode=? WHERE id=1',(int(p.enabled),p.mode))
            return external_delays.status(c,now())
    @app.post('/api/atrasados/consultar',dependencies=[Depends(auth)])
    def delays_check(): return refresh_delays()
    @app.get('/api/schedule',dependencies=[Depends(auth)])
    def schedule_status():
        with db(True) as c:
            t=now(); scheduling.generate(c,t)
            view=scheduling.view(c,t,verification)
            return {'rules':scheduling.rules(c),'automation':view['automation'],'scene':view['scene'],'next_event':view['next_event'],'expired':view['expired'],'panels':[{'event':p['event'],'phase':p['phase']} for p in view['panels']]}
    @app.post('/api/schedule/reference',dependencies=[Depends(auth)])
    def schedule_reference():
        with db(True) as c: return scheduling.import_reference(c,now())
    @app.post('/api/schedule/rules',status_code=201,dependencies=[Depends(auth)])
    def schedule_add(r:scheduling.Rule):
        with db(True) as c:
            for old in scheduling.rules(c):
                if old['enabled'] and scheduling.overlap(old,r.model_dump(mode='json')):
                    raise HTTPException(409,'Já existe regra ativa sobreposta para esta identificação e horário.')
            eid=c.execute('INSERT INTO schedule_rules(label,time,weekdays,exceptions,slots,digits,max_wait_minutes) VALUES(?,?,?,?,?,?,?)',(r.label,r.time,json.dumps(r.weekdays),json.dumps([d.isoformat() for d in r.exceptions]),r.slots,r.digits,r.max_wait_minutes)).lastrowid
            scheduling.generate(c,now())
            return {'id':eid}
    @app.post('/api/schedule/federal-date',status_code=201,dependencies=[Depends(auth)])
    def schedule_federal_date(p:scheduling.FederalDate):
        t=now(); ds=p.date.isoformat(); scheduled=datetime.fromisoformat(ds+'T'+p.time).replace(tzinfo=scheduling.LOCAL)
        if scheduled<=t: raise HTTPException(400,'Informe uma data e horário futuros.')
        candidate={'label':'Federal','time':p.time,'weekdays':[p.date.weekday()],'exceptions':[],'exact_date':ds}
        with db(True) as c:
            if any(r['enabled'] and scheduling.overlap(r,candidate) for r in scheduling.rules(c)):
                raise HTTPException(409,'Já existe programação Federal sobreposta. Confira a agenda antes de alterar.')
            rid=c.execute('INSERT INTO schedule_rules(label,time,weekdays,exceptions,slots,digits,max_wait_minutes,exact_date,source) VALUES(?,?,?,?,?,?,?,?,?)',('Federal',p.time,json.dumps(candidate['weekdays']),'[]',5,p.digits,180,ds,'CAIXA: data e horário declarados conferidos pelo operador')).lastrowid
            scheduling.generate(c,t)
            return {'id':rid,'date':ds,'source':'Conferência declarada pelo operador; não verificada automaticamente.'}
    @app.patch('/api/schedule/rules/{rid}',dependencies=[Depends(auth)])
    def schedule_enable(rid:int,p:scheduling.Enabled):
        with db(True) as c:
            all_rules=scheduling.rules(c); old=next((r for r in all_rules if r['id']==rid),None)
            if old is None: raise HTTPException(404,'Regra inexistente.')
            if p.enabled and any(r['id']!=rid and r['enabled'] and scheduling.overlap(r,old) for r in all_rules): raise HTTPException(409,'Outra regra ativa possui o mesmo horário e dia.')
            c.execute('UPDATE schedule_rules SET enabled=? WHERE id=?',(int(p.enabled),rid))
            scheduling.generate(c,now())
        return {'ok':True}
    @app.post('/api/schedule/mode',dependencies=[Depends(auth)])
    def schedule_mode(p:scheduling.Mode):
        with db(True) as c: scheduling.set_mode(c,p.mode)
        return {'mode':p.mode}
    @app.get('/api/events',dependencies=[Depends(auth)])
    def events():
        with db() as c: return [dict(r) for r in c.execute('SELECT * FROM events ORDER BY date DESC,time DESC,id DESC')]
    @app.post('/api/events',status_code=201,dependencies=[Depends(auth)])
    def new_event(e:Event):
        if not e.label.strip(): raise HTTPException(400,'Informe um título.')
        if e.time.tzinfo: raise HTTPException(400,'Informe horário local sem fuso.')
        with db(True) as c:
            cur=c.execute('INSERT INTO events(label,date,time,slots,digits) VALUES(?,?,?,?,?)',(e.label.strip(),e.date.isoformat(),e.time.strftime('%H:%M'),e.slots,e.digits))
            return {'id':cur.lastrowid}
    @app.post('/api/select',dependencies=[Depends(auth)])
    def select(s:Selection):
        with db(True) as c:
            if s.event_id is not None and not c.execute('SELECT id FROM events WHERE id=?',(s.event_id,)).fetchone(): raise HTTPException(404,'Sessão inexistente.')
            c.execute('UPDATE state SET event_id=? WHERE id=1',(s.event_id,))
            scheduling.set_mode(c,'manual')
        return {'ok':True}
    @app.post('/api/events/{eid}/entries',dependencies=[Depends(auth)])
    def record(eid:int,e:Entry):
        if not e.source.strip(): raise HTTPException(400,'Informe a origem.')
        conflict=False
        with db(True) as c:
            event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
            if not event: raise HTTPException(404,'Sessão inexistente.')
            if e.position>event['slots'] or not re.fullmatch('[0-9]{'+str(event['digits'])+'}',e.number): raise HTTPException(400,'Posição ou quantidade de dígitos incorreta.')
            old=c.execute('SELECT * FROM entries WHERE event_id=? AND position=?',(eid,e.position)).fetchone()
            if old and e.action=='receive' and old['number']!=e.number:
                c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',(eid,e.position,'conflict',old['number'],e.number,e.source.strip(),stamp()))
                conflict=True
            elif old and old['number']==e.number and (e.action=='receive' or (old['status'] in ('confirmado','corrigido') and verification(c,eid,e.position)['state']=='manual_locked')):
                return dict(old)
            else:
                corrected=old is not None and old['number']!=e.number
                status='corrigido' if corrected or (old and old['status']=='corrigido' and e.action=='confirm') else 'confirmado' if e.action=='confirm' else 'preliminar'
                action='correct' if corrected else e.action
                at=stamp()
                c.execute('INSERT INTO entries VALUES(?,?,?,?,?,?) ON CONFLICT(event_id,position) DO UPDATE SET number=excluded.number,status=excluded.status,source=excluded.source,updated=excluded.updated',(eid,e.position,e.number,status,e.source.strip(),at))
                c.execute('INSERT INTO audit(event_id,position,action,old_number,new_number,source,at) VALUES(?,?,?,?,?,?,?)',(eid,e.position,action,old['number'] if old else None,e.number,e.source.strip(),at))
        if conflict: raise HTTPException(409,'Leitura divergente. Valor anterior preservado; use conferência após verificar.')
        return {'event_id':eid,'position':e.position,'number':e.number,'status':status,'source':e.source.strip(),'updated':at}
    @app.get('/api/announcements/settings',dependencies=[Depends(auth)])
    def announcement_settings():
        with db() as c: return {'enabled':announcements.enabled(c)}
    @app.put('/api/announcements/settings',dependencies=[Depends(auth)])
    def set_announcement_settings(p:scheduling.Enabled):
        with db(True) as c: c.execute('UPDATE announcement_settings SET enabled=? WHERE id=1',(int(p.enabled),))
        return {'enabled':p.enabled}
    @app.get('/api/events/{eid}/announcements',dependencies=[Depends(auth)])
    def get_announcements(eid:int):
        with db() as c: return announcements.list_for_event(c,eid)
    @app.post('/api/events/{eid}/announcements',dependencies=[Depends(auth)])
    def post_announcement(eid:int,p:Announcement):
        with db(True) as c:
            if not announcements.enabled(c): raise HTTPException(409,'Ative explicitamente os anúncios provisórios na central.')
            event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
            if event is None: raise HTTPException(404,'Sessão inexistente.')
            try: return announcements.record(c,event,p.position,p.number,p.source,now())
            except ValueError as exc: raise HTTPException(400,str(exc)) from exc
    @app.delete('/api/events/{eid}/announcements/{position}',dependencies=[Depends(auth)])
    def delete_announcement(eid:int,position:int):
        with db(True) as c:
            event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
            if event is None: raise HTTPException(404,'Sessão inexistente.')
            return announcements.retract(c,event,position,now())
    @app.get('/api/events/{eid}/verification',dependencies=[Depends(auth)])
    def verification_status(eid:int):
        with db() as c:
            if not c.execute('SELECT id FROM events WHERE id=?',(eid,)).fetchone(): raise HTTPException(404,'Sessão inexistente.')
            return [verification(c,eid,r['position']) for r in c.execute('SELECT position FROM entries WHERE event_id=? ORDER BY position',(eid,))]
    @app.get('/api/events/{eid}/audit',dependencies=[Depends(auth)])
    def audit(eid:int):
        with db() as c: return [dict(r) for r in c.execute('SELECT * FROM audit WHERE event_id=? ORDER BY id',(eid,))]
    @app.post('/api/sources',status_code=201,dependencies=[Depends(auth)])
    def add_source(s:Source):
        if not s.name.strip(): raise HTTPException(400,'Informe nome da fonte.')
        if s.role=='verifier' and not s.origin: raise HTTPException(400,'Informe o identificador da origem real da fonte verificadora.')
        with db(True) as c:
            if c.execute('SELECT 1 FROM sources WHERE code=?',(s.code,)).fetchone(): raise HTTPException(409,'Código já cadastrado.')
            c.execute('INSERT INTO sources(code,name,created,role,origin) VALUES(?,?,?,?,?)',(s.code,s.name.strip(),stamp(),s.role,s.origin))
        return {'code':s.code,'name':s.name.strip(),'role':s.role,'origin':s.origin}
    @app.get('/api/sources',dependencies=[Depends(auth)])
    def sources():
        with db() as c: return [dict(r) for r in c.execute('SELECT * FROM sources ORDER BY code')]
    @app.get('/api/source-health',dependencies=[Depends(auth)])
    def sources_health():
        with db() as c: return source_health.snapshot(c,now(),federal_lock.locked())
    @app.get('/api/public-sources',dependencies=[Depends(auth)])
    def get_public_sources():
        with db() as c: return public_status(c)
    @app.put('/api/public-sources',dependencies=[Depends(auth)])
    def configure_public_sources(p:PublicMonitor):
        with db(True) as c:
            c.execute('UPDATE public_monitor SET enabled=?,interval_seconds=? WHERE id=1',
                      (int(p.enabled),p.interval_seconds))
            return public_status(c)
    @app.post('/api/public-sources/check',dependencies=[Depends(auth)])
    def public_check(): return refresh_public()
    @app.put('/api/source-health/{code}',dependencies=[Depends(auth)])
    def set_source_enabled(code:str,p:SourceEnabled):
        with db(True) as c:
            if not c.execute('UPDATE sources SET enabled=? WHERE code=?',(int(p.enabled),code)).rowcount:
                raise HTTPException(404,'Fonte não cadastrada.')
        return {'code':code,'enabled':p.enabled}
    @app.post('/api/intake',dependencies=[Depends(auth)])
    def intake(p:Intake): return receive(p)
    @app.get('/api/receipts',dependencies=[Depends(auth)])
    def receipts():
        with db() as c: return [dict(r) for r in c.execute('SELECT id,source,message_id,event_id,position,number,outcome,at FROM receipts ORDER BY id DESC LIMIT 100')]
    @app.get('/api/intake/status',dependencies=[Depends(auth)])
    def intake_status():
        with db() as c:
            return {'monitor':dict(monitor),'folder':str(inbox),'receipts':c.execute('SELECT count(*) FROM receipts').fetchone()[0],'errors':[dict(r) for r in c.execute('SELECT * FROM intake_errors ORDER BY id DESC LIMIT 20')],'external':public_status(c)}
    def recognition_event(eid):
        with db() as c:
            event=c.execute('SELECT * FROM events WHERE id=?',(eid,)).fetchone()
            if not event: raise HTTPException(404,'Sessão inexistente.')
            return dict(event)
    @app.get('/api/recognition/status',dependencies=[Depends(auth)])
    def recognition_status():
        return {'ocr':bool(recognition.tesseract_path()),'audio':recognition.audio_ready(),'mode':'ensaio com revisão manual','external':'não conectado'}
    @app.post('/api/recognition/text',dependencies=[Depends(auth)])
    def recognition_text(p:RecognitionText):
        e=recognition_event(p.event_id)
        try: found=recognition.candidates(p.text,e['slots'],e['digits'])
        except recognition.RecognitionError as exc: raise HTTPException(422,str(exc)) from exc
        with db(True) as c: limited=multimodal.record(c,e,'text',p.text.encode('utf-8'),found,stamp())
        return {'event':e,'text':p.text,'candidates':found,'requires_review':True,'engine':'texto fornecido pelo operador','observation_limit_reached':limited}
    async def bounded_media(request):
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>8*1024*1024: raise HTTPException(413,'Arquivo acima de 8 MiB.')
            raw.extend(chunk)
        return bytes(raw)
    @app.post('/api/recognition/media/{kind}',dependencies=[Depends(auth)])
    async def recognition_media(kind:Literal['image','audio'],event_id:int,request:Request):
        e=recognition_event(event_id)
        raw=await bounded_media(request)
        fn=recognition.scan_image if kind=='image' else recognition.transcribe_audio
        try: result=await run_in_threadpool(fn,raw,e['slots'],e['digits'])
        except recognition.RecognitionError as exc: raise HTTPException(422,str(exc)) from exc
        with db(True) as c: limited=multimodal.record(c,e,kind,raw,result.get('candidates',[]),stamp())
        return {'event':e,**result,'observation_limit_reached':limited}
    @app.get('/api/events/{eid}/multimodal',dependencies=[Depends(auth)])
    def multimodal_status(eid:int):
        recognition_event(eid)
        with db() as c: return multimodal.compare(c,eid)
    class Emergency(Strict):
        enabled:bool
    @app.get('/api/recovery',dependencies=[Depends(auth)])
    def recovery_status():
        with db() as c: return {'emergency':recovery.emergency(c),'backups':backups.list(),'backup_error':backups.last_error,'interval_hours':6,'scope':'Banco SQLite; mídias e arquivos de entrada não incluídos.'}
    @app.post('/api/recovery/backup',dependencies=[Depends(auth)])
    def create_backup():
        try: result=backups.create();log.info('Backup manual criado.');return result
        except recovery.RecoveryError as e: raise HTTPException(409,str(e)) from None
    @app.get('/api/recovery/backups/{name}',dependencies=[Depends(auth)])
    def download_backup(name:str):
        try: f=backups.target(name)
        except recovery.RecoveryError as e: raise HTTPException(404,str(e)) from None
        return FileResponse(f,filename=f.name,media_type='application/octet-stream')
    @app.put('/api/recovery/emergency',dependencies=[Depends(auth)])
    def emergency_mode(p:Emergency):
        with db(True) as c: recovery.set_emergency(c,p.enabled)
        log.info('Modo de emergência: %s',p.enabled)
        return {'emergency':p.enabled}
    @app.get('/api/stability',dependencies=[Depends(auth)])
    def stability_status():
        return {'process':process_metrics.snapshot(),'workers':{'local':local_health.snapshot(),'federal':federal_health.snapshot()},
                'disk_free_mib':stability.storage(path), 'backup_error':backups.last_error,
                'scope':'Processo do servidor local. Não inclui navegador, OBS ou confirmação de fontes externas.'}
    @app.get('/diagnostico',dependencies=[Depends(auth)])
    def diag():
        obs_state=obs.status()
        with db() as c:
            return {'banco':c.execute('PRAGMA quick_check').fetchone()[0],'modo':'ensaio local',
                    'fontes_externas':'Federal: consulta administrativa; Rio e Look: dois portais públicos não oficiais',
                    'portais_publicos':public_status(c),'atrasados':external_delays.status(c,now()),'entrada_local':dict(monitor),
                    'obs_websocket':obs_state,'agendamento':scheduling.mode(c),'porta':PORT}
    app.mount('/web',StaticFiles(directory=ROOT/'web',html=False),name='web')
    return app

if __name__=='__main__':
    import uvicorn, webbrowser, threading
    path=Path(os.environ.get('KIARA_DB',ROOT/'dados'/'estudio.sqlite'))
    try:
        with recovery.instance_lock(path), recovery.reserve_port(PORT) as sock:
            application=create_app(path)
            timer=threading.Timer(1.3,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}/controle'));timer.daemon=True
            if os.environ.get('KIARA_NO_BROWSER')!='1':timer.start()
            try: uvicorn.Server(uvicorn.Config(application,host='127.0.0.1',port=PORT,access_log=False)).run(sockets=[sock])
            finally: timer.cancel()
    except recovery.RecoveryError as e:
        print(str(e));raise SystemExit(1)
