'use strict';
function renderFederal(data){
 const rows=$('federalRows');rows.replaceChildren();
 const r=data.result;
 if(r)r.numbers.forEach((v,i)=>{const tr=document.createElement('tr');for(const t of [i+1,v]){const td=document.createElement('td');td.textContent=t;tr.append(td)}rows.append(tr)});
 const prefix=data.status==='error'?'Falha na consulta: '+data.error+' · ':data.status==='not_checked'?'Sem consulta. ':'';
 $('federalStatus').textContent=prefix+(r?`Concurso ${r.contest} · apuração ${r.date} · última consulta válida ${data.checked} · ${data.stale?'cache sem atualização recente':'resposta recebida'} · Fonte: CAIXA`:'Nenhum resultado disponível.');
}
$('federalRefresh').addEventListener('click',async()=>{const b=$('federalRefresh');b.disabled=true;$('federalStatus').textContent='Consultando CAIXA…';try{renderFederal(await api('/api/federal/refresh','POST'));await refreshFederalHistory()}catch(e){$('federalStatus').textContent='Não foi possível consultar: '+e.message}finally{b.disabled=false}});
api('/api/federal').then(renderFederal).catch(e=>{$('federalStatus').textContent='Não foi possível ler o cache: '+e.message});

function federalTable(body,rows){
 body.replaceChildren();for(const row of rows){const tr=document.createElement('tr');for(const v of row){const td=document.createElement('td');td.textContent=v??'—';tr.append(td)}body.append(tr)}
}
async function refreshFederalHistory(){
 const data=await api('/api/federal/history');const s=data.schedule;
 $('federalSchedule').textContent=s.date?`Data informada para o concurso ${s.contest}: ${s.date}. Horário não informado; agenda inalterada.`:'Próxima data não informada, vencida ou sem consulta recente. Agenda inalterada.';
 $('federalHistoryStatus').textContent=`${data.total} concursos armazenados; até 100 exibidos. ${data.coverage}`;
 federalTable($('federalArchiveRows'),data.records.map(r=>[r.contest,r.date,r.numbers.join(' · '),r.last_seen]));
 const select=$('federalContest'),old=select.value;select.replaceChildren();
 for(const r of data.records){const option=document.createElement('option');option.value=r.contest;option.textContent=`${r.contest} · ${r.date}`;select.append(option)}
 if(data.records.some(r=>String(r.contest)===old))select.value=old;
 $('federalCompare').disabled=!data.records.length;
 $('federalCompareRows').replaceChildren();$('federalCompareStatus').textContent='';
}
$('federalHistoryRefresh').onclick=()=>refreshFederalHistory().catch(e=>{$('federalHistoryStatus').textContent=e.message});
$('federalCompare').onclick=async()=>{
 $('federalCompareRows').replaceChildren();try{
 const contest=$('federalContest').value;if(!contest)throw Error('Selecione um concurso arquivado.');
 const r=await api(`/api/federal/compare/${id()}?contest=${encodeURIComponent(contest)}`);
 federalTable($('federalCompareRows'),r.positions.map(p=>[p.position,p.local,p.external,({match:'Coincide',different:'Divergente',missing:'Ausente'})[p.state]]));
 $('federalCompareStatus').textContent=r.notice;
 }catch(e){$('federalCompareStatus').textContent=e.message}
};
refreshFederalHistory().catch(e=>{$('federalHistoryStatus').textContent=e.message});

const federalMonitorForm=$('federalMonitorForm');
function renderFederalMonitor(m,loadForm=false){
 if(loadForm){federalMonitorForm.elements.enabled.checked=m.enabled;federalMonitorForm.elements.interval_seconds.value=String(m.interval_seconds)}
 $('federalMonitorStatus').textContent=m.busy?'Consulta em andamento…':m.enabled?`Monitor ativo · próxima consulta a partir de ${new Date(m.next_check).toLocaleString('pt-BR')} · após falhas: pausa mínima de 15 minutos. Somente administração.`:'Monitor desativado. Consulta manual disponível.';
}
federalMonitorForm.onsubmit=async e=>{e.preventDefault();try{const m=await api('/api/federal/monitor','PUT',{enabled:federalMonitorForm.elements.enabled.checked,interval_seconds:Number(federalMonitorForm.elements.interval_seconds.value)});renderFederalMonitor(m,true)}catch(err){$('federalMonitorStatus').textContent=err.message}};
api('/api/federal/monitor').then(m=>renderFederalMonitor(m,true)).catch(e=>{$('federalMonitorStatus').textContent=e.message});
async function pollFederalMonitor(){try{const m=await api('/api/federal/monitor');renderFederalMonitor(m);renderFederal(await api('/api/federal'));}catch(e){$('federalMonitorStatus').textContent=e.message}finally{setTimeout(pollFederalMonitor,5000)}}
setTimeout(pollFederalMonitor,5000);
