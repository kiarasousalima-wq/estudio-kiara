'use strict';
let palpiteDraft = null;
const palpiteType = {milhar:'Milhar',centena:'Centena',dezena:'Dezena',dupla:'Dupla',terno:'Terno'};
function palpiteMessage(id, text) { document.getElementById(id).textContent = text; }
function showCandidates(imported) {
  palpiteDraft = imported.status === 'draft' ? imported : null;
  const body = document.getElementById('palpiteCandidates');
  body.replaceChildren();
  const items = imported.status === 'active' ? imported.selected : imported.candidates;
  items.forEach((item, index) => {
    const row = document.createElement('tr');
    const toggle = document.createElement('input');
    toggle.type = 'checkbox'; toggle.checked = true; toggle.value = String(index);
    toggle.disabled = !palpiteDraft;
    const cell = document.createElement('td'); cell.append(toggle); row.append(cell);
    for (const value of [palpiteType[item.kind] || item.kind, item.value]) {
      const td = document.createElement('td'); td.textContent = value; row.append(td);
    }
    body.append(row);
  });
  document.getElementById('palpiteActivate').disabled = !palpiteDraft;
  palpiteMessage('palpiteReviewStatus', imported.status === 'draft' ?
    `${imported.candidates.length} itens identificados. Confira e ative somente os corretos.` :
    `${imported.selected.length} palpites ativos nesta sessão.`);
}
async function loadPalpiteSession() {
  const eventId = document.getElementById('events').value;
  if (!eventId) return;
  const rows = await api(`/api/palpites?event_id=${encodeURIComponent(eventId)}`);
  if (rows.length) showCandidates(rows.find(x => x.status === 'draft') || rows.find(x => x.status === 'active') || rows[0]);
  else {
    palpiteDraft = null;
    document.getElementById('palpiteCandidates').replaceChildren();
    document.getElementById('palpiteActivate').disabled = true;
    palpiteMessage('palpiteReviewStatus', 'Nenhum PDF importado para esta sessão.');
  }
}
async function loadPalpiteSettings() {
  const settings = await api('/api/palpites/settings');
  document.getElementById('palpiteShow').checked = settings.show;
  document.getElementById('palpiteWindow').value = settings.window_minutes;
}
document.getElementById('palpiteImport').addEventListener('click', async () => {
  const status = 'palpiteImportStatus', button = document.getElementById('palpiteImport');
  button.disabled = true;
  try {
    const file = document.getElementById('palpiteFile').files[0];
    if (!file) throw Error('Escolha um PDF de palpites.');
    if (file.size > 8 * 1024 * 1024) throw Error('PDF acima de 8 MiB.');
    const eventId = id();
    const response = await fetch(`/api/palpites/import?event_id=${eventId}`, {
      method: 'POST', headers: {'X-Kiara-Key': key, 'Content-Type': 'application/pdf'}, body: file
    });
    const data = await response.json();
    if (!response.ok) throw Error(data.detail || 'Não foi possível ler o PDF.');
    showCandidates(data);
    palpiteMessage(status, `PDF lido: ${data.candidates.length} itens. Revise antes de ativar.`);
  } catch (error) { palpiteMessage(status, error.message); }
  finally { button.disabled = false; }
});
document.getElementById('palpiteActivate').addEventListener('click', async () => {
  const button = document.getElementById('palpiteActivate'); button.disabled = true;
  try {
    if (!palpiteDraft || palpiteDraft.event_id !== id()) throw Error('A sessão mudou. Importe novamente na sessão correta.');
    const selected = [...document.querySelectorAll('#palpiteCandidates input:checked')].map(x => Number(x.value));
    if (!selected.length) throw Error('Selecione ao menos um palpite.');
    const active = await api(`/api/palpites/${palpiteDraft.id}/activate`, 'PUT', {selected});
    await loadPalpiteSession();
    palpiteMessage('palpiteReviewStatus', `${active.selected.length} palpites ativados nesta sessão.`);
  } catch (error) { palpiteMessage('palpiteReviewStatus', error.message); button.disabled = false; }
});
document.getElementById('palpiteSettingsSave').addEventListener('click', async () => {
  try {
    const show = document.getElementById('palpiteShow').checked;
    const window_minutes = Number(document.getElementById('palpiteWindow').value);
    await api('/api/palpites/settings', 'PUT', {show, window_minutes});
    palpiteMessage('palpiteSettingsStatus', `Exibição ${show ? 'ligada' : 'desligada'} · prioridade por ${window_minutes} minutos.`);
  } catch (error) { palpiteMessage('palpiteSettingsStatus', error.message); }
});
document.getElementById('events').addEventListener('change', () => loadPalpiteSession().catch(e => palpiteMessage('palpiteReviewStatus', e.message)));
loadPalpiteSettings().catch(e => palpiteMessage('palpiteSettingsStatus', e.message));
setTimeout(() => loadPalpiteSession().catch(e => palpiteMessage('palpiteReviewStatus', e.message)), 500);
