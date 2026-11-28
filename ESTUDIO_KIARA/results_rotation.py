"""Confirmed local results for the Resultados history screen."""
from datetime import datetime, timedelta, timezone

LOCAL = timezone(timedelta(hours=-3))


def build(c, now: datetime, awaiting: bool, window_minutes: int = 120, verify=None) -> dict:
    if awaiting:
        return {'mode': 'AGUARDANDO_RESULTADO', 'priority': None, 'items': [], 'rotation': [], 'active_index': None}
    day = now.astimezone(LOCAL).date().isoformat()
    items = []
    for row in c.execute('SELECT * FROM events WHERE date=? ORDER BY date DESC,time DESC,id DESC LIMIT 80', (day,)):
        event = dict(row)
        when = datetime.fromisoformat(event['date'] + 'T' + event['time']).replace(tzinfo=LOCAL)
        if when > now or event['slots'] < 5: continue
        entries = [dict(r) for r in c.execute('SELECT position,number,status FROM entries WHERE event_id=? ORDER BY position', (event['id'],))]
        by_pos = {r['position']: r for r in entries}
        if any(p not in by_pos or by_pos[p]['status'] not in ('confirmado', 'corrigido') or (verify and verify(c, event['id'], p)['state'] not in ('consensus', 'manual_locked')) for p in range(1, 6)):
            continue
        items.append({'event': event, 'prizes': [by_pos[p]['number'] for p in range(1, 6)], 'timestamp': when.isoformat(), 'recent': now - when <= timedelta(minutes=window_minutes)})
    items.sort(key=lambda x: (x['timestamp'], x['event']['id']), reverse=True)
    recent = [x for x in items if x['recent']]
    priority = recent[0] if recent else None
    if priority:
        others = [x for x in items if x is not priority]
        rotation = [priority] if not others else [v for other in others for v in (priority, other)]
    else:
        rotation = items
    rotation = rotation[:80]
    index = int(now.timestamp() // 20) % len(rotation) if rotation else None
    return {'mode': 'HISTORICO_ALTERNADO', 'priority': priority, 'items': items[:40], 'rotation': rotation, 'active_index': index, 'rotation_seconds': 20, 'window_minutes': window_minutes}
