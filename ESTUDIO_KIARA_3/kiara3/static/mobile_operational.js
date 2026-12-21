/* Existing local panel; no external requests, no secrets persisted. */
'use strict';
(() => {
  const root = document.getElementById('mobile-operational-panel');
  if (!root) return;
  root.innerHTML = `
    <span class="eyebrow">CONTROLE PELO CELULAR</span>
    <h2>Kiara Mobile operacional</h2>
    <p class="muted">Use o mesmo Wi-Fi privado do computador. O aplicativo de ensaio continua separado. O controle real começa bloqueado a cada abertura.</p>
    <p id="mobile-local-status" role="status" aria-live="polite">Consultando…</p>
    <div class="card-actions">
      <button type="button" class="button" id="mobile-start">Iniciar conexão</button>
      <button type="button" class="button secondary" id="mobile-pair">Gerar código de pareamento</button>
      <button type="button" class="button secondary" id="mobile-enable">Habilitar controle real</button>
      <button type="button" class="button secondary" id="mobile-disable">Bloquear controle</button>
      <button type="button" class="button secondary" id="mobile-revoke">Revogar aparelho</button>
      <button type="button" class="button secondary" id="mobile-stop">Encerrar conexão</button>
      <button type="button" class="button secondary" id="mobile-refresh">Atualizar estado</button>
    </div>
    <div class="field" id="mobile-code-field" hidden><label for="mobile-code">Código privado (5 minutos). Copie somente para seu celular.</label>
      <input id="mobile-code" readonly autocomplete="off" spellcheck="false"><button type="button" class="button secondary" id="mobile-hide-code">Ocultar código</button>
    </div>
    <p id="mobile-feedback" role="status" aria-live="polite"></p>
    <p class="muted">O controle real pode abrir o OBS Studio, conectar o Kiara ao WebSocket do OBS, ativar a emergência e retomar as cenas automáticas. Abrir e conectar não iniciam a transmissão nem a gravação. Não exponha a porta do painel ou do OBS à internet.</p>`;
  const el = name => document.getElementById('mobile-'+name);
  let busy = false, current = null, expiry = 0;
  function clearCode(){
    el('code').value = '';el('code-field').hidden = true;expiry=0;
  }
  function render(s) {
    current = s;
    const text = !s ? 'Estado não confirmado.' : !s.active ? 'Conexão encerrada.' : s.fault ? 'Revogação pendente. Controle bloqueado.' : !s.paired ? 'Conexão ativa • aguardando pareamento.' : s.enabled ? 'Conexão ativa • controle REAL habilitado.' : 'Aparelho autorizado • controle bloqueado.';
    el('local-status').textContent = text;
    if (!s || !s.active || s.paired || s.fault || (expiry && Date.now()>=expiry)) clearCode();
    el('start').disabled=busy || !!s?.active;
    el('pair').disabled=busy || !s?.active || !!s?.paired || !!s?.fault;
    el('enable').disabled=busy || !s?.active || !s?.paired || !!s?.fault || !!s?.enabled;
    el('disable').disabled=busy || s?.active===false;
    el('revoke').disabled=busy || !s?.active || (!s?.paired && !s?.fault);
    el('stop').disabled=busy || s?.active===false;
    el('refresh').disabled=busy;
  }
  async function api(action,body={}) {
    const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),20000);
    try {
      const res=await fetch('/api/mobile/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Kiara-Token':window.KIARA_TOKEN},body:JSON.stringify(body),cache:'no-store',signal:ctl.signal});
      const data=await res.json();if(!res.ok)throw Error(data.error||'Operação não confirmada.');
      return data;
    } finally {clearTimeout(timer);}
  }
  async function op(action,body={},quiet=false){
    if(busy)return;
    busy=true;render(current);
    try{
      const s=await api(action,body);
      render(s);
      if(action==='pair'&&typeof s.pairing==='string'){
        el('code').value=s.pairing;el('code-field').hidden=false;expiry=Date.now()+300000;
      }
      if(!quiet)el('feedback').textContent='Estado atualizado.';
    }catch(e){
      render(null);
      el('feedback').textContent=e.name==='AbortError'?'Resposta incerta. Atualize o estado antes de repetir.':(e.message||'Falha na conexão.');
    }finally{busy=false;render(current);}
  }
  for(const action of ['start','pair','disable','stop'])el(action).addEventListener('click',()=>op(action));
  el('refresh').addEventListener('click',()=>op('status'));
  el('enable').addEventListener('click',()=>{if(window.confirm('Autorizar o celular a alterar o Kiara e OBS principais?'))op('enable',{confirm:'OPERACAO REAL'});});
  el('revoke').addEventListener('click',()=>{if(window.confirm('Revogar o aparelho e bloquear seu acesso?'))op('revoke',{confirm:'REVOGAR'});});
  el('hide-code').addEventListener('click',clearCode);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)clearCode();});
  setInterval(()=>{if(expiry && Date.now()>=expiry)clearCode();if(current?.active && !document.hidden)op('status',{},true);},5000);
  op('status',{},true);
})();
