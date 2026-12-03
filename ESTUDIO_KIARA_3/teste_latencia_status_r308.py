"""Read-only OBS status benchmark; loopback fixtures only."""
import json, os, socket, statistics, time
from kiara3.obs import OBS
assert os.environ.get("GITHUB_ACTIONS")=="true"
def measure(client, fast):
    start=time.perf_counter()
    result=client.status(panel_probe=True) if fast else client.status()
    return result,round((time.perf_counter()-start)*1000,3)
# Reserve a TCP port but do not listen: no external service or data.
with socket.socket() as reserved:
    reserved.bind(("127.0.0.1",0))
    client=OBS({"port":reserved.getsockname()[1]})
    old,new=[],[]
    for _ in range(6):
        a,t=measure(client,False);b,u=measure(client,True)
        assert not a["connected"] and not b["connected"]
        assert a["config"]==b["config"] and a["enabled"]==b["enabled"]
        assert b["scene"] is None and not b["scenes"]
        old.append(t);new.append(u)
    print("OFFLINE_STATUS_BENCHMARK",json.dumps({"original_ms":old,"candidate_ms":new,"original_median_ms":statistics.median(old),"candidate_median_ms":statistics.median(new)}),flush=True)
    assert max(new)<1500,"short TCP probe exceeded generous budget"
# Actual portable OBS, authenticated status and negative auth.
password=os.environ["KIARA_TEST_OBS_PASSWORD"]
client=OBS({"port":4465});client.configure({"password":password})
deadline=time.monotonic()+90
while time.monotonic()<deadline:
    if client.status().get("connected"):break
    time.sleep(1)
else:raise AssertionError("OBS not ready")
a,t=measure(client,False);b,u=measure(client,True)
assert a["connected"] and b["connected"]
assert all(a[k]==b[k] for k in ("scene","scenes","streaming","config","enabled"))
assert not b["streaming"]
wrong=OBS({"port":4465});wrong.configure({"password":"invalid-test-credential"})
assert not wrong.status(panel_probe=True)["connected"]
client.disconnect()
assert client.status(panel_probe=True)["enabled"] is False
print("CONNECTED_STATUS_BENCHMARK",json.dumps({"original_ms":t,"candidate_ms":u,"same_state":True,"bad_password_rejected":True,"manual_disconnect_preserved":True}),flush=True)
