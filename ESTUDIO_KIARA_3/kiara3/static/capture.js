/* Authorized browser tab/window capture. Real PNG/WebM only; never confirms sources. */
'use strict';
(() => {
  const day = value => String(value || '').slice(0, 10);
  const incomplete = event => (event.verification?.confirmed_count || 0) < (event.game === 'federal' ? 5 : 7);
  const eligible = (event, now) => !event.canceled_at && incomplete(event) &&
    day(event.draw_at) === day(now) && Date.parse(event.draw_at) - 600000 <= Date.parse(now) &&
    Date.parse(now) < Date.parse(event.draw_at) + 5400000;
  function chooseActive(state, anchor) {
    if (!anchor || day(state.now) !== anchor.day) return null;
    const rows = (state.events || []).filter(e => e.game === anchor.game && eligible(e, state.now));
    const started = rows.filter(e => Date.parse(e.draw_at) <= Date.parse(state.now));
    return (started.length ? started.sort((a, b) => Date.parse(b.draw_at) - Date.parse(a.draw_at)) :
      rows.sort((a, b) => Date.parse(a.draw_at) - Date.parse(b.draw_at)))[0] || null;
  }
  function cropRect(w, h, values) {
    if (!w || !h || values.length !== 4 || !values.every(Number.isFinite) || values[0] < 0 ||
        values[1] < 0 || values[2] <= 0 || values[3] <= 0 || values[0] + values[2] > 100 || values[1] + values[3] > 100) {
      throw Error('Recorte inválido: informe X/Y/largura/altura em porcentagem dentro da imagem.');
    }
    return [Math.floor(w * values[0] / 100), Math.floor(h * values[1] / 100),
      Math.max(1, Math.floor(w * values[2] / 100)), Math.max(1, Math.floor(h * values[3] / 100))];
  }
  function pcmWav(samples, rate) {
    const bytes = new ArrayBuffer(44 + samples.length * 2), view = new DataView(bytes);
    const text = (offset, value) => { for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i)); };
    text(0, 'RIFF'); view.setUint32(4, 36 + samples.length * 2, true); text(8, 'WAVE');
    text(12, 'fmt '); view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
    view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    text(36, 'data'); view.setUint32(40, samples.length * 2, true);
    for (let i = 0; i < samples.length; i++) { const value = Math.max(-1, Math.min(1, samples[i])); view.setInt16(44 + i * 2, value * (value < 0 ? 32768 : 32767), true); }
    return new Blob([bytes], { type: 'audio/wav' });
  }
  if (typeof module !== 'undefined') module.exports = { chooseActive, cropRect, eligible, pcmWav };
  if (typeof document === 'undefined') return;

  function mount() {
    const panel = document.getElementById('capture-panel');
    if (!panel || panel.dataset.mounted) return;
    panel.dataset.mounted = 'true';
    panel.innerHTML = `
      <h2>Acompanhar sorteio ao vivo · voz e OCR</h2>
      <p>Cada prêmio reconhecido entra como PROVISÓRIO durante o anúncio; não é necessário esperar a lista completa. Os sites conferem e corrigem depois.</p>
      <label>Canal de origem<select data-cap="channel"><option value="">Escolha um dos canais indicados</option></select></label>
      <a data-cap="channel-link" class="button secondary" target="_blank" rel="noopener noreferrer" hidden>Abrir transmissões do canal ↗</a>
      <p>Abra a transmissão ativa e, abaixo, escolha a aba dela com o áudio compartilhado. Selecione a extração correspondente.</p>
      <p>Compartilhe uma aba/janela autorizada. OCR e voz registram prêmios provisórios com origem; a confirmação continua dependendo das fontes.</p>
      <label>Extração inicial (modalidade, data e horário)<select data-cap="event"><option value="">Selecione uma extração de hoje</option></select></label>
      <label>Origem da transmissão (opcional)<input data-cap="source" maxlength="90" placeholder="Preenchida automaticamente pela aba/janela compartilhada"></label>
      <label><input type="checkbox" data-cap="auto" checked> Acompanhar automaticamente a extração vigente da mesma modalidade e do mesmo dia</label>
      <div><label><input type="checkbox" data-cap="image" checked> OCR a cada 3 segundos</label>
      <label><input type="checkbox" data-cap="audio" checked> Voz em trechos de 6 segundos</label></div>
      <p>Para voz, escolha “Compartilhar áudio” no navegador. A captura não acessa o microfone. Anuncie a posição e os algarismos, por exemplo: “primeiro prêmio zero um dois três”.</p>
      <fieldset><legend>Recorte do OCR (% da imagem)</legend>
      <label>X <input type="number" data-cap="x" min="0" max="99" value="0"></label>
      <label>Y <input type="number" data-cap="y" min="0" max="99" value="0"></label>
      <label>Largura <input type="number" data-cap="w" min="1" max="100" value="100"></label>
      <label>Altura <input type="number" data-cap="h" min="1" max="100" value="100"></label>
      <small>Recorte somente a tabela de prêmios, incluindo a posição de cada número.</small></fieldset>
      <div><button type="button" data-cap="start">Escolher aba e acompanhar sorteio</button>
      <button type="button" data-cap="stop" disabled>Parar captura</button>
      <button type="button" data-cap="refresh">Atualizar diagnóstico e extrações</button></div>
      <p data-cap="status" role="status" aria-live="polite">Carregando diagnóstico local…</p>
      <p data-cap="target"></p><p data-cap="image-status" role="status"></p><p data-cap="audio-status" role="status"></p>
      <video data-cap="video" muted playsinline style="width:100%;max-height:300px;background:#111" hidden></video>
      <canvas data-cap="canvas" hidden></canvas>
      <p data-cap="last" style="white-space:pre-wrap"></p>`;
    const el = name => panel.querySelector(`[data-cap="${name}"]`);
    let state = null, diagnostics = null, stream = null, active = false, opening = false;
    let generation = 0, imageTimer = null, audioTimer = null, anchor = null;
    let queue = Promise.resolve(), controller = null, sessionSource = '', selectedEvent = null;
    let imageEnabled = false, audioEnabled = false;
    let audioContext = null, audioInput = null, audioProcessor = null, audioSink = null;
    let audioBuffer = [], audioSamples = 0, droppedSamples = 0;
    const video = el('video'), canvas = el('canvas');
    const message = (kind, text) => { el(`${kind}-status`).textContent = `${kind === 'image' ? 'OCR' : 'Voz'}: ${text}`; };
    async function api(path, body, signal) {
      const response = await fetch(path, { method: body ? 'POST' : 'GET', cache: 'no-store', signal,
        headers: body ? { 'Content-Type': 'application/json', 'X-Kiara-Token': window.KIARA_TOKEN || '' } : {},
        body: body ? JSON.stringify(body) : undefined });
      const data = await response.json();
      if (!response.ok) throw Error(data.error || data.detail || `Erro HTTP ${response.status}`);
      return data;
    }
    const label = e => `${({ rio: 'Rio', look: 'Look Goiás', federal: 'Federal' })[e.game] || e.game} · ${day(e.draw_at)} ${String(e.draw_at).slice(11, 16)} · ${e.label}`;
    async function refresh() {
      const results = await Promise.all([api('/api/state'), api('/api/capture/status'), api('/api/live-channels')]);
      state = results[0]; diagnostics = results[1];
      const channelValue = el('channel').value;
      el('channel').replaceChildren(new Option('Escolha um dos canais indicados', ''));
      for(const channel of results[2].items || []) {
        const option = new Option(channel.name, channel.id);
        option.dataset.url = channel.url; el('channel').append(option);
      }
      if([...el('channel').options].some(o=>o.value===channelValue))el('channel').value=channelValue;
      const value = el('event').value;
      el('event').replaceChildren(new Option('Selecione uma extração de hoje', ''));
      for (const event of (state.events || []).filter(e => day(e.draw_at) === day(state.now) && !e.canceled_at && incomplete(e))) {
        el('event').append(new Option(label(event), event.id));
      }
      if ([...el('event').options].some(o => o.value === value)) el('event').value = value;
      if (!active) {
        message('image', diagnostics.image.detail);
        message('audio', diagnostics.audio.detail);
        el('status').textContent = 'Selecione explicitamente a extração inicial e a origem antes de iniciar.';
      }
    }
    function stop(text = 'Captura parada. Os prêmios já registrados permanecem provisórios.') {
      generation++; active = opening = false;
      clearTimeout(imageTimer); clearTimeout(audioTimer);
      controller?.abort(); controller = null;
      if (audioProcessor) { audioProcessor.onaudioprocess = null; audioProcessor.disconnect(); }
      audioInput?.disconnect(); audioSink?.disconnect();
      audioContext?.close().catch(() => {});
      audioContext = audioInput = audioProcessor = audioSink = null;
      audioBuffer = []; audioSamples = 0;
      stream?.getTracks().forEach(t => t.stop()); stream = null;
      video.pause(); video.srcObject = null; video.hidden = true;
      el('start').disabled = false; el('stop').disabled = true; el('event').disabled = false;
      el('auto').disabled = false; el('source').disabled = false;
      el('image').disabled = el('audio').disabled = false;
      el('status').textContent = text;
    }
    async function target(token) {
      const fresh = await api('/api/state');
      if (!active || token !== generation) throw Error('Captura encerrada.');
      state = fresh;
      if (day(state.now) !== anchor.day) { stop('A data mudou. Selecione novamente a extração e reinicie a captura.'); throw Error('Mudança de data.'); }
      const event = anchor.auto ? chooseActive(state, anchor) : (state.events || []).find(e => e.id === anchor.id && eligible(e, state.now));
      if (!event) throw Error('Nenhuma extração vigente da modalidade selecionada; aguardando a janela de captura.');
      selectedEvent = event;
      el('target').textContent = `Destino provisório: ${label(event)}`;
      return event;
    }
    async function toBase64(blob) {
      if (!blob || !blob.size || blob.size > 8 * 1024 * 1024) throw Error('Trecho vazio ou acima de 8 MiB.');
      return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.onerror = () => reject(Error('Não foi possível ler o trecho capturado.'));
        reader.readAsDataURL(blob);
      });
    }
    function submit(kind, blob, event, token) {
      // Both engines share one serial queue. Each loop awaits its own request;
      // there can be no unbounded backlog or overlapping media requests.
      const task = queue.catch(() => {}).then(async () => {
        if (!active || token !== generation) return;
        const current = await target(token);
        if (current.id !== event.id) throw Error('A extração mudou durante o trecho; trecho antigo descartado.');
        const payload = await toBase64(blob);
        if (!active || token !== generation) return;
        controller = new AbortController();
        const timeout = setTimeout(() => controller?.abort(), 120000);
        let result;
        try {
          result = await api('/api/capture', { event_id: event.id, kind, payload, source: sessionSource }, controller.signal);
        } finally { clearTimeout(timeout); controller = null; }
        if (!active || token !== generation) return;
        const saved = result.saved || [];
        message(kind, `${saved.length} prêmio(s) provisório(s) registrado(s) às ${new Date().toLocaleTimeString()}. ${(result.warnings || []).join(' ')}`);
        el('last').textContent = `${result.engine} · ${label(event)}\n${result.text || ''}`;
      });
      queue = task.catch(() => {});
      return task;
    }
    async function imageLoop(token) {
      if (!active || token !== generation || !imageEnabled) return;
      try {
        const event = await target(token);
        if (video.readyState < 2) throw Error('Aguardando quadro da aba/janela compartilhada.');
        const [x, y, w, h] = cropRect(video.videoWidth, video.videoHeight, ['x', 'y', 'w', 'h'].map(name => Number(el(name).value)));
        const scale = Math.min(1, 1800 / w, 1200 / h);
        canvas.width = Math.max(1, Math.floor(w * scale)); canvas.height = Math.max(1, Math.floor(h * scale));
        canvas.getContext('2d').drawImage(video, x, y, w, h, 0, 0, canvas.width, canvas.height);
        const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
        await submit('image', blob, event, token);
      } catch (error) {
        if (active && token === generation) message('image', `falha recuperável: ${error.message}. Nova tentativa em 3 segundos.`);
      } finally {
        if (active && token === generation) imageTimer = setTimeout(() => imageLoop(token), 3000);
      }
    }
    function trimAudio(count) {
      let remaining = Math.min(count, audioSamples);
      audioSamples -= remaining;
      while (remaining && audioBuffer.length) {
        const first = audioBuffer[0];
        if (first.samples.length <= remaining) { remaining -= first.samples.length; audioBuffer.shift(); }
        else { first.samples = first.samples.slice(remaining); remaining = 0; }
      }
    }
    function audioEventAt(timestamp) {
      // Preserve the server's local date/offset when estimating a block's time.
      const suffix = String(state.now).slice(-6), offset = /^[+-]\d{2}:\d{2}$/.test(suffix) ? suffix : 'Z';
      const minutes = offset === 'Z' ? 0 : (Number(offset.slice(1, 3)) * 60 + Number(offset.slice(4))) * (offset[0] === '-' ? -1 : 1);
      const now = new Date(timestamp + minutes * 60000).toISOString().slice(0, 19) + offset;
      const current = { ...state, now };
      return anchor.auto ? chooseActive(current, anchor) : (current.events || []).find(e => e.id === anchor.id && eligible(e, now));
    }
    async function beginAudio(token) {
      const AudioEngine = window.AudioContext || window.webkitAudioContext;
      if (!AudioEngine) throw Error('Web Audio indisponível; use Chrome ou Edge.');
      const track = stream.getAudioTracks()[0];
      if (!track || track.readyState !== 'live') throw Error('Sem áudio compartilhado; selecione uma aba com “Compartilhar áudio”.');
      audioContext = new AudioEngine({ sampleRate: 16000 });
      await audioContext.resume();
      if (!active || token !== generation) return;
      audioBuffer = []; audioSamples = droppedSamples = 0;
      audioInput = audioContext.createMediaStreamSource(new MediaStream([track]));
      audioProcessor = audioContext.createScriptProcessor(4096, 1, 1);
      audioSink = audioContext.createGain(); audioSink.gain.value = 0;
      audioProcessor.onaudioprocess = event => {
        if (!active || token !== generation) return;
        const samples = new Float32Array(event.inputBuffer.getChannelData(0));
        audioBuffer.push({ samples, eventId: audioEventAt(Date.now())?.id || null });
        audioSamples += samples.length;
        const excess = audioSamples - audioContext.sampleRate * 30;
        if (excess > 0) {
          trimAudio(excess); droppedSamples += excess;
          message('audio', `motor atrasado; buffer máximo de 30s. ${(droppedSamples / audioContext.sampleRate).toFixed(1)}s descartados. Gravação continua.`);
        }
      };
      // The silent destination keeps processing alive, without playing captured
      // audio or stopping recording while the serial engine works.
      audioInput.connect(audioProcessor); audioProcessor.connect(audioSink); audioSink.connect(audioContext.destination);
      message('audio', 'gravando continuamente; trechos WAV de 6s com sobreposição de 2s e buffer máximo de 30s.');
      audioLoop(token);
    }
    async function audioLoop(token) {
      if (!active || token !== generation || !audioEnabled || !audioContext) return;
      try {
        const event = await target(token), rate = audioContext.sampleRate, length = Math.round(rate * 6);
        if (audioSamples >= length) {
          const samples = new Float32Array(length), ids = new Set();
          let copied = 0;
          for (const block of audioBuffer) {
            const part = block.samples.subarray(0, Math.min(block.samples.length, length - copied));
            samples.set(part, copied); copied += part.length; ids.add(block.eventId);
            if (copied >= length) break;
          }
          trimAudio(Math.round(rate * 4)); // Keep 2s overlap across word boundaries.
          if (ids.size !== 1 || !ids.has(event.id)) throw Error('Trecho atravessou uma mudança de extração; descartado para preservar o destino correto.');
          await submit('audio', pcmWav(samples, rate), event, token);
          if (active && token === generation) message('audio', `${el('audio-status').textContent.replace(/^Voz: /, '')} Buffer ${(audioSamples / rate).toFixed(1)}s; descarte acumulado ${(droppedSamples / rate).toFixed(1)}s.`);
        }
      } catch (error) {
        if (active && token === generation) message('audio', `falha recuperável: ${error.message}. Gravação e OCR continuam.`);
      } finally {
        if (active && token === generation) audioTimer = setTimeout(() => audioLoop(token), 250);
      }
    }
    async function start() {
      if (active || opening) return;
      try {
        if (!state || !diagnostics) throw Error('Aguarde o diagnóstico local.');
        const initial = (state.events || []).find(e => e.id === el('event').value);
        if (!initial || day(initial.draw_at) !== day(state.now)) throw Error('Selecione explicitamente a modalidade e extração de hoje.');
        sessionSource = el('source').value.trim();
        imageEnabled = el('image').checked && diagnostics.image.ready;
        audioEnabled = el('audio').checked && diagnostics.audio.ready;
        if (!imageEnabled && !audioEnabled) throw Error('Nenhum motor selecionado está disponível. Consulte o diagnóstico e INSTALAR_CAPTURA.bat.');
        if (!navigator.mediaDevices?.getDisplayMedia) throw Error('Compartilhamento indisponível. Use Chrome/Edge em localhost.');
        if (audioEnabled && !(window.AudioContext || window.webkitAudioContext)) { audioEnabled = false; message('audio', 'Web Audio indisponível neste navegador.'); }
        if (!imageEnabled && !audioEnabled) throw Error('Nenhum motor disponível neste navegador.');
        opening = true; const token = ++generation;
        el('start').disabled = true; el('stop').disabled = false;
        el('image').disabled = el('audio').disabled = true;
        // Call immediately in the click activation; permission is always the browser's.
        const selected = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
        if (token !== generation) { selected.getTracks().forEach(t => t.stop()); return; }
        stream = selected; video.srcObject = stream; video.hidden = false;
        if (sessionSource.length < 3) sessionSource = String(stream.getVideoTracks()[0]?.label || 'Aba compartilhada').slice(0, 90);
        if (sessionSource.length < 3) sessionSource = 'Aba compartilhada';
        anchor = { id: initial.id, game: initial.game, day: day(initial.draw_at), auto: el('auto').checked };
        el('event').disabled = el('auto').disabled = el('source').disabled = true;
        stream.getVideoTracks().forEach(track => track.addEventListener('ended', () => { if (token === generation) stop('Compartilhamento encerrado pelo navegador.'); }));
        await video.play();
        if (token !== generation) return;
        active = true; opening = false;
        el('status').textContent = 'Captura autorizada em andamento. Registros automáticos permanecem provisórios.';
        if (el('audio').checked && !diagnostics.audio.ready) message('audio', diagnostics.audio.detail);
        if (el('image').checked && !diagnostics.image.ready) message('image', diagnostics.image.detail);
        if (audioEnabled && !stream.getAudioTracks().length) {
          audioEnabled = false;
          message('audio', 'Nenhum áudio foi compartilhado. Pare e selecione uma aba com “Compartilhar áudio” ativado.');
          if (!imageEnabled) { stop('Nenhum áudio compartilhado. Reinicie escolhendo uma aba com áudio.'); return; }
        }
        if (imageEnabled) imageLoop(token);
        if (audioEnabled) {
          try { await beginAudio(token); }
          catch (error) { message('audio', `não foi possível gravar: ${error.message}. OCR continua.`); if (!imageEnabled) stop(error.message); }
        }
      } catch (error) { stop(`Não foi possível iniciar: ${error.message}`); }
    }
    el('channel').addEventListener('change',()=>{
      const option=el('channel').selectedOptions[0], link=el('channel-link');
      if(!option?.dataset.url){link.hidden=true;link.removeAttribute('href');return;}
      link.href=option.dataset.url;link.hidden=false;
      if(!active&&!opening)el('source').value=option.textContent;
    });
    el('start').addEventListener('click', start);
    el('stop').addEventListener('click', () => stop());
    el('refresh').addEventListener('click', () => refresh().catch(error => { el('status').textContent = `Falha no diagnóstico: ${error.message}`; }));
    window.addEventListener('pagehide', () => stop());
    refresh().catch(error => { el('status').textContent = `Falha ao carregar captura: ${error.message}`; });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
