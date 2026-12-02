"""Test the actual APK against the public HTTPS service; no mock results."""
import json, pathlib, re, subprocess, sys, time, xml.etree.ElementTree as ET
OUT=pathlib.Path("android-smoke");OUT.mkdir(exist_ok=True)
PKG="br.com.kiara.online"
report={"package":PKG,"checks":{},"server":"https://kiara-android-online.onrender.com/v1/state"}
def adb(*args,timeout=45):
    return subprocess.check_output(["adb",*args],timeout=timeout)
def ui():
    # A failed dump can leave the XML from the previous dialog on disk.
    # Never accept that stale tree as evidence of the current screen.
    for attempt in range(4):
        try:
            adb("shell","rm","-f","/sdcard/kiara-ui.xml")
            result=adb("shell","uiautomator","dump","/sdcard/kiara-ui.xml").decode(errors="replace")
            if "dumped to:" not in result:raise ValueError("UI dump did not complete")
            root=ET.fromstring(adb("shell","cat","/sdcard/kiara-ui.xml"))
            if not any(n.get("package")==PKG for n in root.iter("node")):raise ValueError("App not in active tree")
            return root
        except (subprocess.SubprocessError,ET.ParseError,ValueError):
            time.sleep(.5)
    raise AssertionError("No fresh UI hierarchy from Kiara")
def await_text(expected,seconds=135):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            root=ui()
            if any(expected in n.get("text","") for n in root.iter("node")): return root
        except (subprocess.SubprocessError, ET.ParseError,AssertionError): pass
        time.sleep(2)
    raise AssertionError("Missing screen text: "+expected)
def await_preview_closed(seconds=40):
    """Verify the actual return from the dialog, independent of preserved scroll."""
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            nodes=list(ui().iter("node"))
            central=any(n.get("content-desc")=="Central" and n.get("clickable")=="true" for n in nodes)
            open_button=any(n.get("text")=="Abrir prévia em tela cheia" and n.get("clickable")=="true" for n in nodes)
            close_button=any(n.get("text")=="Fechar prévia" for n in nodes)
            if central and open_button and not close_button:return
        except AssertionError:pass
        time.sleep(.5)
    raise AssertionError("Preview dialog did not return to Central")
def screenshot(name):
    (OUT/(name+".png")).write_bytes(adb("exec-out","screencap","-p"))
def tap(label):
    end=time.monotonic()+40
    while time.monotonic()<end:
        try:root=ui()
        except AssertionError:continue
        choices=[n for n in root.iter("node") if n.get("content-desc")==label and n.get("clickable")=="true"]
        if len(choices)==1:
            x1,y1,x2,y2=map(int,re.findall(r"\d+",choices[0].get("bounds")))
            if x2>x1 and y2>y1:
                adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
                return
        time.sleep(.5)
    raise AssertionError("Missing clickable tab in fresh UI: "+label)
def tap_text(label):
    for attempt in range(9):
        root=ui()
        choices=[n for n in root.iter("node") if n.get("text","").casefold()==label.casefold() and n.get("clickable")=="true"]
        if len(choices)==1:
            x1,y1,x2,y2=map(int,re.findall(r"\d+",choices[0].get("bounds")))
            if x2>x1 and y2>y1:
                adb("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
                return
        swipe(True)
        time.sleep(.7)
    raise AssertionError("Missing button: "+label)
def scroll_top():
    for _ in range(9):
        swipe(False)
def scroll_to_text(label,attempts=10):
    for _ in range(attempts):
        root=ui()
        if any(label in n.get("text","") for n in root.iter("node")):return root
        swipe(True)
        time.sleep(.5)
    raise AssertionError("Missing scrollable screen text: "+label)
def swipe(up):
    size=adb("shell","wm","size").decode();w,h=map(int,re.findall(r"(\d+)x(\d+)",size)[-1]);x=str(w//2);a=str(int(h*0.79));b=str(int(h*0.36));adb("shell","input","swipe",x,a if up else b,x,b if up else a,"400")
def await_media(name,seconds=40):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        logs=adb("logcat","-d","-s","KIARA_MEDIA:I","*:S").decode(errors="replace")
        if "rendering kiara/"+name+".mp4" in logs:return
        time.sleep(1)
    raise AssertionError("Video rendering not observed: "+name)
def await_audio(marker,seconds=30):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        logs=adb("logcat","-d","-s","KIARA_AUDIO:I","*:S").decode(errors="replace")
        if marker in logs:return
        time.sleep(.5)
    raise AssertionError("Audio lifecycle marker missing: "+marker)
def mark(name):
    report["checks"][name]=True;print("PASS",name,flush=True)
try:
    adb("install","-r",sys.argv[1],timeout=90)
    adb("shell","pm","clear",PKG)
    adb("shell","pm","grant",PKG,"android.permission.POST_NOTIFICATIONS")
    adb("logcat","-c")
    adb("shell","am","start","-W","-n",PKG+"/.MainActivity","--ez","kiara_test_static_clock","true")
    root=await_text("Servidor online conectado",210);mark("clean_launch_real_https")
    wait_visible=any("AGUARDANDO RESULTADOS" in n.get("text","") for n in root.iter("node"))
    await_media("espera" if wait_visible else "resultados");mark("media_initial_rendered")
    await_text("Próxima extração ·",30);mark("countdown_visible");screenshot("01-central")
    tap_text("Abrir prévia em tela cheia");await_text("Fechar prévia",30);screenshot("08-preview");tap_text("Fechar prévia");mark("full_preview")
    await_preview_closed();mark("preview_closed_to_central")
    tap("Central");tap_text("Pausar prévia");scroll_top();await_text("PRÉVIA PAUSADA",30);mark("local_preview_pause")
    screenshot("10-paused")
    tap("Ao vivo");await_text("PAUSA DE SEGURANÇA",40);mark("emergency_live_gate")
    tap("Central");tap_text("Retomar prévia");tap_text("Retomar");scroll_top()
    tap_text("Ativar modo de teste");tap_text("Ativar teste")
    scroll_top();await_text("MODO TESTE · SEM RESULTADOS REAIS",40);mark("test_preview_gate")
    tap("Ao vivo");await_text("MODO TESTE · SEM RESULTADOS REAIS",40);mark("test_live_gate")
    tap("Central");tap_text("Voltar ao modo real");tap_text("Voltar ao real")
    scroll_top();scroll_to_text("MODO REAL");mark("return_real_explicit")
    scroll_top();tap_text("Modo automático · desativado");scroll_top();scroll_to_text("Modo automático · ativado");mark("automatic_mode_toggle")
    tap_text("Modo automático · ativado");scroll_top();scroll_to_text("Modo automático · desativado");mark("manual_mode_restored")
    for label,title,name in [("Ao vivo","RESULTADOS DAS LOTERIAS","02-live"),("Histórico","FONTES E HISTÓRICO","03-history"),("Agenda","HORÁRIOS E EXTRAÇÕES","04-agenda"),("Mais","Sistema","05-more")]:
        tap(label)
        root=await_text(title,30)
        assert any(n.get("content-desc")==label and n.get("clickable")=="true" for n in root.iter("node"))
        if label=="Agenda":
            await_text("Próxima extração",30);await_text("Próxima extração ·",30);mark("agenda_countdown")
            scroll_to_text("Programação de divulgação informada");scroll_to_text("Esta referência editorial não confirma a realização de sorteios");mark("editorial_schedule_distinguished")
        if label=="Histórico":
            tap("Histórico Ontem");await_text("Ontem",30);mark("yesterday_filter")
            tap("Histórico Hoje");await_text("Hoje",30);mark("today_filter")
            tap("Histórico Todos");mark("all_history_filter_restored")
        if label=="Mais":
            scroll_to_text("Controle do PC",15)
            tap_text("Conectar ao PC / OBS")
            await_text("Conexão privada com o computador",30)
            await_text("Consultar estado real",30)
            mark("pc_pairing_panel_reachable")
            tap_text("Fechar")
            scroll_top()
            scroll_to_text("Aviso sonoro");scroll_to_text("Volume:");scroll_to_text("Testar som");mark("sound_controls_visible")
            tap_text("Testar som");await_audio("effect_started");mark("sound_test_action")
            scroll_to_text("Música de fundo");scroll_to_text("Música local")
            tap_text("Música local");await_audio("music_started");mark("music_playback")
            tap_text("Música local");await_audio("music_stopped");mark("music_stopped")
            scroll_to_text("Vinhetas recuperadas")
            for label in ["Ver abertura de ensaio","Ver encerramento de ensaio"]:
                adb("logcat","-c")
                tap_text(label)
                await_text("Vinheta de ensaio",30)
                end=time.monotonic()+20
                while time.monotonic()<end:
                    logs=adb("logcat","-d","-s","KIARA_TRANSITION:I","*:S").decode(errors="replace")
                    if "clip_started" in logs and "clip_finished" in logs:break
                    time.sleep(.5)
                else:raise AssertionError("Transition playback did not start and finish: "+label)
                tap_text("Fechar vinheta")
                mark("clip_"+("opening" if "abertura" in label else "closing"))
            scroll_to_text("Fontes e histórico");scroll_to_text("Banco de histórico");mark("health_dashboard")
            scroll_to_text("Recuperação e diagnóstico");scroll_to_text("Durante indisponibilidade temporária, a cópia válida é preservada");mark("cache_explanation_matches_behavior")
            scroll_to_text("Compartilhar diagnóstico");mark("diagnostic_action_visible")
            scroll_to_text("Notificações em segundo plano")
            tap_text("Ativar notificações")
            scroll_to_text("Desativar notificações")
            job=adb("shell","cmd","jobscheduler","get-job-state",PKG,"41501").decode(errors="replace").strip()
            assert job and "unknown" not in job.lower() and "no such" not in job.lower(), "No scheduled background check"
            mark("background_notice_scheduled")
            tap_text("Desativar notificações")
            scroll_to_text("Ativar notificações")
            stopped=subprocess.run(["adb","shell","cmd","jobscheduler","get-job-state",PKG,"41501"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
            job=stopped.stdout.decode(errors="replace").strip().lower()
            assert "unknown" in job or "no such" in job, "Background check not cancelled"
            mark("background_notice_cancelled")
            scroll_to_text("Biblioteca dos 25 animais")
            scroll_to_text("25 de 25 ilustrações locais disponíveis")
            tap_text("Abrir biblioteca de animais")
            await_text("Biblioteca de animais · prévia da arte",30)
            await_text("01 · Avestruz · movimento 2D original · 2500 ms",30)
            mark("original_catalog_preview")
            tap_text("Fechar biblioteca")
            scroll_top()
        screenshot(name);mark("nav_"+name)
        if label=="Ao vivo":
            for game,last in [("Rio","7º prêmio"),("Look","7º prêmio"),("Federal","5º prêmio")]:
                tap("Modalidade "+game)
                await_text("MILHAR" if game!="Federal" else "BILHETE",30)
                scroll_to_text(last);screenshot("09-"+game.lower());mark("table_"+game.lower())
                scroll_top()
            tap("Modalidade Rio")
    tap("Central");await_text("Prévia da transmissão",30)
    adb("shell","cmd","connectivity","airplane-mode","enable")
    adb("shell","svc","wifi","disable")
    adb("shell","svc","data","disable")
    await_text("Sem internet",60);mark("offline_detected");await_media("espera");mark("media_wait_rendered");screenshot("06-offline")
    tap("Histórico")
    scroll_to_text("Histórico")
    root=ui()
    # An offline copy is permitted only in History. Absence is honest if no valid copy exists.
    text=" ".join(n.get("text","") for n in root.iter("node"))
    if "Cópia local do histórico" not in text and "Histórico indisponível" not in text:
        swipe(True);root=ui();text=" ".join(n.get("text","") for n in root.iter("node"))
    assert "Cópia local do histórico" in text or "Histórico indisponível" in text,"Missing offline history label"
    if "Cópia local do histórico" in text:
        assert "não revalidados" in text or "não revalidada" in text,"Offline copy not marked"
        mark("offline_history_copy_identified")
    else:mark("offline_history_unavailable_identified")
    tap("Ao vivo");await_text("Nenhum dado disponível",30)
    mark("offline_copy_never_used_live")
    tap("Central")
    adb("shell","cmd","connectivity","airplane-mode","disable")
    adb("shell","svc","wifi","enable")
    adb("shell","svc","data","enable")
    await_text("Servidor online conectado",210);mark("automatic_reconnection");screenshot("07-reconnected")
    report["passed"]=True
except Exception as exc:
    report["passed"]=False;report["error"]=str(exc)
    try:screenshot("failure")
    except Exception:pass
    raise
finally:
    try:
        adb("shell","cmd","connectivity","airplane-mode","disable")
        adb("shell","svc","wifi","enable")
        adb("shell","svc","data","enable")
    except Exception:pass
    (OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
