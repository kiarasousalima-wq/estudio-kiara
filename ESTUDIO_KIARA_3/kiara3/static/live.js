const names={rio:'RIO',look:'LOOK',federal:'FEDERAL'};
const animals=['Avestruz','Águia','Burro','Borboleta','Cachorro','Cabra','Carneiro','Camelo','Cobra','Coelho','Cavalo','Elefante','Galo','Gato','Jacaré','Leão','Macaco','Porco','Pavão','Peru','Touro','Tigre','Urso','Veado','Vaca'];
const safe=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmtTime=iso=>new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Fortaleza',hour:'2-digit',minute:'2-digit'}).format(new Date(iso));
const fmtDate=iso=>new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Fortaleza',weekday:'long',day:'2-digit',month:'2-digit',year:'numeric'}).format(new Date(iso));
const fmtClock=iso=>new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Fortaleza',hour:'2-digit',minute:'2-digit',second:'2-digit'}).format(new Date(iso));
function animal(number){let end=Number(number.slice(-2));let group=end===0?25:Math.floor((end-1)/4)+1;return {group,name:animals[group-1]}}
function selectedEvent(events,game){return events.filter(e=>e.game===game).sort((a,b)=>new Date(b.draw_at)-new Date(a.draw_at))[0]||null}
function upcoming(state,game){return state.events.filter(e=>e.game===game&&!e.canceled_at&&new Date(e.draw_at)>new Date(state.now)).sort((a,b)=>new Date(a.draw_at)-new Date(b.draw_at))[0]||null}
function row(number,position,status='',previous=''){
 let empty=!number,info=empty?null:animal(number);
 let label=status==='corrigido'?'CORRIGIDO':status==='provisorio'?'PROVISÓRIO':status==='confirmado'?'CONFIRMADO':status==='sem_registro'?'SEM REGISTRO':'AGUARDANDO';
 return `<div class="studio-row ${empty?'is-empty':''} ${status?'is-'+status:''}"><div class="studio-row-position">${position}º</div><div class="studio-row-number">${empty?'—':safe(number)}</div><div class="studio-row-info"><strong>${info?`${String(info.group).padStart(2,'0')} ${safe(info.name.toUpperCase())}`:safe(label)}</strong><small>${safe(label)}${previous?' · era '+safe(previous):''}</small></div></div>`;
}
function column(game,event,next){
 let count=game==='federal'?5:7;
 let slot=event||next;
 let status=event?.display||'aguardando';
 let label=status==='resultado'?'RESULTADO CONFERIDO':status==='provisorio'?'ANÚNCIO PROVISÓRIO':status==='conflito'?'FONTES EM CONFLITO':status==='cancelado'?'EXTRAÇÃO CANCELADA':status==='atrasado'?'RESULTADO ATRASADO':status==='publicacao_desligada'?'PUBLICAÇÃO DESLIGADA':'AGUARDANDO RESULTADO';
 let rows=[];
 for(let i=0;i<count;i++){
  let confirmed=status==='resultado'?event.verification.prizes[i]:null;
  let provisional=['resultado','provisorio'].includes(status)?event?.provisional?.[i]?.value:null;
  let correction=event?.provisional_corrections?.find(c=>c.position===i+1);
  let value=confirmed||provisional;
  let kind=confirmed?(correction?'corrigido':'confirmado'):provisional?'provisorio':event?.historical?'sem_registro':'';
  rows.push(row(value,i+1,kind,correction?.before||''));
 }
 let dateLabel=event?.historical?` · ${new Date(event.draw_at).toLocaleDateString('pt-BR',{timeZone:'America/Fortaleza'})}`:'';
 return `<section class="studio-column ${game==='federal'?'is-federal':''}" aria-label="Resultado ${names[game]}"><div class="studio-column-head"><span class="studio-column-symbol">${game==='rio'?'✝':game==='look'?'✦':'✳'}</span><div class="studio-game-label"><strong>${names[game]}</strong><span>${slot?safe(slot.label):'SEM EXTRAÇÃO'}</span></div><div class="studio-draw-pill">${slot?safe(fmtTime(slot.draw_at)):'—'}</div></div><div class="studio-column-status ${status==='conflito'?'danger':''}">${event?.historical?'RESULTADO ANTERIOR':safe(label)}${slot?' · '+safe(slot.label):''}${dateLabel}</div><div class="studio-rows">${rows.join('')}</div></section>`;
}
function rankingPanel(game,ranking,count=5){
 let valid=ranking&&['externo','historico_local'].includes(ranking.status)&&Array.isArray(ranking.items)&&ranking.items.length>=count;
 let scope=ranking?.status==='externo'?'EXTERNO · 1º PRÊMIO · DIAS':ranking?.status==='historico_local'?'HISTÓRICO LOCAL · EXTRAÇÕES':'DADOS INDISPONÍVEIS';
 let rows=valid?ranking.items.slice(0,count).map((item,i)=>`<div class="studio-ranking-row"><span class="studio-rank">${i+1}º</span><span class="studio-animal">${String(item.group).padStart(2,'0')} ${safe(item.name.toUpperCase())}</span><b>${ranking.status==='externo'?`${item.days} d`:`${item.at_least?'≥':''}${item.draws} ext.`}</b></div>`).join(''):`<div class="studio-ranking-empty"><strong>Aguardando histórico</strong><span>Os atrasados aparecerão quando a fonte estiver disponível.</span></div>`;
 return `<aside class="studio-ranking"><div class="studio-ranking-title"><span>TOP ${count}</span><strong>MAIS ATRASADOS</strong><small>◷</small></div><div class="studio-ranking-game">${safe(names[game]||'RIO')} · ${safe(scope)}</div><div class="studio-ranking-rows">${rows}</div><div class="studio-ranking-foot">Estatística histórica · não é previsão</div></aside>`;
}
function pastEvent(state,game){
 const all=(state.historical_results||[]).filter(e=>e.game===game);
 if(!all.length)return null;
 const awaiting=state.presentation.events.some(e=>e.game===game&&!['resultado','provisorio'].includes(e.display));
 if(awaiting||all.length===1)return all[0];
 const tick=Math.floor(new Date(state.now).getTime()/15000);
 return tick%2===0?all[0]:all[1+Math.floor(tick/2)%(all.length-1)];
}
// Preserve one-minute rotation; use the Federal pair only in its composition.
function rankingGame(state,games=[]){return (games.includes('federal')?['look','federal']:['rio','look'])[Math.floor(new Date(state.now).getTime()/60000)%2]}
function dayKey(at){return new Intl.DateTimeFormat('en-CA',{timeZone:'America/Fortaleza',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(at))}
function firstPrize(state){
 const items=(state.historical_results||[]).filter(e=>dayKey(e.draw_at)===dayKey(state.now)&&e.verification?.prizes?.[0]).sort((a,b)=>new Date(b.draw_at)-new Date(a.draw_at));
 return items.length?items[Math.floor(new Date(state.now).getTime()/10000)%items.length]:null;
}
function latestWaitingResult(state){
 if(state.hold||state.publishing!==true||state.screen_mode!=='auto')return null;
 const now=new Date(state.now).getTime();
 return (state.historical_results||[]).filter(e=>{
  const number=e.verification?.prizes?.[0],length=e.game==='federal'?6:4;
  return Object.hasOwn(names,e.game)&&!e.canceled_at&&new Date(e.draw_at).getTime()<=now&&
   e.verification?.status?.startsWith('confirmado')&&['publicado','republicado','corrigido','encerrado'].includes(e.publication?.action)&&
   typeof number==='string'&&number.length===length&&/^\d+$/.test(number);
 }).sort((a,b)=>new Date(b.draw_at)-new Date(a.draw_at))[0]||null;
}
function waitingHistoryCard(e){
 const number=e.verification.prizes[0],info=animal(number),slug=info.name.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 return `<div class="studio-last-confirmed"><div><strong>ÚLTIMO RESULTADO CONFIRMADO · 1º PRÊMIO</strong><span>${safe(names[e.game])} · ${safe(e.label)} · ${safe(fmtTime(e.draw_at))} · ${safe(new Date(e.draw_at).toLocaleDateString('pt-BR',{timeZone:'America/Fortaleza'}))}</span><b>${safe(number)}</b><span>GRUPO ${String(info.group).padStart(2,'0')} · ${safe(info.name.toUpperCase())}</span></div><img src="/static/assets/${safe(slug)}.png" alt="${safe(info.name)}"></div>`;
}
function firstPrizeStrip(state){
 const e=firstPrize(state);
 if(!e)return '<div class="studio-first-strip"><strong>1º PRÊMIO DO DIA</strong><span>Aguardando resultado publicado de hoje</span></div>';
 const n=e.verification.prizes[0],a=animal(n);
 return `<div class="studio-first-strip"><strong>1º PRÊMIO DO DIA</strong><span>${safe(names[e.game])} · ${safe(e.label)} · ${safe(fmtTime(e.draw_at))}</span><b>${safe(n)}</b><span>${safe(a.name.toUpperCase())} · GRUPO ${String(a.group).padStart(2,'0')}</span></div>`;
}
let bingoSeen=new Set(),bingoInitialized=false,bingoAudio=null;
function updateBingoSound(state){
 if(state.hold||state.presentation?.phase==='emergencia'){bingoAudio?.pause();return;}
 const keys=new Set((state.palpites||[]).filter(b=>b.bingo).map(b=>b.event_id+':'+b.revision));
 if(bingoInitialized&&globalThis.KIARA_AUDIO_SETTINGS?.effects!==false&&!state.hold&&(state.screen_mode==='results'||state.screen_mode==='auto'&&state.presentation.phase==='resultados')&&[...keys].some(k=>!bingoSeen.has(k))){bingoAudio?.pause();const audio=bingoAudio=new Audio('/static/media/bingo.wav');audio.volume=globalThis.KIARA_AUDIO_SETTINGS?.volume??.45;audio.play().catch(()=>{});}
 for(const key of keys)bingoSeen.add(key);bingoInitialized=true;
}
function predictionStrip(state){
 const batches=(state.palpites||[]).filter(b=>b.visible);
 if(!batches.length)return null;
 const b=batches[Math.floor(new Date(state.now).getTime()/10000)%batches.length];
 const hits=b.items.filter(i=>i.bingo),items=hits.length?hits:b.items;
 const item=items[Math.floor(new Date(state.now).getTime()/10000)%items.length];
 if(!item)return null;
 return `<div class="studio-first-strip studio-prediction-strip ${hits.length?'studio-bingo-strip':''}"><strong>${hits.length?'BINGO DA KIARA':'MEUS PALPITES'}</strong><span>${safe(names[b.game])} · ${safe(b.label)} · ${safe(fmtTime(b.draw_at))} · ${safe(new Date(b.draw_at).toLocaleDateString('pt-BR'))}</span><b>${safe(item.value)}</b><span>${safe(item.kind.toUpperCase())} · ${safe(item.status)}</span></div>`;
}
function closing(state,content){
 if(content.querySelector('video'))return;
 content.innerHTML='<div class="studio-waiting studio-closed"><video class="studio-closing-video" muted autoplay playsinline loop controls aria-label="Vinheta de encerramento com áudio"><source src="/static/media/encerramento.webm" type="video/webm"><source src="/static/media/encerramento.mp4" type="video/mp4"></video></div>';
 const video=content.querySelector('video');globalThis.KIARA_SYNC_AUDIO?.();if(video)video.play().catch(()=>{video.controls=true});
}
function render(state){
 updateBingoSound(state);
 const presented=state.presentation,air=state.on_air||{},content=document.getElementById('live-content');
 document.getElementById('studio-title-band').textContent=presented.phase==='emergencia'?'PAUSA DE SEGURANÇA':state.screen_mode==='waiting'?'TRANSMISSÃO EM INSTANTES':'RESULTADOS DAS LOTERIAS';
 document.getElementById('live-date').textContent=fmtDate(state.now).toUpperCase();
 document.getElementById('clock').textContent=fmtClock(state.now);
 const badge=document.getElementById('live-status'),footer=document.getElementById('footer-detail');
 if(presented.phase==='emergencia'){
  badge.textContent='PAUSA DE SEGURANÇA';footer.textContent='Operação em pausa';
  content.innerHTML='<div class="studio-emergency"><div>✦</div><h1>Voltamos em instantes</h1><p>A transmissão foi pausada pela equipe da Kiara.</p></div>';globalThis.KIARA_SYNC_AUDIO?.();return;
 }
 if(state.screen_mode==='closed'){
  badge.textContent='TRANSMISSÃO ENCERRADA';footer.textContent='Obrigada por participar!';
  document.getElementById('studio-title-band').textContent='ATÉ A PRÓXIMA LIVE';
  closing(state,content);return;
 }
 if(state.screen_mode==='waiting'||(state.screen_mode==='auto'&&presented.phase==='espera')){
  document.getElementById('studio-title-band').textContent='AGUARDANDO RESULTADOS';
  // presentation.next excludes draws already in the ten-minute opening
  // window; the explicit waiting screen still counts down to those draws.
  let next=(state.events||[]).filter(e=>!e.canceled_at&&new Date(e.draw_at)>new Date(state.now)).sort((a,b)=>new Date(a.draw_at)-new Date(b.draw_at))[0]||presented.next;
  let seconds=next?Math.max(0,Math.ceil((new Date(next.draw_at)-new Date(state.now))/1000)):null;
  let countdown=seconds==null?'':`<strong class="studio-wait-clock">${String(Math.floor(seconds/3600)).padStart(2,'0')}:${String(Math.floor(seconds%3600/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}</strong>`;
  badge.textContent='TELA DE ESPERA';
  const last=latestWaitingResult(state);
  content.innerHTML=`<div class="studio-waiting">${last?waitingHistoryCard(last):'<span class="studio-wait-icon">✦</span><h1>LIVE EM INSTANTES</h1>'}<p>${next?`Próxima extração · ${safe(names[next.game])} · ${safe(next.label)} · ${safe(fmtTime(next.draw_at))}`:'Aguardando a próxima extração programada'}</p>${countdown}</div>`;
  footer.textContent=next?'Horário previsto · fuso de Fortaleza':'Aguardando programação da próxima extração';
  return;
 }
 const activeFederal=presented.events.some(e=>e.game==='federal');
 let rio=selectedEvent(presented.events,'rio'),look=selectedEvent(presented.events,'look'),federal=selectedEvent(presented.events,'federal');
 if(state.screen_mode==='results'){
  if(rio?.display!=='provisorio')rio=pastEvent(state,'rio')||rio;
  if(look?.display!=='provisorio')look=pastEvent(state,'look')||look;
  if(federal?.display!=='provisorio')federal=pastEvent(state,'federal')||federal;
 }
 let games;
 if(state.focus_game==='rio')games=['rio'];
 else if(state.focus_game==='look')games=['look'];
 else if(state.focus_game==='federal'||activeFederal)games=['federal','look'];
 else if(state.screen_mode==='results')games=['rio','look'];
 else games=[...new Set(presented.events.map(e=>e.game))].filter(g=>g!=='federal');
 if(!games.length)games=['rio','look'];
 const events={rio,look,federal},rankGame=rankingGame(state,games),rankCount=games.includes('federal')?3:5;
 const external=state.external_rankings?.[rankGame],local=state.top5?.[rankGame];
 const ranking=external?.status==='externo'?external:local?.status==='historico_local'?local:external;
 badge.textContent=`${games.map(g=>names[g]).join(' + ')} · ${state.focus_game==='auto'?'AUTO':'MANUAL'}`;
 content.innerHTML=`<div class="studio-results-with-strip"><div class="studio-results ${games.length===1?'individual-layout':''}">${games.map(g=>column(g,events[g],upcoming(state,g))).join('')}${rankingPanel(rankGame,ranking,rankCount)}</div>${predictionStrip(state)&&Math.floor(new Date(state.now).getTime()/10000)%2?predictionStrip(state):firstPrizeStrip(state)}</div>`;
 footer.textContent=`Datas e extrações indicadas · TOP ${rankCount} ${rankCount===3?'Look/Federal':'Rio/Look'} a cada 60 s · 1ºs prêmios de hoje a cada 10 s`;
}
// Keep one request in flight: a delayed old response must never repaint a
// previously observed emergency or replace a newer state. Bound stalled reads.
let updatePending=false;
async function update(){
 if(updatePending)return;
 updatePending=true;
 const controller=new AbortController();
 const timeout=setTimeout(()=>controller.abort(),5000);
 try{
  const response=await fetch('/api/state',{cache:'no-store',signal:controller.signal});
  if(!response.ok)throw Error();
  const state=await response.json();
  if(controller.signal.aborted)throw Error('Consulta expirada');
  render(state);
 }catch{
  bingoAudio?.pause();
  document.getElementById('live-status').textContent='SEM CONEXÃO';
  document.getElementById('footer-detail').textContent='Consulta indisponível · nova tentativa automática';
  document.getElementById('live-content').innerHTML='<div class="studio-emergency"><h1>Conexão indisponível</h1><p>Verifique o servidor do Palpites Hoje da Kiara.</p></div>';
  globalThis.KIARA_SYNC_AUDIO?.();
 }finally{clearTimeout(timeout);updatePending=false;}
}
update();setInterval(update,1000);
