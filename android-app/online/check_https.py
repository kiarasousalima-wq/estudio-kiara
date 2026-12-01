"""Verify real public service, not an in-process substitute."""
import json, urllib.request, urllib.error, time, sys
URL="https://kiara-android-online.onrender.com/v1/state"
for attempt in range(3):
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"Accept":"application/json"}), timeout=90) as r:
            assert r.status == 200 and r.url == URL
            assert r.headers.get_content_type() == "application/json"
            data=json.loads(r.read(262145))
        assert data["schema"] == 1 and data["service"] == "kiara-online" and data["ready"] is True
        assert all(isinstance(data[k],list) for k in ("live","history","agenda"))
        print(json.dumps({"url":URL,"https":True,"contract":True,"counts":{k:len(data[k]) for k in ("live","history","agenda")}},ensure_ascii=False))
        break
    except Exception as exc:
        print(f"Attempt {attempt+1}: {exc}",file=sys.stderr)
        if attempt==2: raise
        time.sleep(8)
