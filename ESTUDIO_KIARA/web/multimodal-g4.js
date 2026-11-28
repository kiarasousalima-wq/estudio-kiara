'use strict';
(()=>{
 const el=n=>document.getElementById(n),button=el('multiRefresh'),status=el('multiStatus'),body=el('multiRows');
 if(!button||!status||!body)return;
 let busy=false;const selectedId=()=>Number(el('events')?.value||0);
 const names={image:'Imagem',audio:'Voz',text:'Texto',structured:'Dados estruturados'};
 const states={divergencia:'Divergência — revisar',coincidencia_metodos:'Coincidência entre métodos — revisar',leitura_isolada:'Leitura isolada — revisar'};
 async function refresh(){
  if(busy)return;
  const selected=selectedId();if(!selected){body.replaceChildren();status.textContent='Selecione uma sessão.';return;}
  busy=true;button.disabled=true;
  try{
   const data=await api('/api/events/'+selected+'/multimodal');
   if(selectedId()!==selected)return;
   body.replaceChildren();
   for(const row of data.positions){
    for(const candidate of row.candidates){
     const tr=document.createElement('tr');
     const methods=Object.entries(candidate.methods).map(([k,n])=>(names[k]||k)+': '+n).join(' · ')||'—';
     const sources=candidate.sources.map(s=>s.code+' ('+(s.origin||'origem não declarada')+')').join(' · ')||'—';
     const existing=row.entry?' · Registrado: '+row.entry.number+' ('+row.entry.status+')':'';
     for(const value of [row.position,candidate.number,methods,sources,(states[row.state]||row.state)+existing]){const td=document.createElement('td');td.textContent=value;tr.append(td);}
     body.append(tr);
    }
   }
   status.textContent='Sessão #'+data.event_id+' · '+data.observation_count+' observações únicas. '+(data.limit_reached?'Limite de registros atingido; novas observações não serão arquivadas nesta sessão. ':'')+(!data.positions.length?'Nenhuma leitura disponível. ':'')+data.note;
  }catch(e){if(selectedId()===selected){body.replaceChildren();status.textContent='Falha na comparação: '+e.message;}}
  finally{busy=false;button.disabled=false;}
 }
 button.onclick=refresh;
 el('events')?.addEventListener('change',()=>{body.replaceChildren();status.textContent='Sessão alterada. Atualize a comparação.';});
 setInterval(()=>{if(!document.hidden&&!el('recognition').hidden)refresh();},5000);
})();
