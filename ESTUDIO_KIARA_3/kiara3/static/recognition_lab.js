/* Dedicated local recognition rehearsals. No draw mutation or publication API. */
'use strict';
(() => {
  function parseExpected(value, game = 'rio') {
    if (!value.trim()) return undefined;
    const seen = new Set(), max = game === 'federal' ? 5 : 7;
    return value.trim().split(/[,;\n]/).map(row => {
      const match = row.trim().match(/^([1-7])\s*:\s*([0-9]+)$/);
      if (!match) throw Error('Gabarito inválido. Use 1:0001,2:0123 com todos os zeros.');
      const position = Number(match[1]), number = match[2];
      const lengths = game === 'federal' ? [6] : (position === 7 ? [3, 4] : [4]);
      if (position > max || seen.has(position) || !lengths.includes(number.length)) {
        throw Error('Confira posições, repetições e algarismos do gabarito para esta modalidade.');
      }
      seen.add(position);
      return { position, number };
    }).sort((a, b) => a.position - b.position);
  }
  if (typeof module !== 'undefined') module.exports = { parseExpected };
  if (typeof document === 'undefined') return;

  function mount() {
    const panel = document.getElementById('recognition-lab-panel');
    if (!panel || panel.dataset.mounted) return;
    panel.dataset.mounted = 'true';
    panel.innerHTML = `
      <h2>Laboratório de reconhecimento · voz e OCR</h2>
      <p>Teste uma amostra real no computador e confira o texto e os números reconhecidos. Este ensaio não registra prêmios, não publica resultados e não realiza apostas.</p>
      <p>Uma amostra correta é evidência local. A qualidade em uma transmissão ao vivo exige ensaio com o áudio e a imagem reais da origem.</p>
      <div data-lab="engines" role="status" aria-live="polite">Carregando diagnóstico dos motores locais…</div>
      <button type="button" data-lab="refresh">Atualizar diagnóstico</button>
      <label>Motor do ensaio<select data-lab="kind"><option value="ocr">OCR · imagem PNG</option><option value="voice">Voz · áudio WAV ou WebM</option></select></label>
      <label>Modalidade dos números<select data-lab="game"><option value="rio">Rio</option><option value="look">Look Goiás</option><option value="federal">Federal</option></select></label>
      <label>Arquivo da amostra<input data-lab="file" type="file" accept="image/png,.png"></label>
      <p data-lab="limits">PNG até 8 MiB e 8 megapixels. Inclua a posição explícita e o número completo de cada prêmio.</p>
      <label>Gabarito esperado (opcional)<textarea data-lab="expected" rows="2" placeholder="1:0001,2:0123" maxlength="140"></textarea></label>
      <p>Sem gabarito, o relatório mostra a leitura sem declarar aprovação. Com gabarito, a comparação exige os mesmos prêmios, posições e zeros iniciais. Na Federal use 6 algarismos por prêmio.</p>
      <div><button type="button" data-lab="run">Executar teste local</button>
      <button type="button" data-lab="export" disabled>Exportar relatório JSON</button></div>
      <p data-lab="status" role="status" aria-live="polite">Selecione um arquivo de teste.</p>
      <div data-lab="result" hidden>
        <p data-lab="summary"></p><p data-lab="timing"></p>
        <h3>Texto reconhecido</h3><pre data-lab="text" style="white-space:pre-wrap;overflow-wrap:anywhere"></pre>
        <h3>Prêmios reconhecidos</h3><div style="overflow:auto"><table><thead><tr><th>Posição</th><th>Número</th><th>Comparação</th></tr></thead><tbody data-lab="prizes"></tbody></table></div>
        <p data-lab="comparison"></p><p data-lab="warnings" style="white-space:pre-wrap"></p>
        <p>Relatório somente desta amostra. Nenhuma validação de transmissão ao vivo é declarada.</p>
      </div>`;
    const el = name => panel.querySelector(`[data-lab="${name}"]`);
    let report = null, busy = false, diagnostics = null;
    const maxBytes = 8 * 1024 * 1024;
    async function api(path, body) {
      const response = await fetch(path, { method: body ? 'POST' : 'GET', cache: 'no-store',
        headers: { 'X-Kiara-Token': window.KIARA_TOKEN || '', ...(body ? { 'Content-Type': 'application/json' } : {}) },
        body: body ? JSON.stringify(body) : undefined });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || data.detail || `Erro HTTP ${response.status}`);
      return data;
    }
    function clearReport() {
      report = null;
      el('export').disabled = true;
      el('result').hidden = true;
    }
    async function refresh() {
      const data = await api('/api/capture/status');
      diagnostics = data;
      el('engines').replaceChildren();
      for (const [key, label] of [['image', 'OCR'], ['audio', 'Voz']]) {
        const status = data[key] || {}, line = document.createElement('p');
        line.textContent = `${label} · ${status.engine || 'motor local'} · ${status.ready ? 'disponível para ensaio' : 'indisponível'}: ${status.detail || 'Sem diagnóstico.'}`;
        el('engines').append(line);
      }
    }
    function render(result) {
      report = result;
      el('result').hidden = false;
      el('export').disabled = false;
      const comparison = result.comparison;
      el('summary').textContent = comparison ? (comparison.pass ? 'A amostra corresponde exatamente ao gabarito informado.' : 'A amostra diverge do gabarito informado.') : 'Leitura concluída sem gabarito: precisão não avaliada.';
      el('timing').textContent = `${result.engine} · reconhecimento ${result.timing.recognition_ms} ms · interpretação ${result.timing.parse_ms} ms · total ${result.timing.total_ms} ms`;
      el('text').textContent = result.text || '(nenhum texto)';
      el('prizes').replaceChildren();
      for (const item of result.prizes) {
        const row = document.createElement('tr');
        const matched = comparison?.matched.some(r => r.position === item.position && r.number === item.number);
        for (const value of [`${item.position}º`, item.number, comparison ? (matched ? 'Corresponde ao gabarito' : 'Inesperado/divergente') : 'Sem gabarito']) {
          const cell = document.createElement('td'); cell.textContent = value; row.append(cell);
        }
        el('prizes').append(row);
      }
      if (!result.prizes.length) {
        const row = document.createElement('tr'), cell = document.createElement('td');
        cell.colSpan = 3; cell.textContent = 'Nenhum prêmio completo e inequívoco reconhecido.'; row.append(cell); el('prizes').append(row);
      }
      const describe = rows => rows.map(r => `${r.position}º: ${r.number}`).join(', ') || 'nenhum';
      el('comparison').textContent = comparison ? `Correspondentes: ${describe(comparison.matched)}. Ausentes: ${describe(comparison.missing)}. Inesperados: ${describe(comparison.unexpected)}.` : 'Informe um gabarito para medir a correspondência exata.';
      el('warnings').textContent = [result.parse_error, ...(result.warnings || [])].filter(Boolean).join('\n');
    }
    function readBase64(file) {
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onerror = () => reject(Error('Não foi possível ler o arquivo.'));
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.readAsDataURL(file);
      });
    }
    async function run() {
      if (busy) return;
      clearReport();
      try {
        const kind = el('kind').value, game = el('game').value, file = el('file').files[0];
        if (!file || !file.size || file.size > maxBytes) throw Error('Selecione uma amostra não vazia com até 8 MiB.');
        if (diagnostics && !diagnostics[kind === 'ocr' ? 'image' : 'audio']?.ready) throw Error(diagnostics[kind === 'ocr' ? 'image' : 'audio']?.detail || 'Motor local indisponível; atualize o diagnóstico.');
        const expected = parseExpected(el('expected').value, game);
        const header = new Uint8Array(await file.slice(0, 12).arrayBuffer());
        const png = [137,80,78,71,13,10,26,10].every((b, i) => header[i] === b);
        const wav = String.fromCharCode(...header.slice(0, 4)) === 'RIFF' && String.fromCharCode(...header.slice(8, 12)) === 'WAVE';
        const webm = [26,69,223,163].every((b, i) => header[i] === b);
        if (kind === 'ocr' ? !png : !(wav || webm)) throw Error(kind === 'ocr' ? 'O arquivo precisa ser PNG real.' : 'O arquivo precisa ser WAV ou WebM real.');
        busy = true; el('run').disabled = true;
        for (const name of ['kind', 'game', 'file', 'expected']) el(name).disabled = true;
        el('status').textContent = 'Executando o motor local na amostra; aguarde…';
        const result = await api('/api/capture/test', { kind, game, payload: await readBase64(file), ...(expected ? { expected } : {}) });
        render({ ...result, sample_name: file.name });
        el('status').textContent = 'Ensaio concluído. Revise a leitura e exporte a evidência, se desejar.';
      } catch (error) {
        el('status').textContent = `Teste não concluído: ${error.message}`;
      } finally {
        busy = false; el('run').disabled = false;
        for (const name of ['kind', 'game', 'file', 'expected']) el(name).disabled = false;
      }
    }
    el('kind').addEventListener('change', () => {
      clearReport(); el('file').value = '';
      const voice = el('kind').value === 'voice';
      el('file').accept = voice ? 'audio/wav,audio/x-wav,audio/webm,.wav,.webm' : 'image/png,.png';
      el('limits').textContent = voice ? 'WAV ou WebM até 8 MiB e 30 segundos. Anuncie a posição e os algarismos individualmente, por exemplo: “primeiro prêmio zero zero zero um”.' : 'PNG até 8 MiB e 8 megapixels. Inclua a posição explícita e o número completo de cada prêmio.';
      el('status').textContent = 'Selecione um arquivo de teste.';
    });
    for (const name of ['file', 'game', 'expected']) el(name).addEventListener('change', clearReport);
    el('run').addEventListener('click', run);
    el('refresh').addEventListener('click', () => refresh().catch(error => { el('engines').textContent = `Falha no diagnóstico: ${error.message}`; }));
    el('export').addEventListener('click', () => {
      if (!report) return;
      const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a'); link.href = url; link.download = `kiara-ensaio-${report.kind}-${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
      document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    refresh().catch(error => { el('engines').textContent = `Falha no diagnóstico: ${error.message}`; });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
