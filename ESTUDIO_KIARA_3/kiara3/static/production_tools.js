/* Production editor and local music. Preview messages never change saved settings. */
(() => {
 'use strict';
 const defaults={layout:{theme:'neon',fontScale:1,glow:1,mascot:{visible:true,x:0,y:0},ranking:{visible:true},ticker:{visible:true}},audio:{enabled:false,track:'',volume:.25,loop:true,effects:true,effectsVolume:.45}};
 const clone=value=>JSON.parse(JSON.stringify(value));
 const live=Boolean(document.querySelector('.studio-stage'));
 const preview=new URLSearchParams(location.search).has('preview');
 let draft=clone(defaults), applied=clone(defaults), library=[], player=null, draftPreview=false;
 let trackPlaying='', audioBlocked=false, musicFinished=false, editor=null, previewFrame=null, hasLoaded=false;
 const status=message=>{const node=document.getElementById('production-status');if(node)node.textContent=message;};
 async function api(path,data){
  const options=data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-Kiara-Token':window.KIARA_TOKEN},body:JSON.stringify(data)};
  const response=await fetch(path,{...options,cache:'no-store'}), result=await response.json();
  if(!response.ok)throw Error(result.error||'Falha na central de produção');
  return result;
 }
 const css=document.createElement('style');
 css.textContent=`
 .studio-stage[data-production-theme="glass"]{background:radial-gradient(ellipse at 70% 0,#fff8fc,transparent 60%),linear-gradient(135deg,#e7bfff,#ffdaf1 70%,#f8b5df);color:#701c59}
 .studio-stage[data-production-theme="glass"] .studio-column,.studio-stage[data-production-theme="glass"] .studio-ranking{background:#fff6fce6;color:#701c59;backdrop-filter:blur(12px);border-color:#e8a2d6;box-shadow:inset 0 0 0 2px #fff,0 8px 22px #ad548d35}
 .studio-stage[data-production-theme="glass"] .studio-column-head{background:linear-gradient(135deg,#ffeaf8,#efd5ff);border-color:#d796c9;color:#8c1764;box-shadow:inset 0 0 18px #fff9,0 3px 8px #c172aa33}
 .studio-stage[data-production-theme="glass"] .studio-column-head strong,.studio-stage[data-production-theme="glass"] .studio-ranking-title{text-shadow:0 1px #fff}
 .studio-stage[data-production-theme="glass"] .studio-column-symbol,.studio-stage[data-production-theme="glass"] .studio-column-status,.studio-stage[data-production-theme="glass"] .studio-row-info small,.studio-stage[data-production-theme="glass"] .studio-ranking-foot{color:#8c296d}
 .studio-stage[data-production-theme="glass"] .studio-row,.studio-stage[data-production-theme="glass"] .studio-ranking-row,.studio-stage[data-production-theme="glass"] .studio-ranking-empty{background:linear-gradient(115deg,#fff,#fbe1f3);border-color:#dda5d1;box-shadow:inset 0 0 7px #fff;color:#701c59}
 .studio-stage[data-production-theme="glass"] .studio-ranking-title span,.studio-stage[data-production-theme="glass"] .studio-ranking-title small,.studio-stage[data-production-theme="glass"] .studio-ranking-row .studio-rank,.studio-stage[data-production-theme="glass"] .studio-ranking-row b,.studio-stage[data-production-theme="glass"] .studio-ranking-empty strong{color:#a41c74}
 .studio-stage[data-production-theme="glass"] .studio-footer,.studio-stage[data-production-theme="glass"] .studio-footer #live-status{color:#7b1d62;text-shadow:0 1px #fff}
 .studio-stage[data-production-theme="glass"] .studio-waiting,.studio-stage[data-production-theme="glass"] .studio-emergency{background:linear-gradient(150deg,#fff4fcdd,#f2d8ffdd);border-color:#d99bca;box-shadow:0 5px 22px #ad548d35;color:#701c59}
 .studio-stage[data-production-theme="glass"] .studio-waiting h1,.studio-stage[data-production-theme="glass"] .studio-emergency h1{color:#a41c74;text-shadow:0 2px #fff}
 .studio-stage.production-hide-mascot .studio-mascot,.studio-stage.production-hide-ranking .studio-ranking,.studio-stage.production-hide-ticker .studio-first-strip{display:none!important}
 .studio-stage.production-layout .studio-mascot{translate:var(--production-mascot-x) var(--production-mascot-y);filter:drop-shadow(0 0 calc(17px * var(--production-glow)) #ff9ed8) drop-shadow(10px 5px 5px #480022)}
 .studio-stage.production-layout .studio-row-number{font-size:calc(2.38vw * var(--production-font))}
 .studio-stage.production-layout .studio-results.federal-layout .studio-row-number{font-size:calc(3.25vw * var(--production-font))}
 #production-panel .production-grid{display:grid;grid-template-columns:minmax(240px,1fr) minmax(280px,1fr);gap:20px}
 #production-panel .production-fields{display:grid;gap:14px}
 #production-panel label{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:.86rem}
 #production-panel label>span:first-child{min-width:130px}#production-panel input[type=range]{flex:1;min-width:90px}#production-panel input[type=checkbox]{width:auto}
 #production-panel select{max-width:100%}#production-panel .production-actions{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0}
 #production-panel .production-preview{width:100%;aspect-ratio:16/9;border:1px solid var(--line,#888);background:#291028;border-radius:12px;overflow:hidden;position:relative}
 #production-panel .production-preview iframe{width:1920px;height:1080px;border:0;transform:scale(var(--production-preview-scale,.3));transform-origin:top left;position:absolute;inset:0}
 #production-panel .production-drag-handle{position:absolute;z-index:2;left:0;top:5.4%;width:22.3%;height:92.8%;padding:0;border:1px dashed #b5368880;border-radius:8px;background:transparent;cursor:grab;touch-action:none;user-select:none;box-shadow:none;overflow:hidden}
 #production-panel .production-drag-handle:active{cursor:grabbing;border-color:#a41c74;background:#f9b0e010}#production-panel .production-drag-handle span{position:absolute;top:3px;left:3px;font-size:10px;background:#fff0facc;color:#8c1764;border-radius:4px;padding:2px 4px;white-space:nowrap}
 #production-panel .production-audio{margin-top:22px;border-top:1px solid var(--line,#aaa);padding-top:18px}#production-panel #production-status{min-height:1.4em;font-size:.85rem}
 .production-unlock{position:fixed;bottom:12px;left:12px;z-index:1000;background:#271132;color:#fff;border:1px solid #ffd07a;border-radius:8px;padding:10px;cursor:pointer}
 @media(max-width:800px){#production-panel .production-grid{grid-template-columns:1fr}}
 `;
 document.head.append(css);
 function applyLayout(layout){
  const stage=document.querySelector('.studio-stage');if(!stage)return;
  stage.dataset.productionTheme=layout.theme==='glass'?'glass':'neon';
  stage.classList.add('production-layout');
  for(const part of ['mascot','ranking','ticker'])stage.classList.toggle('production-hide-'+part,layout[part]?.visible===false);
  const num=(value,fallback,min,max)=>Number.isFinite(Number(value))?Math.max(min,Math.min(max,Number(value))):fallback;
  stage.style.setProperty('--production-font',num(layout.fontScale,1,.8,1.3));
  stage.style.setProperty('--production-glow',num(layout.glow,1,0,1));
  stage.style.setProperty('--production-mascot-x',num(layout.mascot?.x,0,-20,80)+'vw');
  stage.style.setProperty('--production-mascot-y',num(layout.mascot?.y,0,-30,30)+'vh');
 }
 const ownerId=(window.crypto?.randomUUID?.()||Math.random().toString(36).slice(2));
 const leaseKey='kiara-live-audio-owner';
 let audioOwner=false;
 let managedMedia=new Set();
 function claimAudio(){
  if(preview)return false;
  try{
   const current=JSON.parse(localStorage.getItem(leaseKey)||'null');
   if(current&&current.id!==ownerId&&Date.now()-current.at<7000)return false;
   localStorage.setItem(leaseKey,JSON.stringify({id:ownerId,at:Date.now()}));
   return JSON.parse(localStorage.getItem(leaseKey)||'null')?.id===ownerId;
  }catch{return true;}
 }
 function audioElement(){if(!player){player=new Audio();player.preload='none';player.addEventListener('ended',()=>{musicFinished=true;});player.addEventListener('error',()=>{if(!live)status('O navegador não conseguiu decodificar esta música. Importe outro arquivo.');});}return player;}
 function unlockButton(){
  let button=document.getElementById('production-unlock');
  if(button||!live||preview||document.querySelector('.studio-emergency'))return;
  button=document.createElement('button');button.id='production-unlock';button.className='production-unlock';button.textContent='Ativar áudio da live';
  button.addEventListener('click',async()=>{if(document.querySelector('.studio-emergency'))return;try{await audioElement().play();audioBlocked=false;button.remove();}catch{button.textContent='Áudio bloqueado: permita reprodução no navegador';}});
  document.body.append(button);
 }
 function syncAudio(audio=applied.audio){
  audioOwner=claimAudio();
  const emergency=Boolean(document.querySelector('.studio-emergency'));
  window.KIARA_AUDIO_SETTINGS={effects:hasLoaded&&!preview&&audioOwner&&!emergency&&audio.effects,volume:audio.effectsVolume,preview};
  const active=hasLoaded&&audio.enabled&&audioOwner&&!preview&&!emergency&&!document.querySelector('.studio-closing-video');
  // Stop music before video sound or an emergency screen is synchronized by the renderer.
  if(!active&&player)player.pause();
  const currentMedia=new Set(document.querySelectorAll('video,audio'));
  for(const media of managedMedia)if(!currentMedia.has(media)){media.muted=true;media.pause?.();}
  for(const media of currentMedia){const muted=preview||!audioOwner||emergency;media.defaultMuted=muted;media.muted=muted;}
  managedMedia=currentMedia;
  if(!active||!/^([a-f0-9]{32})\.(mp3|wav|ogg)$/.test(audio.track||'')){
   if(player)player.pause();audioBlocked=false;if(!audio.enabled)musicFinished=false;document.getElementById('production-unlock')?.remove();return {owner:audioOwner,preview};
  }
  const element=audioElement();element.volume=audio.volume;element.loop=audio.loop;
  if(trackPlaying!==audio.track){element.src='/media/music/'+audio.track;trackPlaying=audio.track;audioBlocked=false;musicFinished=false;}
  if(element.paused&&!audioBlocked&&(!musicFinished||audio.loop))element.play().catch(()=>{if(document.querySelector('.studio-emergency'))return;audioBlocked=true;unlockButton();});
  return {owner:audioOwner,preview};
 }
 if(live){
  // Effects are muted until the first settings read, including in OBS preview iframes.
  window.KIARA_AUDIO_SETTINGS={effects:false,volume:0,preview};
  window.KIARA_SYNC_AUDIO=()=>syncAudio();
  window.KIARA_SYNC_AUDIO();
  // Child-list observation avoids feedback from the muted attributes we control.
  if(typeof MutationObserver!=='undefined')new MutationObserver(window.KIARA_SYNC_AUDIO).observe(document.body,{childList:true,subtree:true});
  window.addEventListener('storage',event=>{if(event.key===leaseKey||event.key===null)window.KIARA_SYNC_AUDIO();});
  window.addEventListener('message',event=>{
   if(!preview||event.origin!==location.origin||event.source!==window.parent||event.data?.type!=='kiara-production-preview')return;
   if(event.data.layout&&typeof event.data.layout==='object'){draftPreview=true;applyLayout(event.data.layout);}
  });
  let refreshing=false;
  async function refresh(){if(refreshing)return;refreshing=true;try{applied=await api('/api/production');hasLoaded=true;if(!draftPreview)applyLayout(applied.layout);syncAudio(applied.audio);}catch{if(player)player.pause();window.KIARA_AUDIO_SETTINGS={effects:false,volume:0,preview};}finally{refreshing=false;}}
  refresh();setInterval(refresh,3000);
  window.addEventListener('beforeunload',()=>{if(player)player.pause();try{if(JSON.parse(localStorage.getItem(leaseKey)||'null')?.id===ownerId)localStorage.removeItem(leaseKey);}catch{}});
  return;
 }
 editor=document.getElementById('production-panel');if(!editor)return;
 editor.innerHTML=`<h2>Visual e áudio</h2><p class="muted">Ajuste a composição e confira a prévia silenciosa. Somente “Aplicar à live” altera a transmissão.</p>
 <div class="production-grid"><div class="production-fields">
 <label><span>Tema</span><select data-production="layout.theme"><option value="neon">Neon Kiara</option><option value="glass">Vidro lilás claro</option></select></label>
 <label><span>Tamanho dos números</span><input type="range" min="0.8" max="1.3" step="0.05" data-production="layout.fontScale"><output></output></label>
 <label><span>Brilho da mascote</span><input type="range" min="0" max="1" step="0.05" data-production="layout.glow"><output></output></label>
 <label><input type="checkbox" data-production="layout.mascot.visible"> Mostrar Kiara</label>
 <label><span>Kiara · horizontal</span><input type="range" min="-20" max="80" step="1" data-production="layout.mascot.x"><output></output></label>
 <label><span>Kiara · vertical</span><input type="range" min="-30" max="30" step="1" data-production="layout.mascot.y"><output></output></label>
 <label><input type="checkbox" data-production="layout.ranking.visible"> Mostrar ranking</label>
 <label><input type="checkbox" data-production="layout.ticker.visible"> Mostrar faixa inferior</label>
 </div><div><div class="production-preview"><iframe id="production-preview-frame" title="Prévia silenciosa do estúdio" src="/live?preview=1" allow="autoplay"></iframe><button type="button" class="production-drag-handle" id="production-drag-mascot" aria-label="Arrastar Kiara na prévia"><span>✥ Arraste Kiara</span></button></div><p class="muted">Prévia em 1920 × 1080, sem áudio. Arraste a Kiara ou use os controles de posição.</p></div></div>
 <div class="production-audio"><h3>Biblioteca de músicas</h3><p class="muted">MP3, WAV ou OGG, até 20 MiB por arquivo. A escuta abaixo toca somente neste painel.</p>
 <div class="production-fields"><label><span>Importar música</span><input id="production-upload" type="file" accept=".mp3,.wav,.ogg,audio/mpeg,audio/wav,audio/ogg"></label>
 <label><span>Música selecionada</span><select id="production-tracks" data-production="audio.track"><option value="">Nenhuma música importada</option></select></label>
 <label><input type="checkbox" data-production="audio.enabled"> Tocar música na live</label>
 <label><input type="checkbox" data-production="audio.loop"> Repetir música</label>
 <label><span>Volume da música</span><input type="range" min="0" max="1" step="0.05" data-production="audio.volume"><output></output></label>
 <label><input type="checkbox" data-production="audio.effects"> Efeito de bingo</label>
 <label><span>Volume dos efeitos</span><input type="range" min="0" max="1" step="0.05" data-production="audio.effectsVolume"><output></output></label>
 </div><div class="production-actions"><button type="button" class="button secondary" id="production-audition">Ouvir neste painel</button><button type="button" class="button secondary" id="production-stop">Pausar escuta</button></div>
 <p class="muted">Uma aba da live assume o áudio por vez. No OBS, habilite o áudio da fonte Navegador. Alguns navegadores exigem um clique em “Ativar áudio da live”.</p></div>
 <div class="production-actions"><button type="button" class="button secondary" id="production-preview">Ver prévia</button><button type="button" class="button" id="production-apply">Aplicar à live</button><button type="button" class="button secondary" id="production-reset">Restaurar padrão na prévia</button></div><p id="production-status" role="status">Carregando configurações…</p>`;
 previewFrame=document.getElementById('production-preview-frame');
 const dragHandle=document.getElementById('production-drag-mascot');
 function sendPreview(){
  dragHandle.style.left=(-2.3+draft.layout.mascot.x)+'%';dragHandle.style.top=(5.4+draft.layout.mascot.y)+'%';dragHandle.hidden=!draft.layout.mascot.visible;
  previewFrame.contentWindow?.postMessage({type:'kiara-production-preview',layout:draft.layout},location.origin);
 }
 let dragging=null;
 dragHandle.addEventListener('pointerdown',event=>{event.preventDefault();dragging={id:event.pointerId,x:event.clientX,y:event.clientY,originX:draft.layout.mascot.x,originY:draft.layout.mascot.y};dragHandle.setPointerCapture(event.pointerId);});
 dragHandle.addEventListener('pointermove',event=>{
  if(!dragging||dragging.id!==event.pointerId)return;
  const bounds=previewFrame.parentElement.getBoundingClientRect();if(!bounds.width||!bounds.height)return;
  draft.layout.mascot.x=Math.max(-20,Math.min(80,Math.round((dragging.originX+(event.clientX-dragging.x)/bounds.width*100)*10)/10));
  draft.layout.mascot.y=Math.max(-30,Math.min(30,Math.round((dragging.originY+(event.clientY-dragging.y)/bounds.height*100)*10)/10));
  renderFields();sendPreview();
 });
 for(const name of ['pointerup','pointercancel'])dragHandle.addEventListener(name,()=>{if(dragging){dragging=null;status('Kiara reposicionada na prévia. Clique em Aplicar à live para guardar.');}});
 function resizePreview(){const holder=previewFrame.parentElement;holder.style.setProperty('--production-preview-scale',holder.clientWidth/1920);}
 if(window.ResizeObserver)new ResizeObserver(resizePreview).observe(previewFrame.parentElement);else window.addEventListener('resize',resizePreview);
 previewFrame.addEventListener('load',()=>{resizePreview();if(hasLoaded)sendPreview();});
 function pathValue(path){return path.split('.').reduce((value,key)=>value[key],draft);}
 function renderFields(){
  for(const input of editor.querySelectorAll('[data-production]')){const value=pathValue(input.dataset.production);if(input.type==='checkbox')input.checked=value;else input.value=value;const out=input.parentElement.querySelector('output');if(out)out.textContent=input.type==='range'&&Number(input.max)<=1.3&&Number(input.min)>=0?Math.round(Number(value)*100)+'%':String(value);}
 }
 function renderLibrary(){
  const select=document.getElementById('production-tracks');select.replaceChildren(new Option('Selecione uma música',''));
  for(const item of library)select.add(new Option(item.name,item.id));
  select.value=draft.audio.track;
 }
 editor.addEventListener('input',event=>{
  const input=event.target;if(!input.dataset.production)return;
  const keys=input.dataset.production.split('.'),last=keys.pop();let value=draft;for(const key of keys)value=value[key];
  value[last]=input.type==='checkbox'?input.checked:input.type==='range'?Number(input.value):input.value;
  if(input.dataset.production==='audio.volume'&&player)player.volume=draft.audio.volume;
  if(input.dataset.production==='audio.loop'&&player)player.loop=draft.audio.loop;
  renderFields();sendPreview();status('Alterações na prévia. Clique em Aplicar à live para guardar.');
 });
 document.getElementById('production-preview').addEventListener('click',()=>{sendPreview();status('Prévia atualizada. A live continua com a última configuração aplicada.');});
 document.getElementById('production-reset').addEventListener('click',()=>{draft=clone(defaults);renderLibrary();renderFields();sendPreview();status('Padrão restaurado na prévia. Clique em Aplicar à live para guardar.');});
 document.getElementById('production-apply').addEventListener('click',async event=>{
  const button=event.currentTarget;button.disabled=true;try{applied=await api('/api/production',draft);draft=clone(applied);renderFields();sendPreview();status('Configuração guardada e aplicada à live.');}catch(error){status(error.message);}finally{button.disabled=false;}
 });
 document.getElementById('production-audition').addEventListener('click',async()=>{
  if(!draft.audio.track)return status('Importe e selecione uma música para ouvir.');
  const audio=audioElement();if(trackPlaying!==draft.audio.track){audio.src='/media/music/'+draft.audio.track;trackPlaying=draft.audio.track;}audio.volume=draft.audio.volume;audio.loop=draft.audio.loop;
  try{await audio.play();status('Escuta tocando somente neste painel.');}catch{status('Não foi possível tocar o arquivo. Confira se o navegador aceita este áudio.');}
 });
 document.getElementById('production-stop').addEventListener('click',()=>{if(player)player.pause();status('Escuta pausada.');});
 document.getElementById('production-upload').addEventListener('change',async event=>{
  const input=event.target,file=input.files[0];if(!file)return;
  if(file.size>20*1024*1024||file.size===0){input.value='';return status('Escolha um áudio de até 20 MiB, sem estar vazio.');}
  input.disabled=true;status('Importando música…');
  try{const payload=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Não foi possível ler a música.'));reader.readAsDataURL(file);});
   const item=await api('/api/music',{name:file.name,payload});library=(await api('/api/music')).items;draft.audio.track=item.id;renderLibrary();renderFields();status('Música importada. Use Ouvir neste painel ou Aplicar à live.');
  }catch(error){status(error.message);}finally{input.disabled=false;input.value='';}
 });
 (async()=>{try{const [settings,music]=await Promise.all([api('/api/production'),api('/api/music')]);applied=settings;draft=clone(applied);library=music.items;hasLoaded=true;renderLibrary();renderFields();sendPreview();resizePreview();status('Pronto. As alterações ficam na prévia até aplicar.');}catch(error){status(error.message);}})();
 window.addEventListener('beforeunload',()=>{if(player)player.pause();});
})();
