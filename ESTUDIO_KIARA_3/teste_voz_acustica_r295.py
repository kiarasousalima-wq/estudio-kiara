"""Offline inference against invented pt-BR audio. No store, microphone or publishing."""
import base64, hashlib, json, os, subprocess, tempfile, time
from pathlib import Path
from kiara3 import capture, recognition_lab
from importlib.metadata import version

assert os.environ.get("GITHUB_ACTIONS")=="true"
assert capture.capture_status()["audio"]["ready"]
out=Path("voice-evidence")
out.mkdir(exist_ok=True)
cases=[
 ("digits_one","primeiro prêmio zero um dois três", [{"position":1,"number":"0123"}]),
 ("digits_seven","sétimo prêmio zero seis dois", [{"position":7,"number":"062"}]),
 ("spoken_label","primeiro prêmio número zero um dois três", [{"position":1,"number":"0123"}]),
 ("ordinary_speech","boa tarde a todos, estamos aguardando o anúncio", []),
 ("silence","", []),
]
report={"model":capture.MODEL_REPO,"model_revision":os.environ.get("KIARA_MODEL_REVISION"),"packages":{p:version(p) for p in ("faster-whisper","av","ctranslate2")},"fixture":"synthetic speech, not a live stream","cases":[]}
for name,phrase,expected in cases:
    with tempfile.TemporaryDirectory() as d:
        wav=Path(d)/"voice.wav"
        raw=Path(d)/"raw.wav"
        if phrase:
            subprocess.run(["espeak-ng","-v","pt-br","-s","125","-w",str(raw),phrase],check=True)
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(raw),"-af","adelay=700,apad=pad_dur=1","-ar","16000","-ac","1",str(wav)],check=True)
        else:
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","anullsrc=r=16000:cl=mono","-t","6",str(wav)],check=True)
        media=wav.read_bytes()
        payload={"kind":"voice","game":"rio","payload":base64.b64encode(media).decode()}
        if expected:payload["expected"]=expected
        row={"name":name,"expected":expected,"sha256":hashlib.sha256(media).hexdigest()}
        try:
            result=recognition_lab.run_test(payload)
            assert result["evidence"]["local_only"] and not result["evidence"]["live_validated"]
            row.update(text=result["text"],actual=result["prizes"],timing=result["timing"],engine=result["engine"],pass_exact=result["prizes"]==expected)
        except Exception as exc:
            row.update(error=type(exc).__name__+": "+str(exc),pass_exact=False)
        report["cases"].append(row)
        print(json.dumps(row,ensure_ascii=False),flush=True)
        (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
report["exact_count"]=sum(r["pass_exact"] for r in report["cases"])
(out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ASR exact:",report["exact_count"],"/",len(cases),flush=True)
assert report["exact_count"]==len(cases),"Acoustic/interpretation acceptance not reached; inspect report, do not promote."
