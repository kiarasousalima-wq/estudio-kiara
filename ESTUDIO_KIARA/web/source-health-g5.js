(()=>{
 const labels={paused:'Pausada',no_receipts:'Sem recebimentos',recent:'Recebimento recente',old_receipt:'Sem registro há mais de 1h',ok:'Consulta válida',error:'Falha na consulta',not_checked:'Não consultada'};
 let busy=false;
 async function refresh(){
  if(busy)return;busy=true;
  try{
   const x=await api('/api/source-health'), f=x.federal;
   $('sourceHealthFederal').textContent=`CAIXA Federal: ${f.busy?'Consultando':labels[f.state]||f.state} · Monitor ${f.monitor_enabled?'ativo':'desativado'} · Última tentativa: ${f.last_attempt||'—'} · Última consulta válida: ${f.last_valid||'—'} · Tempo da consulta: ${f.duration_ms===null?'—':f.duration_ms+' ms'} · Falhas consecutivas: ${f.failures}${f.stale?' · Informação sem validação recente':''}${f.error?' · '+f.error:''}`;
   const body=$('sourceHealthRows');body.replaceChildren();
   for(const r of x.sources){
    const tr=document.createElement('tr');
    for(const val of [r.name,labels[r.state],r.count,r.last_receipt||'—',(r.origin||'Não informada')+(r.shared_origin?' (compartilhada)':'')]){const td=document.createElement('td');td.textContent=val;tr.append(td)}
    const td=document.createElement('td'),button=document.createElement('button');button.type='button';button.textContent=r.enabled?'Pausar':'Retomar';
    button.onclick=async()=>{button.disabled=true;try{await api('/api/source-health/'+encodeURIComponent(r.code),'PUT',{enabled:!r.enabled});await refresh()}catch(e){$('sourceHealthNotice').textContent=e.message;button.disabled=false}};
    td.append(button);tr.append(td);body.append(tr);
   }
   $('sourceHealthNotice').textContent=x.notice;
  }catch(e){$('sourceHealthNotice').textContent=e.message}finally{busy=false}
 }
 $('sourceHealthRefresh').onclick=refresh;refresh();setInterval(()=>{if(!$('sourceHealthRows').closest('section').hidden)refresh()},10000);
})();
