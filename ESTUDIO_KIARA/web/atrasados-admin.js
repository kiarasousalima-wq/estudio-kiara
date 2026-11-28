const delayStatus = document.getElementById('delaysStatus');

async function refreshDelays(){
  try{
    const state=await api('/api/atrasados');
    document.getElementById('delaysEnabled').checked=state.enabled;
    document.getElementById('delaysMode').value=state.mode;
    const parts=state.markets.map(item=>{
      const label=item.market==='rio'?'Rio':'Look';
      const time=item.source_time?new Date(item.source_time).toLocaleString('pt-BR',{timeZone:'America/Fortaleza'}):'sem dados';
      return `${label}: ${item.fresh?'atual':'indisponível'} · ${time}${item.error?' · '+item.error:''}`;
    });
    delayStatus.textContent=`Origem: ${state.source}. ${parts.join(' | ')}`;
  }catch(error){delayStatus.textContent='Falha ao consultar atrasados: '+error.message;}
}

document.getElementById('delaysSave').addEventListener('click',handle(async()=>{
  await api('/api/atrasados','PUT',{
    enabled:document.getElementById('delaysEnabled').checked,
    mode:document.getElementById('delaysMode').value,
  });
  await refreshDelays();
  msg('Configuração dos atrasados salva.');
}));

document.getElementById('delaysCheck').addEventListener('click',handle(async()=>{
  delayStatus.textContent='Consultando Rio e Look…';
  const result=await api('/api/atrasados/consultar','POST');
  await refreshDelays();
  msg(`Atrasados atualizados: ${result.updated.join(', ')||'nenhum'}. Falhas: ${result.errors.join(', ')||'nenhuma'}.`);
}));

refreshDelays();
setInterval(refreshDelays,30000);
