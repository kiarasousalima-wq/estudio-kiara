"""Local OBS WebSocket 5 client. Credentials stay in memory; no streaming commands."""
import base64, hashlib, json, threading, time, uuid
import websocket
from pydantic import BaseModel, ConfigDict, Field, SecretStr

SCENE='Kiara - Ensaio local'
SOURCE='Kiara - Navegador 18900'
URL='http://127.0.0.1:18900/live'
class Connect(BaseModel):
    model_config=ConfigDict(extra='forbid')
    port:int=Field(default=4455,ge=1,le=65535)
    password:SecretStr=Field(max_length=512)
class Audio(BaseModel):
    model_config=ConfigDict(extra='forbid')
    muted:bool
    volume:int=Field(ge=0,le=100)
class BridgeError(Exception): pass
class Bridge:
    def __init__(self):
        self.lock=threading.RLock(); self.ws=None;self.port=4455;self._password=None; self.error='';self.retry_at=0
    def _close(self):
        if self.ws:
            try:self.ws.close(timeout=.2)
            except Exception:pass
        self.ws=None
    def disconnect(self):
        with self.lock:
            self._password=None;self._close();self.error='';self.retry_at=0
    def configure(self,port,password):
        with self.lock:
            self._close();self.port=port;self._password=password;self.retry_at=0;self.error=''
            return self.status()
    def _failure(self):
        self._close();self.retry_at=time.monotonic()+5;self.error='OBS indisponível ou autenticação recusada. Confira o servidor WebSocket e a senha.'
    def _connect(self):
        if self.ws:return
        if self._password is None:raise BridgeError('Conecte o OBS primeiro.')
        if time.monotonic()<self.retry_at:raise BridgeError(self.error)
        try:
            self.ws=websocket.create_connection(f'ws://127.0.0.1:{self.port}',timeout=2,suppress_origin=True,http_no_proxy=['127.0.0.1'])
            hello=json.loads(self.ws.recv()); d=hello['d']
            if hello['op']!=0 or d['rpcVersion']<1:raise ValueError()
            ident={'rpcVersion':1,'eventSubscriptions':0}
            if 'authentication' in d:
                auth=d['authentication']; secret=base64.b64encode(hashlib.sha256((self._password+auth['salt']).encode()).digest()).decode()
                ident['authentication']=base64.b64encode(hashlib.sha256((secret+auth['challenge']).encode()).digest()).decode()
            self.ws.send(json.dumps({'op':1,'d':ident}))
            if json.loads(self.ws.recv())['op']!=2:raise ValueError()
            self.error=''
        except Exception:
            self._failure();raise BridgeError(self.error) from None
    def _request(self,name,data=None):
        self._connect(); rid=uuid.uuid4().hex
        try:
            self.ws.send(json.dumps({'op':6,'d':{'requestType':name,'requestId':rid,'requestData':data or {}}}))
            for _ in range(20):
                packet=json.loads(self.ws.recv()); d=packet.get('d',{})
                if packet.get('op')==7 and d.get('requestId')==rid:
                    if not d['requestStatus']['result']:raise BridgeError(f'OBS recusou {name} (código {d["requestStatus"].get("code",0)}).')
                    return d.get('responseData',{})
            raise ValueError()
        except BridgeError:raise
        except Exception:
            self._failure();raise BridgeError(self.error) from None
    def status(self):
        with self.lock:
            result={'connected':False,'configured':self._password is not None,'port':self.port,'scene':SCENE,'source':SOURCE,'url':URL,'error':self.error}
            if self._password is None:return result
            try:
                version=self._request('GetVersion'); stream=self._request('GetStreamStatus');scenes=self._request('GetSceneList');video=self._request('GetVideoSettings')
                inputs=self._request('GetInputList')['inputs']; ready=any(s['sceneName']==SCENE for s in scenes['scenes']) and any(i['inputName']==SOURCE and i['inputKind']=='browser_source' for i in inputs)
                result.update(connected=True,version=version.get('obsVersion'),streaming=stream['outputActive'],current_scene=scenes.get('currentProgramSceneName'),scenes=[s['sceneName'] for s in scenes['scenes']],ready=ready,base_width=video.get('baseWidth'),base_height=video.get('baseHeight'),error='')
                if ready:
                    items=self._request('GetSceneItemList',{'sceneName':SCENE})['sceneItems'];settings=self._request('GetInputSettings',{'inputName':SOURCE})['inputSettings']
                    result['ready']=sum(i['sourceName']==SOURCE for i in items)==1 and settings.get('url')==URL
                    if result['ready']:
                        result['muted']=self._request('GetInputMute',{'inputName':SOURCE})['inputMuted'];result['volume']=round(self._request('GetInputVolume',{'inputName':SOURCE})['inputVolumeMul']*100)
            except BridgeError as e:result.update(connected=False,ready=False,error=str(e))
            return result
    def setup(self):
        with self.lock:
            s=self.status()
            if not s['connected']:raise BridgeError(s['error'] or 'Conecte o OBS primeiro.')
            if s['streaming']:raise BridgeError('Encerre a transmissão antes de configurar a cena de ensaio.')
            inputs=self._request('GetInputList')['inputs']; existing=next((i for i in inputs if i['inputName']==SOURCE),None)
            for i in inputs:
                if i['inputKind']=='browser_source':
                    settings=self._request('GetInputSettings',{'inputName':i['inputName']})['inputSettings']
                    if i['inputName']!=SOURCE and settings.get('url','').rstrip('/')==URL:raise BridgeError('Já existe outra fonte com este endereço. Remova a duplicidade manualmente antes de criar a cena.')
                    if i['inputName']==SOURCE and settings.get('url')!=URL:raise BridgeError('Nome de fonte reservado em uso por outra configuração. Renomeie a fonte no OBS.')
            if existing and existing['inputKind']!='browser_source':raise BridgeError('Nome de fonte reservado em uso. Renomeie a fonte no OBS.')
            # Verify existing scenes before any change. Never alter other scenes.
            for scene in s['scenes']:
                if scene==SCENE:continue
                other=self._request('GetSceneItemList',{'sceneName':scene})['sceneItems']
                if any(i['sourceName']==SOURCE for i in other):raise BridgeError('Fonte compartilhada com outra cena; revise para evitar duplicação de áudio.')
            items=self._request('GetSceneItemList',{'sceneName':SCENE})['sceneItems'] if SCENE in s['scenes'] else []
            if any(i['sourceName']!=SOURCE for i in items) or len(items)>1:raise BridgeError('A cena reservada contém outras fontes ou duplicidades. Revise no OBS; nada será removido.')
            if existing and not items:raise BridgeError('A fonte reservada já existe fora da cena. Revise a configuração manualmente para evitar áudio duplicado.')
            if SCENE not in s['scenes']:self._request('CreateScene',{'sceneName':SCENE})
            settings={'url':URL,'is_local_file':False,'width':1920,'height':1080,'fps':30,'reroute_audio':True,'shutdown':True,'restart_when_active':False}
            if not existing:
                item=self._request('CreateInput',{'sceneName':SCENE,'inputName':SOURCE,'inputKind':'browser_source','inputSettings':settings,'sceneItemEnabled':True})['sceneItemId']
                self._request('SetInputMute',{'inputName':SOURCE,'inputMuted':True})
            else:
                item=items[0]['sceneItemId'];self._request('SetInputSettings',{'inputName':SOURCE,'inputSettings':settings,'overlay':True})
            self._request('SetSceneItemTransform',{'sceneName':SCENE,'sceneItemId':item,'sceneItemTransform':{'positionX':0,'positionY':0,'alignment':5,'boundsType':'OBS_BOUNDS_SCALE_INNER','boundsWidth':s['base_width'],'boundsHeight':s['base_height'],'boundsAlignment':0}})
            self._request('SetSceneItemEnabled',{'sceneName':SCENE,'sceneItemId':item,'sceneItemEnabled':True})
            return self.status()
    def activate(self):
        with self.lock:
            s=self.status()
            if not s.get('ready'):raise BridgeError('Configure a cena de ensaio primeiro.')
            if s.get('streaming'):raise BridgeError('A troca de cena de ensaio está bloqueada durante a transmissão.')
            self._request('SetCurrentProgramScene',{'sceneName':SCENE});return self.status()
    def audio(self,muted,volume):
        with self.lock:
            s=self.status()
            if not s.get('ready'):raise BridgeError('Configure a fonte de ensaio primeiro.')
            self._request('SetInputVolume',{'inputName':SOURCE,'inputVolumeMul':volume/100})
            self._request('SetInputMute',{'inputName':SOURCE,'inputMuted':muted});return self.status()
