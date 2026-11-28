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
  let confirmed=status==='resultado'&&i<5?event.verification.prizes[i]:null;
  let provisional=['resultado','provisorio'].includes(status)?event?.provisional?.[i]?.value:null;
  let correction=event?.provisional_corrections?.find(c=>c.position===i+1);
  let value=confirmed||provisional;
  let kind=confirmed?(correction?'corrigido':'confirmado'):provisional?'provisorio':event?.historical?'sem_registro':'';
  rows.push(row(value,i+1,kind,correction?.before||''));
 }
 let dateLabel=event?.historical?` · ${new Date(event.draw_at).toLocaleDateString('pt-BR',{timeZone:'America/Fortaleza'})}`:'';
 return `<section class="studio-column ${game==='federal'?'is-federal':''}" aria-label="Resultado ${names[game]}"><div class="studio-column-head"><span class="studio-column-symbol">${game==='rio'?'✝':game==='look'?'✦':'✳'}</span><strong>${names[game]}</strong><div class="studio-draw-pill">${slot?safe(fmtTime(slot.draw_at)):'—'}</div></div><div class="studio-column-status ${status==='conflito'?'danger':''}">${event?.historical?'RESULTADO ANTERIOR':safe(label)}${slot?' · '+safe(slot.label):''}${dateLabel}</div><div class="studio-rows">${rows.join('')}</div></section>`;
}
function rankingPanel(game,ranking){
 let valid=ranking&&['externo','historico_local'].includes(ranking.status)&&ranking.items?.length===5;
 let scope=ranking?.status==='externo'?'EXTERNO · 1º PRÊMIO · DIAS':ranking?.status==='historico_local'?'HISTÓRICO LOCAL · EXTRAÇÕES':'DADOS INDISPONÍVEIS';
 let rows=valid?ranking.items.map((item,i)=>`<div class="studio-ranking-row"><span class="studio-rank">${i+1}º</span><span class="studio-animal">${String(item.group).padStart(2,'0')} ${safe(item.name.toUpperCase())}</span><b>${ranking.status==='externo'?`${item.days} d`:`${item.at_least?'≥':''}${item.draws} ext.`}</b></div>`).join(''):`<div class="studio-ranking-empty"><strong>Aguardando histórico</strong><span>Os atrasados aparecerão quando a fonte estiver disponível.</span></div>`;
 return `<aside class="studio-ranking"><div class="studio-ranking-title"><span>TOP 5</span><strong>MAIS ATRASADOS</strong><small>◷</small></div><div class="studio-ranking-game">${safe(names[game]||'RIO')} · ${safe(scope)}</div><div class="studio-ranking-rows">${rows}</div><div class="studio-ranking-foot">Estatística histórica · não é previsão</div></aside>`;
}
function pastEvent(state,game){
 const all=(state.historical_results||[]).filter(e=>e.game===game);
 if(!all.length)return null;
 const awaiting=state.presentation.events.some(e=>e.game===game&&!['resultado','provisorio'].includes(e.display));
 if(awaiting||all.length===1)return all[0];
 const tick=Math.floor(new Date(state.now).getTime()/15000);
 return tick%2===0?all[0]:all[1+Math.floor(tick/2)%(all.length-1)];
}
function render(state){
 const presented=state.presentation,air=state.on_air||{},content=document.getElementById('live-content');
 document.getElementById('studio-title-band').textContent=presented.phase==='emergencia'?'PAUSA DE SEGURANÇA':state.screen_mode==='waiting'?'TRANSMISSÃO EM INSTANTES':'RESULTADOS DAS LOTERIAS';
 document.getElementById('live-date').textContent=fmtDate(state.now).toUpperCase();
 document.getElementById('clock').textContent=fmtClock(state.now);
 const badge=document.getElementById('live-status'),footer=document.getElementById('footer-detail');
 if(presented.phase==='emergencia'){
  badge.textContent='PAUSA DE SEGURANÇA';footer.textContent='Operação em pausa';
  content.innerHTML='<div class="studio-emergency"><div>✦</div><h1>Voltamos em instantes</h1><p>A transmissão foi pausada pela equipe da Kiara.</p></div>';return;
 }
 if(state.screen_mode==='waiting'){
  let next=presented.next;
  let seconds=next?Math.max(0,Math.ceil((new Date(next.draw_at)-new Date(state.now))/1000)):null;
  let countdown=seconds==null?'':`<strong class="studio-wait-clock">${String(Math.floor(seconds/3600)).padStart(2,'0')}:${String(Math.floor(seconds%3600/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}</strong>`;
  badge.textContent='TELA DE ESPERA';
  content.innerHTML=`<div class="studio-waiting"><span class="studio-wait-icon">✦</span><h1>LIVE EM INSTANTES</h1><p>${next?`Próxima extração · ${safe(names[next.game])} · ${safe(next.label)} · ${safe(fmtTime(next.draw_at))}`:'Aguardando a próxima extração programada'}</p>${countdown}</div>`;
  footer.textContent=next?'Horário previsto · fuso de Fortaleza':'Aguardando programação da próxima extração';
  return;
 }
 let rio=selectedEvent(presented.events,'rio'),look=selectedEvent(presented.events,'look'),federal=selectedEvent(presented.events,'federal');
 if(state.screen_mode==='results'){
  if(!rio||!['resultado','provisorio'].includes(rio.display))rio=pastEvent(state,'rio');
  if(!look||!['resultado','provisorio'].includes(look.display))look=pastEvent(state,'look');
  if(!federal||!['resultado','provisorio'].includes(federal.display))federal=pastEvent(state,'federal');
 }
 let showFederal=state.focus_game==='federal'||(!rio&&!look&&!!federal);
 let rankGame=showFederal?'federal':air.game==='look'?'look':air.game==='rio'?'rio':state.focus_game==='look'?'look':'rio';
 let ranking=(air.game===rankGame?air.ranking:null)||state.external_rankings?.[rankGame]||state.top5?.[rankGame];
 if(showFederal){
  badge.textContent=`FEDERAL · ${state.focus_game==='auto'?'AUTO':'MANUAL'}`;
  content.innerHTML=`<div class="studio-results federal-layout">${column('federal',federal,upcoming(state,'federal'))}${rankingPanel('federal',ranking)}</div>`;
  footer.textContent=federal?.historical?'Último resultado Federal publicado · data da extração indicada':federal?.display==='resultado'?'Federal conferida por duas origens':'Federal sem resultado confirmado';return;
 }
 badge.textContent=`RIO + LOOK · ${state.focus_game==='auto'?'AUTO':'MANUAL'}`;
 content.innerHTML=`<div class="studio-results">${column('rio',rio,upcoming(state,'rio'))}${column('look',look,upcoming(state,'look'))}${rankingPanel(rankGame,ranking)}</div>`;
 let active=[rio,look].filter(Boolean);
 footer.textContent=active.some(e=>e.display==='provisorio'&&!e.historical)?'Prêmios provisórios identificados · confirmação posterior pelas fontes':active.some(e=>e.historical)?'Resultados anteriores publicados · datas indicadas em cada coluna':active.some(e=>e.display==='resultado')?'Resultados conferidos · 6º e 7º anúncios podem permanecer provisórios':'Aguardando resultados · atrasados não são previsão';
}
async function update(){
 try{let response=await fetch('/api/state',{cache:'no-store'});if(!response.ok)throw Error();render(await response.json())}
 catch{document.getElementById('live-status').textContent='SEM CONEXÃO';document.getElementById('live-content').innerHTML='<div class="studio-emergency"><h1>Conexão indisponível</h1><p>Verifique o servidor do Palpites Hoje da Kiara.</p></div>'}
}
update();setInterval(update,1000);
