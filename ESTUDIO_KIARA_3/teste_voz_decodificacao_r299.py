"""Compare decoding settings without changing production, using invented speech."""
import json, os, subprocess, tempfile, time, statistics
from pathlib import Path
from faster_whisper import WhisperModel
from kiara3.capture import parse_voice_candidates,CaptureError,MODEL_DIR
assert os.environ.get("GITHUB_ACTIONS")=="true"
out=Path("voice-benchmark");out.mkdir(exist_ok=True)
model=WhisperModel(str(MODEL_DIR),device="cpu",compute_type="int8",local_files_only=True,cpu_threads=2)
# Different synthetic utterances and speeds; no expected values are sent to ASR.
cases=[
("primeiro prêmio zero quatro oito dois",[(1,"0482")],125),
("segundo prêmio número sete cinco um nove",[(2,"7519")],145),
("sétimo prêmio zero três seis",[(7,"036")],115),
("não é o primeiro prêmio zero quatro oito dois",[],125),
("segundo prêmio sete cinco um nove ou sete cinco um oito",[],145),
("boa tarde, aguardem a próxima informação",[],125),
("",[],125)]
options={"baseline":{"beam_size":1,"vad_filter":True},"beam5":{"beam_size":5,"vad_filter":True},"beam5_no_vad":{"beam_size":5,"vad_filter":False}}
rows=[]
with tempfile.TemporaryDirectory() as d:
    d=Path(d)
    for i,(phrase,expected,speed) in enumerate(cases):
        wav=d/(str(i)+".wav");raw=d/(str(i)+"-raw.wav")
        if phrase:
            subprocess.run(["espeak-ng","-v","pt-br","-s",str(speed),"-w",str(raw),phrase],check=True)
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(raw),"-af","adelay=700,apad=pad_dur=1","-ar","16000","-ac","1",str(wav)],check=True)
        else:
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i","anullsrc=r=16000:cl=mono","-t","6",str(wav)],check=True)
        for name,args in options.items():
            t=time.perf_counter()
            seg,_=model.transcribe(str(wav),language="pt",condition_on_previous_text=False,temperature=0,**args)
            recognized=" ".join(s.text.strip() for s in seg)
            try:
                items,_=parse_voice_candidates(recognized,"rio")
                actual=[(x["position"],x["number"]) for x in items]
            except CaptureError:actual=[]
            rows.append({"case":i,"setting":name,"expected":expected,"text":recognized,"actual":actual,"exact":actual==expected,"false_accept":bool(actual and actual!=expected),"ms":round((time.perf_counter()-t)*1000,2)})
summary={}
for name in options:
    r=[x for x in rows if x["setting"]==name]
    summary[name]={"positive_exact":sum(x["exact"] for x in r if x["expected"]),"negative_exact":sum(x["exact"] for x in r if not x["expected"]),"false_accept":sum(x["false_accept"] for x in r),"median_ms":round(statistics.median(x["ms"] for x in r),2)}
report={"synthetic_only":True,"model_revision":os.environ.get("KIARA_MODEL_REVISION"),"summary":summary,"rows":rows}
(out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("ASR BENCHMARK",json.dumps(summary),flush=True)
