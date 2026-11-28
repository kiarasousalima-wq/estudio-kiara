'use strict';
(()=>{
const summary=document.getElementById('stabilitySummary'), list=document.getElementById('stabilityWorkers');
const states={stopped:'Parado',delayed:'Demora excessiva',error:'Falha no ciclo',starting:'Iniciando',healthy:'Ciclo em dia'};
let busy=false;
async function refresh(save=false){
 if(busy)return;busy=true;
 try{const d=await api('/api/stability');const p=d.process;
 summary.textContent=`Tempo ligado: ${p.uptime_seconds} s | Memória: ${p.rss_mib??'indisponível'} MiB | CPU (1 núcleo = 100%): ${p.cpu_one_core_pct??'aguardando amostra'} | Disco livre: ${d.disk_free_mib??'indisponível'} MiB`;
 list.replaceChildren();for(const [key,w] of Object.entries(d.workers)){const li=document.createElement('li');li.textContent=`${key==='local'?'Entrada, agenda e backup':'Monitor Federal'}: ${states[w.state]||w.state} | Último progresso: ${w.seconds_since_progress??'—'} s | Falhas consecutivas: ${w.failures}`;list.append(li)}
 if(d.backup_error){const li=document.createElement('li');li.textContent='Verificar backup automático.';list.append(li)}
 if(save){const blob=new Blob([JSON.stringify(d,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download='DIAGNOSTICO_G6.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 }catch(e){summary.textContent='Não foi possível consultar o servidor.';list.replaceChildren();}finally{busy=false}
}
document.getElementById('stabilityRefresh').onclick=()=>refresh();document.getElementById('stabilitySave').onclick=()=>refresh(true);
setInterval(()=>{if(!document.getElementById('diagnostics').hidden)refresh()},5000);
})();
