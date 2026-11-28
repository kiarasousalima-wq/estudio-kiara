(() => {
  const el = id => document.getElementById(id);
  const key = document.querySelector('meta[name="kiara-key"]').content;
  async function api(path, method = 'GET', data) {
    const response = await fetch(path, {
      method, cache: 'no-store',
      headers: {'X-Kiara-Key': key, ...(data ? {'Content-Type': 'application/json'} : {})},
      body: data ? JSON.stringify(data) : undefined,
    });
    const payload = await response.json();
    if (!response.ok) throw Error(payload.detail || `HTTP ${response.status}`);
    return payload;
  }
  async function refresh() {
    try {
      const state = await api('/api/public-sources');
      el('publicSourceEnabled').checked = state.enabled;
      if (document.activeElement !== el('publicSourceInterval')) el('publicSourceInterval').value = state.interval_seconds;
      el('publicSourceStatus').textContent = `${state.enabled ? 'Consulta automática ativa' : 'Consulta automática pausada'} · Última varredura: ${state.last_check || 'nenhuma'}${state.busy ? ' · Em andamento' : ''}. Portais públicos, sem confirmação oficial.`;
      const body = el('publicSourceRows'); body.replaceChildren();
      for (const source of state.sources) {
        const row = document.createElement('tr');
        for (const value of [source.name + (source.enabled ? '' : ' · pausada'), source.checked || '—', String(source.observations), String(source.matched), source.error || '—']) {
          const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
        }
        body.append(row);
      }
    } catch (error) { el('publicSourceStatus').textContent = `Falha ao consultar fontes: ${error.message}`; }
  }
  el('publicSourceSave').addEventListener('click', async () => {
    const button = el('publicSourceSave'); button.disabled = true;
    try {
      const interval_seconds = Number(el('publicSourceInterval').value);
      await api('/api/public-sources', 'PUT', {enabled:el('publicSourceEnabled').checked, interval_seconds});
      await refresh();
    } catch (error) { el('publicSourceStatus').textContent = error.message; }
    finally { button.disabled = false; }
  });
  el('publicSourceCheck').addEventListener('click', async () => {
    const button = el('publicSourceCheck'); button.disabled = true;
    el('publicSourceStatus').textContent = 'Consultando páginas públicas…';
    try {
      const result = await api('/api/public-sources/check', 'POST');
      await refresh();
      el('publicSourceStatus').textContent += ` ${result.accepted} leitura(s) nova(s), ${result.matched} sessão(ões) associada(s).`;
    } catch (error) { el('publicSourceStatus').textContent = error.message; }
    finally { button.disabled = false; }
  });
  refresh(); setInterval(refresh, 10000);
})();
