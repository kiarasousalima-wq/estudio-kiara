"""Windows hosted private-LAN HTTPS + real OBS, isolated fixture only.
No external feeds, production data, physical phone or public output."""
import hashlib, http.client, json, os, ssl, tempfile, time
from pathlib import Path
from kiara3.mobile_admin import route_host
from kiara3.mobile_lan import private_host, PORT
from kiara3.obs import OBS
from kiara3.obs_setup import idle, local_settings
from kiara3.server import KiaraServer
from kiara3.storage import Store

assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
password=os.environ["KIARA_TEST_OBS_PASSWORD"]
root=Path(os.environ["KIARA_OBS_TEST_CONFIG_ROOT"])
client=OBS({"port":4465})
client.configure({"password":password})
deadline=time.monotonic()+90
while time.monotonic()<deadline:
    try:
        version=client.request("GetVersion")
        break
    except RuntimeError:
        time.sleep(1)
else:raise RuntimeError("fixture OBS unavailable")
print("OBS real:",version.get("obsVersion"),flush=True)
idle(client.request)
with tempfile.TemporaryDirectory(prefix="kiara-r2-https-") as d:
    store=Store(Path(d)/"test.sqlite3")
    store.set_setting("hold",True)
    store.set_setting("publishing",False)
    s=KiaraServer(("127.0.0.1",8815),store,{"sources":[]})
    try:
        # Do not start any poller or AutoOBS thread: the explicit HTTPS command
        # must reconnect by itself, without relying on the next periodic tick.
        s.obs_auto.settings=lambda:local_settings(root)
        s.obs_auto.tick()
        assert s.obs.status()["connected"]
        assert s.obs_auto.snapshot()["source"]=="pronta",s.obs_auto.snapshot()
        scene=s.obs.status()["scene"]
        original=client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
        assert len(original)==1
        source=original[0]["sourceName"]
        assert client.request("GetInputSettings",{"inputName":source})["inputSettings"]["url"]=="http://127.0.0.1:8815/live"
        host=private_host(route_host())
        assert s.mobile_admin.start(host)["active"]
        payload=s.mobile_admin.dispatch("pair",{})["pairing"]
        kind,addr,port,fingerprint,code=payload.split("|")
        assert kind=="KIARA2" and addr==host and int(port)==PORT
        # Match the app's trust model: verify the exact advertised fingerprint
        # before sending any credential, on every new TLS connection.
        def https(path,body=None,token=None):
            ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname=False
            ctx.verify_mode=ssl.CERT_NONE
            ctx.minimum_version=ssl.TLSVersion.TLSv1_2
            conn=http.client.HTTPSConnection(host,PORT,context=ctx,timeout=25)
            try:
                conn.connect()
                assert hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()==fingerprint
                headers={"Content-Type":"application/json"}
                if token:headers["Authorization"]="Bearer "+token
                conn.request("GET" if body is None else "POST",path,None if body is None else json.dumps(body),headers)
                response=conn.getresponse()
                return response.status,json.loads(response.read())
            finally:conn.close()
        prep="/operacao/preparar"
        confirm="/operacao/confirmar"
        assert https("/operacao/estado")[0]==403
        status,paired=https("/operacao/parear",{"pairing":code})
        assert status==200
        token=paired["token"]
        assert https("/operacao/parear",{"pairing":code})[0]==403
        assert https(prep,{"action":"conectar_obs"},token)[0]==404
        s.mobile_admin.dispatch("enable",{"confirm":"OPERACAO REAL"})
        def command(action,expected=200):
            status,ticket=https(prep,{"action":action},token)
            assert status==200,(action,status)
            body={"action":action,"confirmation":ticket["confirmation"]}
            status,result=https(confirm,body,token)
            assert status==expected,(action,status,result)
            assert https(confirm,body,token)[0]==409
            assert password not in json.dumps(result)
            return result
        # Force the precise regression: session auth erased and port obsolete.
        s.obs.disconnect()
        s.obs.configure({"port":4455})
        assert not s.obs.status()["connected"] and s.obs._password is None
        assert command("conectar_obs")["effect"]=="conectado"
        assert s.obs.status()["connected"] and s.obs.config["port"]==4465
        assert s.obs.status()["scene"]==scene
        assert client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]==original
        print("PASS: pinned HTTPS pairing, authorization, explicit mobile reconnect after cleared password and stale port; no duplicate source",flush=True)
        store.set_setting("hold",False)
        assert command("ativar_emergencia")["status"]=="verificado"
        assert https("/operacao/estado",token=token)[1]["hold"] is True
        assert s.obs_coordinator.manual(scene)=="observed"
        assert command("obs_automatico")["status"]=="verificado"
        assert https("/operacao/obs",token=token)[1]["obs"]=="automatico"
        assert https("/operacao/estado",token=token)[1]["hold"] is True
        assert store.setting("publishing") is False
        s.mobile_admin.dispatch("disable",{})
        assert https(prep,{"action":"conectar_obs"},token)[0]==404
        s.mobile_admin.dispatch("revoke",{"confirm":"REVOGAR"})
        assert https("/operacao/estado",token=token)[0]==403
        idle(client.request)
        print("PASS: emergency, automatic scene resume preserves hold, disabled control and revocation enforced; OBS outputs inactive",flush=True)
    finally:
        s.server_close()
        store.close()
