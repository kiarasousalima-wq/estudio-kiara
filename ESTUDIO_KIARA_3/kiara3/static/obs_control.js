/* Local OBS WebSocket settings. Optional Windows-protected credential; no plaintext in browser storage. */
'use strict';
(() => {
  const root = document.getElementById('obs-connection-panel');
  if (!root) return;
  const fourMode = document.title.includes('R2');
  const phases = {espera: 'Espera', resultados: 'Resultados', emergencia: 'Emergência', encerrada: 'Transmissão encerrada'};
  root.innerHTML = `
    <h2>Conectar ao OBS Studio</h2>
    <p class="muted">A Kiara procura o OBS local e autentica automaticamente. A porta e a senha podem ser informadas manualmente apenas se necessário.</p>
    <form id="obs-conn-form">
      <div class="field-row">
        <div class="field"><label for="obs-conn-host">Computador local</label><select id="obs-conn-host"><option value="127.0.0.1">127.0.0.1</option><option value="localhost">localhost</option><option value="::1">::1 (IPv6 local)</option></select></div>
        <div class="field"><label for="obs-conn-port">Porta WebSocket</label><input id="obs-conn-port" type="number" min="1" max="65535" step="1" value="4455" required></div>
      </div>
      <div class="field"><label for="obs-conn-password">Senha WebSocket</label><input id="obs-conn-password" type="password" autocomplete="off" maxlength="4096" placeholder="Senha configurada no OBS"></div>
      <p id="obs-conn-credential" class="muted">Conexão automática local. A senha não sai do computador.</p>
      <div class="card-actions"><button id="obs-conn-connect" class="button" type="submit">Conectar / testar</button><button id="obs-conn-disconnect" class="button secondary" type="button">Desconectar</button><button id="obs-conn-refresh" class="button secondary" type="button">Atualizar estado</button></div>
      <div class="card-actions"><button id="obs-conn-remember" class="button secondary" type="button" disabled>Lembrar senha neste Windows</button><button id="obs-conn-forget" class="button secondary" type="button" disabled>Esquecer senha salva</button></div>
    </form>
    <div class="card-actions"><button id="obs-conn-prepare" class="button" type="button">Preparar quatro cenas Kiara</button></div><p class="muted">Cria as quatro cenas dedicadas, com fonte Full HD compartilhada e verificada. Preserva as cenas particulares e não inicia transmissão ou gravação. Fonte nova começa muda para conferir o áudio.</p>
    <p id="obs-conn-status" class="muted" role="status" aria-live="polite">Consultando OBS…</p>
    <p id="obs-conn-feedback" role="status" aria-live="polite"></p>
    <form id="obs-conn-scene-form"><div class="field"><label for="obs-conn-scene">Cena atual no OBS</label><select id="obs-conn-scene"><option value="">Conecte para listar cenas</option></select></div><button id="obs-conn-switch" class="button secondary" type="submit" disabled>Trocar para esta cena</button></form>
    <form id="obs-conn-map-form" style="margin-top:18px"><h3>Cenas automáticas</h3><p class="muted">Cada fase possui uma cena dedicada. Use Preparar quatro cenas para corrigir o mapa antigo.</p>
      ${Object.entries(phases).map(([phase, title]) => `<div class="field"><label for="obs-conn-map-${phase}">${title}</label><select id="obs-conn-map-${phase}" data-obs-phase="${phase}"><option value="">Sem troca automática</option></select></div>`).join('')}
      <div class="card-actions"><button id="obs-conn-single" class="button secondary" type="button" disabled>Cena única (modo antigo)</button><button id="obs-conn-save" class="button secondary" type="submit">Salvar mapa de cenas</button><button id="obs-conn-auto" class="button secondary" type="button">Retomar cenas automáticas</button></div>
    </form>
    <p class="muted">Desconectar interrompe o controle pelo KIARA e apaga a senha da sessão e a senha protegida. A transmissão continua no OBS. Fonte Navegador: <a href="/live" target="_blank" rel="noopener">abrir tela da live</a> (1920 × 1080).</p>`;
  const el = id => document.getElementById(`obs-conn-${id}`);
  let busy = false, initialized = false, current = {connected: false, scenes: []}, mapDirty = false;
  const feedback = text => { el('feedback').textContent = text; };
  const configureButtons = () => {
    root.querySelectorAll('button').forEach(button => { button.disabled = busy; });
    el('prepare').disabled = busy || current.streaming === true;
    el('switch').disabled = busy || !current.connected || !el('scene').value;
    el('auto').disabled = busy || !current.connected;
    el('remember').disabled = busy || !current.remember_available || !current.connected || current.streaming !== false || !current.password_configured || current.remembered;
    el('forget').disabled = busy || !(current.remembered || current.remember_fault);
    el('single').hidden = fourMode;
    el('single').disabled = fourMode || busy || mapDirty || !current.connected || current.streaming !== false ||
      !Array.isArray(current.scenes) || current.scenes.length !== 1 || current.scenes[0] !== current.scene ||
      Object.values(current.config?.scene_map || {}).some(Boolean);
    // A saved scene map can be reviewed and edited while OBS is unavailable.
  };
  async function api(path, data) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), path === '/api/obs/prepare-output' ? 90000 : 18000);
    try {
      const response = await fetch(path, {cache: 'no-store', signal: controller.signal,
        ...(data === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Kiara-Token': window.KIARA_TOKEN}, body: JSON.stringify(data)})});
      const value = await response.json();
      if (!response.ok) throw Error(value.error || 'Falha no controle do OBS.');
      return value;
    } catch (error) {
      if (error.name === 'AbortError') throw Error('O controle OBS excedeu o tempo de resposta. Confira a porta e o servidor WebSocket.');
      throw error;
    } finally { clearTimeout(timer); }
  }
  function fillScenes(select, names, selected, emptyLabel) {
    const options = [new Option(emptyLabel, '')];
    for (const name of names) options.push(new Option(name, name));
    if (selected && !names.includes(selected)) options.push(new Option(`${selected} (indisponível)`, selected));
    select.replaceChildren(...options);
    select.value = selected || '';
  }
  function render(value) {
    current = value;
    const config = value.config || {};
    if (!initialized) {
      el('host').value = config.host || '127.0.0.1';
      el('port').value = config.port || 4455;
      initialized = true;
    }
    const names = Array.isArray(value.scenes) ? value.scenes : [];
    fillScenes(el('scene'), names, value.scene, value.connected ? 'Escolha uma cena' : 'Conecte para listar cenas');
    for (const phase of Object.keys(phases)) {
      const selected = mapDirty ? el(`map-${phase}`).value : config.scene_map?.[phase];
      fillScenes(el(`map-${phase}`), names, selected, 'Sem troca automática');
    }
    el('status').textContent = value.connected ? `OBS conectado · Cena: ${value.scene || '—'} · ${value.streaming ? 'Transmitindo' : 'Transmissão parada'}` : value.enabled === false ? 'Controle OBS desconectado.' : `OBS indisponível: ${value.error || 'Confira o servidor WebSocket no OBS.'}`;
    el('credential').textContent = value.remember_fault ? 'Falha no armazenamento protegido. Use Esquecer senha salva para limpar.' : value.remembered ? 'Senha protegida neste usuário Windows. Desconectar apaga a senha salva.' : value.password_configured ? 'Senha disponível nesta sessão ou no ambiente local. Deixe o campo vazio para mantê-la. Não é gravada pelo painel.' : 'Conexão automática local. A senha não sai do computador. Se a autenticação no OBS estiver desligada, deixe vazio.';
    if (value.automatic && value.enabled !== false) {
      el('status').textContent += ' · ' + value.automatic.detail;
    }
    configureButtons();
  }
  async function operation(callback) {
    if (busy) return;
    busy = true;
    configureButtons();
    feedback('Aguarde…');
    try { await callback(); }
    catch (error) { feedback(error.message || 'Não foi possível acessar o controle OBS.'); }
    finally { busy = false; configureButtons(); }
  }
  const refresh = async () => render(await api('/api/obs'));
  el('form').addEventListener('submit', event => {
    event.preventDefault();
    operation(async () => {
      const data = {host: el('host').value, port: Number(el('port').value)};
      if (el('password').value) data.password = el('password').value;
      // Remove the typed credential even when the server rejects authentication.
      el('password').value = '';
      try {
        render(await api('/api/obs/connect', data));
        feedback('Conexão testada. Cenas disponíveis abaixo.');
      } catch (error) {
        await refresh().catch(() => {});
        throw error;
      }
    });
  });
  el('prepare').addEventListener('click', () => {
    if (!window.confirm('Preparar as quatro cenas dedicadas e corrigir o mapa no OBS, fora de transmissão e gravação? Autoriza ler a configuração WebSocket do OBS deste usuário Windows somente se a conexão atual falhar. A senha não sai do PC.')) return;
    operation(async () => {
      try {
        const result = await api('/api/obs/prepare-output', {confirm:'PREPARAR KIARA',use_local_config:true});
        if (result.verified !== true || result.selected !== true) throw Error('Preparação não confirmada.');
        mapDirty = false; initialized = false; await refresh();
        feedback('Cenas e fonte verificadas. Cena atual: ' + result.scene + ' · 1920 × 1080. ' + (result.muted ? 'Fonte muda: confira o áudio no mixer.' : 'Fonte com áudio habilitado.') + ' Mapa automático atualizado.');
      } catch (error) { await refresh().catch(() => {}); throw error; }
    });
  });
  el('disconnect').addEventListener('click', () => operation(async () => {
    render(await api('/api/obs/disconnect', {}));
    el('password').value = '';
    feedback('Controle desconectado. A transmissão do OBS continua.');
  }));
  el('remember').addEventListener('click', () => {
    if (!window.confirm('Salvar a senha da sessão com a proteção do usuário atual do Windows para as próximas aberturas do Kiara?')) return;
    operation(async () => { await api('/api/obs/remember', {confirm: 'LEMBRAR SENHA'}); await refresh(); feedback('Senha protegida no Windows.'); });
  });
  el('forget').addEventListener('click', () => {
    operation(async () => { await api('/api/obs/forget', {confirm: 'ESQUECER SENHA'}); await refresh(); feedback('Senha salva removida. A sessão atual permanece.'); });
  });
  el('refresh').addEventListener('click', () => operation(async () => { await refresh(); feedback('Estado atualizado.'); }));
  el('scene').addEventListener('change', configureButtons);
  el('scene-form').addEventListener('submit', event => {
    event.preventDefault();
    operation(async () => {
      if (!el('scene').value) throw Error('Escolha uma cena existente.');
      await api('/api/obs/scene', {name: el('scene').value});
      await refresh();
      feedback('Cena alterada. Para voltar ao mapa, use Retomar cenas automáticas.');
    });
  });
  el('map-form').addEventListener('change', () => { mapDirty = true; configureButtons(); });
  el('single').addEventListener('click', () => {
    if (el('single').disabled) return;
    if (!window.confirm('Usar a única cena existente nas quatro fases? A cena deve conter a fonte Navegador oficial da Kiara. Nenhuma cena será criada, e a transmissão não será iniciada.')) return;
    operation(async () => {
      await api('/api/obs/setup-single-scene', {confirm: 'USAR CENA UNICA'});
      mapDirty = false;
      await refresh();
      feedback('Mapa de cena única salvo. Controle manual, emergência e transmissão preservados.');
    });
  });
  el('map-form').addEventListener('submit', event => {
    event.preventDefault();
    operation(async () => {
      const scene_map = Object.fromEntries(Object.keys(phases).map(phase => [phase, el(`map-${phase}`).value]));
      await api('/api/obs/config', {scene_map});
      mapDirty = false;
      await refresh();
      feedback('Mapa salvo. Use Retomar cenas automáticas para aplicar após uma troca manual.');
    });
  });
  el('auto').addEventListener('click', () => operation(async () => {
    await api('/api/obs/auto', {});
    feedback('Trocas automáticas retomadas conforme o mapa de cenas.');
    await refresh();
  }));
  refresh().catch(error => { el('status').textContent = `Não foi possível consultar o OBS: ${error.message}`; });
  let polling=false;
  setInterval(async()=>{if(busy||polling||root.contains(document.activeElement)||mapDirty)return;polling=true;try{const value=await api('/api/obs');if(value.connected!==current.connected||value.config?.port!==current.config?.port)initialized=false;render(value);}catch{}finally{polling=false;}},6000);
})();
