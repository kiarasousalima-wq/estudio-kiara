"""Durable verified result archive. The database is server-only."""
import json
from kiara3.core import parse_time

def key(row):
    return row["game"],parse_time(row["draw_at"]).isoformat()

def merge_history(current, archived, blocked, limit=60):
    blocked={tuple(x) for x in blocked}
    merged={}
    for row in archived:
        k=key(row)
        if k not in blocked:
            merged[k]={**row,"status":"Arquivado • "+row["status"],"archived":True}
    for row in current:
        k=key(row)
        if k not in blocked:merged[k]=row
    return sorted(merged.values(),key=lambda row:parse_time(row["draw_at"]),reverse=True)[:limit]

class Archive:
    def __init__(self,url):
        self.url=url
        self.cached=[]
        self.count=0
        self.preexisting=None
        self.fingerprint=None
        self.pending={}
        self.blocked=set()

    def sync(self,state):
        rows=state["history"]
        blocks={tuple(k) for k in state.get("withdrawals",[])}
        for k in blocks:
            self.pending.pop(k,None);self.blocked.add(k)
        for row in rows:
            k=key(row)
            if k not in blocks:
                self.pending[k]=row;self.blocked.discard(k)
        # Avoid holding a cloud database awake when no public data changes.
        signature=json.dumps([rows,sorted(blocks)],sort_keys=True,ensure_ascii=False)
        if self.url and signature==self.fingerprint:
            self.pending.clear();self.blocked.clear()
            return self.attach(state)
        if not self.url:
            state["archive_status"]="não configurado"
            return state
        try:
            import psycopg
            from psycopg.types.json import Jsonb
            with psycopg.connect(self.url,connect_timeout=15) as conn:
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL statement_timeout = 8000")
                    if self.preexisting is None:
                        cur.execute("SELECT count(*) FROM public.verified_result_history WHERE NOT withdrawn")
                        preexisting=cur.fetchone()[0]
                    else:preexisting=self.preexisting
                    for game,draw in sorted(self.blocked):
                        cur.execute("UPDATE public.verified_result_history SET withdrawn=true, observed_at=now() WHERE game=%s AND draw_at=%s AND NOT withdrawn",(game,draw))
                    for (game,draw),row in self.pending.items():
                        cur.execute("""INSERT INTO public.verified_result_history(game,draw_at,payload)
                            VALUES(%s,%s,%s)
                            ON CONFLICT(game,draw_at) DO UPDATE
                            SET payload=EXCLUDED.payload, observed_at=now(), withdrawn=false
                            WHERE verified_result_history.payload IS DISTINCT FROM EXCLUDED.payload OR verified_result_history.withdrawn""",(game,draw,Jsonb(row)))
                    cur.execute("SELECT count(*) FROM public.verified_result_history WHERE NOT withdrawn")
                    count=cur.fetchone()[0]
                    cur.execute("SELECT payload,observed_at FROM public.verified_result_history WHERE NOT withdrawn ORDER BY draw_at DESC,game LIMIT 60")
                    cached=[{**payload,"archive_observed_at":observed.isoformat()} for payload,observed in cur.fetchall()]
            self.preexisting=preexisting
            self.count=count
            self.cached=cached
            self.fingerprint=signature
            self.pending.clear();self.blocked.clear()
            print("Archive sync: active=%d preexisting=%d"%(count,preexisting),flush=True)
            return self.attach(state)
        except Exception as exc:
            # No credentials or arbitrary driver error messages in public responses/logs.
            msg=str(exc).lower()
            category=next((label for fragment,label in [("unsupported startup parameter","startup parameter"),("password authentication failed","authentication"),("connection timed out","timeout"),("timeout expired","timeout"),("could not translate host","dns"),("network is unreachable","network"),("connection refused","refused"),("certificate","tls certificate"),("channel binding","tls channel binding"),("permission denied","permissions"),("endpoint is disabled","endpoint disabled")] if fragment in msg),"other")
            print("Archive failure:",type(exc).__name__,"category="+category,"sqlstate="+str(getattr(exc,"sqlstate",None)),flush=True)
            self.fingerprint=None
            state["archive_status"]="temporariamente indisponível"
            # Keep previously verified history available during a database outage.
            # Never treat cached rows as live announcements or reintroduce withdrawals.
            state["history"]=merge_history(rows,self.cached,self.blocked | blocks)
            state["history_scope"]=("Banco temporariamente indisponível; histórico verificado em memória pode estar incompleto. "
                                    "Resultados arquivados não são novos anúncios." if self.cached else
                                    "Banco temporariamente indisponível; apenas resultados verificados na consulta atual.")
            return state

    def attach(self,state):
        state["history"]=merge_history(state["history"],self.cached,state.get("withdrawals",[]))
        state["archive_status"]="persistente"
        state["archive_count"]=self.count
        state["archive_preexisting_count"]=self.preexisting
        state["history_scope"]="Histórico persistente no servidor; exibição dos 60 registros mais recentes. Resultados arquivados não são novos anúncios."
        return state
