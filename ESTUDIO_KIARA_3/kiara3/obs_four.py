"""Four physical OBS scenes; one authoritative browser source.
Only dedicated, unambiguous scenes are edited, while every output is idle.
An interrupted setup can be retried without deleting or duplicating anything.
"""
from .obs_setup import idle, same_output
from urllib.parse import urlsplit

SCENES={"espera":"KIARA - AGUARDANDO","resultados":"KIARA - RESULTADOS",
        "emergencia":"KIARA - EMERGENCIA","encerrada":"KIARA - ENCERRAMENTO"}
SOURCE="KIARA - PAINEL R2"

def verify_four(request,port):
    """Read-only verification, safe while outputs are active."""
    names={s["sceneName"] for s in request("GetSceneList")["scenes"]}
    if not set(SCENES.values()).issubset(names):
        raise ValueError("Uma ou mais cenas dedicadas não existem no OBS.")
    actual=request("GetInputSettings",{"inputName":SOURCE})
    settings=actual.get("inputSettings",{})
    if (actual.get("inputKind")!="browser_source"
            or settings.get("url")!=f"http://127.0.0.1:{port}/live"
            or settings.get("width")!=1920 or settings.get("height")!=1080
            or settings.get("is_local_file") is not False
            or settings.get("reroute_audio") is not True):
        raise ValueError("Fonte dedicada Kiara não confirmada.")
    video=request("GetVideoSettings")
    for scene in SCENES.values():
        rows=request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
        if (len(rows)!=1 or rows[0].get("sourceName")!=SOURCE
                or rows[0].get("sceneItemEnabled") is not True or rows[0].get("isGroup")):
            raise ValueError("Composição dedicada incompleta: "+scene)
        transform=request("GetSceneItemTransform",{"sceneName":scene,"sceneItemId":rows[0]["sceneItemId"]})["sceneItemTransform"]
        if (transform.get("boundsType")!="OBS_BOUNDS_SCALE_INNER"
                or transform.get("boundsWidth")!=video.get("baseWidth")
                or transform.get("boundsHeight")!=video.get("baseHeight")
                or transform.get("positionX")!=0 or transform.get("positionY")!=0
                or transform.get("rotation")!=0
                or any(transform.get(k)!=0 for k in ("cropLeft","cropRight","cropTop","cropBottom"))):
            raise ValueError("Enquadramento dedicado não confirmado: "+scene)
    return True

def verify_server(server):
    obs=server.obs
    with obs._lock:
        ws=None
        try:
            ws=obs._connect()
            return verify_four(lambda n,d=None:obs._exchange(ws,n,d),server.server_port)
        finally:
            obs._close(ws)

def prepare_four(request, port):
    idle(request)
    names=[s["sceneName"] for s in request("GetSceneList")["scenes"]]
    inputs={i["inputName"]:i for i in request("GetInputList")["inputs"]}
    rows={n:request("GetSceneItemList",{"sceneName":n})["sceneItems"] for n in names}
    own=set(SCENES.values())
    if SOURCE in names or any(n in inputs for n in own):
        raise ValueError("Nome reservado em uso por outra composição OBS.")
    # Do not touch foreign compositions, even if they reference a managed source.
    for name,items in rows.items():
        if name in own:
            if len(items)>1 or any(i.get("sourceName")!=SOURCE or i.get("isGroup") for i in items):
                raise ValueError("Cena reservada contém outra composição. Renomeie-a antes de preparar.")
        elif any(i.get("sourceName") in own|{SOURCE} for i in items):
            raise ValueError("Cena particular referencia a saída reservada. Nenhuma alteração aplicada.")
    # Foreign groups can hide a reference to our source. Inspect, never edit.
    pending={i["sourceName"] for items in rows.values() for i in items if i.get("isGroup")}
    checked=set()
    while pending:
        group=pending.pop()
        if group in checked:continue
        checked.add(group)
        members=request("GetGroupSceneItemList",{"sceneName":group})["sceneItems"]
        if any(i.get("sourceName") in own|{SOURCE} for i in members):
            raise ValueError("Grupo particular referencia a saída reservada. Nenhuma alteração aplicada.")
        pending.update(i["sourceName"] for i in members if i.get("isGroup") and i["sourceName"] not in checked)
    existing=SOURCE in inputs
    url=f"http://127.0.0.1:{port}/live"
    if existing:
        actual=request("GetInputSettings",{"inputName":SOURCE})
        old=actual["inputSettings"].get("url")
        if (actual.get("inputKind")!="browser_source" or not same_output(old,port)
                or urlsplit(old).query or not any(i.get("sourceName")==SOURCE for n in own for i in rows.get(n,[]))):
            raise ValueError("Fonte reservada não pertence à instalação Kiara atual.")
    elif any(rows.get(n) for n in own):
        raise ValueError("Fonte reservada não confirmada.")
    video=request("GetVideoSettings")
    w,h=video.get("baseWidth"),video.get("baseHeight")
    if type(w) is not int or type(h) is not int or min(w,h)<=0:
        raise ValueError("Tamanho da tela OBS não confirmado.")
    settings={"url":url,"is_local_file":False,"width":1920,"height":1080,
              "fps":30,"reroute_audio":True,"shutdown":False,"restart_when_active":False}
    transform={"positionX":0.0,"positionY":0.0,"alignment":5,"rotation":0.0,
        "cropLeft":0,"cropRight":0,"cropTop":0,"cropBottom":0,
        "boundsType":"OBS_BOUNDS_SCALE_INNER","boundsWidth":float(w),"boundsHeight":float(h),"boundsAlignment":0}
    created=not existing
    for scene in SCENES.values():
        idle(request)
        if scene not in names:
            request("CreateScene",{"sceneName":scene})
        if rows.get(scene):
            item_id=rows[scene][0]["sceneItemId"]
        elif not existing:
            item_id=request("CreateInput",{"sceneName":scene,"inputName":SOURCE,
                "inputKind":"browser_source","inputSettings":settings,"sceneItemEnabled":True})["sceneItemId"]
            request("SetInputMute",{"inputName":SOURCE,"inputMuted":True})
            request("SetInputVolume",{"inputName":SOURCE,"inputVolumeMul":1.0})
            existing=True
        else:
            item_id=request("CreateSceneItem",{"sceneName":scene,"sourceName":SOURCE,"sceneItemEnabled":True})["sceneItemId"]
        selector={"sceneName":scene,"sceneItemId":item_id}
        request("SetSceneItemTransform",{**selector,"sceneItemTransform":transform})
        request("SetSceneItemEnabled",{**selector,"sceneItemEnabled":True})
        items=request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
        observed=request("GetSceneItemTransform",selector)["sceneItemTransform"]
        if (len(items)!=1 or items[0].get("sourceName")!=SOURCE or items[0].get("sceneItemId")!=item_id
            or items[0].get("sceneItemEnabled") is not True or any(observed.get(k)!=v for k,v in transform.items())):
            raise RuntimeError("Composição OBS não confirmada; repita a preparação local.")
    idle(request)
    request("SetInputSettings",{"inputName":SOURCE,"inputSettings":settings,"overlay":True})
    actual=request("GetInputSettings",{"inputName":SOURCE})
    if actual.get("inputKind")!="browser_source" or any(actual["inputSettings"].get(k)!=v for k,v in settings.items()):
        raise RuntimeError("Fonte OBS não confirmada por leitura.")
    verify_four(request,port)
    muted=request("GetInputMute",{"inputName":SOURCE}).get("inputMuted")
    volume=request("GetInputVolume",{"inputName":SOURCE}).get("inputVolumeMul")
    if type(muted) is not bool or type(volume) not in (int,float):
        raise RuntimeError("Áudio não confirmado.")
    return {"scene":SCENES["emergencia"],"scenes":dict(SCENES),"source":SOURCE,"url":url,
            "width":1920,"height":1080,"muted":muted,"volume":volume,"created":created,"verified":True}

def current_phase(server):
    from .core import TZ,presentation
    from datetime import datetime
    with server.store.lock:
        p=presentation(server.store.events(limit=None),datetime.now(TZ),
            server.store.setting("publishing"),server.store.setting("hold"))
        mode=server.store.screen_mode()
    return "emergencia" if p["phase"]=="emergencia" else {
        "closed":"encerrada","waiting":"espera","results":"resultados"}.get(mode,p["phase"])

def apply_map(server, result):
    """Called under coordinator + OBS lock only after read-back of all scenes."""
    from .server import persist_config
    c=server.obs_coordinator
    obs=server.obs
    if result.get("verified") is not True or result.get("scenes")!=SCENES:
        raise ValueError("Quatro cenas não verificadas.")
    name=SCENES[current_phase(server)]
    # No selection or map replacement before all four scenes are verified.
    idle(obs.request)
    if c.manual(name)!="observed":
        raise RuntimeError("Quatro cenas preparadas; seleção não confirmada.")
    safe={**obs.config,"scene_map":dict(SCENES)}
    updated={**server.config,"obs":safe}
    if server.config_path:
        persist_config(server.config_path,updated)
    obs.configure(safe)
    server.config=updated
    c.resume(c.revision)
    result["scene"]=name
    result["selected"]=True
    result["map_created"]=True
    return result
