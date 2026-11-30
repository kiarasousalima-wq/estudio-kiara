"""Local-only renewal. Server and OBS lifetime independent of key lifetime."""
import threading

def serve_persistent(candidate,host,first_key,*,read=input,write=print):
    server=candidate.ingress
    worker=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.2},daemon=True)
    worker.start()
    try:
        key=first_key
        while candidate.process.poll() is None:
            if key:write('Chave temporaria (5 minutos; nao compartilhe): '+key,flush=True)
            else:write('Rota privada indisponivel. Nenhuma chave emitida.',flush=True)
            cmd=read('ENTER = nova chave sem reiniciar OBS | S = encerrar: ').strip().upper()
            if cmd=='S' or candidate.process.poll() is not None:break
            if cmd=='':key=candidate.route.issue()
            else:
                write('Use ENTER ou S.',flush=True)
                key=None
    except (KeyboardInterrupt,EOFError):pass
    finally:
        candidate.route.revoke()
        server.shutdown()
        worker.join(5)
        if worker.is_alive():raise RuntimeError('Servidor de ensaio nao encerrou')
