"""Read-only local rehearsal display; never imports or publishes external data."""
from datetime import datetime
import scheduling

def last_federal(c,now,verify):
    # The name and number of positions must match explicitly; never infer a
    # modality from a random five-position session or use the external cache.
    for row in c.execute("SELECT * FROM events WHERE lower(trim(label)) IN ('federal','loteria federal') AND slots=5 AND digits IN (5,6) AND date<=? ORDER BY date DESC,time DESC,id DESC",(now.astimezone(scheduling.LOCAL).date().isoformat(),)):
        e=dict(row)
        if datetime.fromisoformat(e['date']+'T'+e['time']).replace(tzinfo=scheduling.LOCAL)>now:continue
        entries=scheduling.entries(c,e,verify)
        if len(entries)==5 and all(r['status'] in ('confirmado','corrigido') and r['verification']!='conflict' for r in entries):
            return {'event':e,'entries':[{'position':r['position'],'number':r['number']} for r in entries]}
    return None
