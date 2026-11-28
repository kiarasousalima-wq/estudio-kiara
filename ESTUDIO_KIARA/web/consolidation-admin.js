// Operator-only controls. The output feed still enforces all publication rules.
const phaseApi=api;
const phaseMessage=t=>document.getElementById('message').textContent=t;
const phaseId=()=>Number(document.getElementById('events').value);
async function phaseLoad(){
  try{
    const s=await phaseApi('/api/announcements/settings');
    document.getElementById('announcementEnabled').checked=s.enabled;
    document.getElementById('announcementState').textContent=s.enabled?'Anúncios provisórios ativados. Cada número exige ação manual.':'Anúncios provisórios desativados.';
  }catch(e){document.getElementById('announcementState').textContent=e.message;}
}
document.getElementById('importReference').onclick=async()=>{
  try{const r=await phaseApi('/api/schedule/reference','POST');
    phaseMessage(`${r.inserted} horários incluídos; ${r.skipped} já cobertos por regras existentes. Confira os dias de cada loteria.`);
    await refreshSchedule();await refreshEvents(document.getElementById('events').value);
  }catch(e){phaseMessage(e.message);}
};
document.getElementById('announcementEnabled').onchange=async e=>{
  try{await phaseApi('/api/announcements/settings','PUT',{enabled:e.target.checked});await phaseLoad();}
  catch(err){e.target.checked=!e.target.checked;phaseMessage(err.message);}
};
document.getElementById('announcementForm').onsubmit=async e=>{
  e.preventDefault();const f=e.target;
  try{if(!phaseId())throw Error('Selecione uma sessão Rio ou Look.');
    const data={position:Number(f.elements.position.value),number:f.elements.number.value,source:f.elements.source.value};
    const r=await phaseApi(`/api/events/${phaseId()}/announcements`,'POST',data);
    phaseMessage(`${r.position}º prêmio ${r.number} anunciado provisoriamente. A conferência poderá corrigir o valor.`);
    f.elements.number.value='';await refreshAudit();
  }catch(err){phaseMessage(err.message);}
};
document.getElementById('announcementRetract').onclick=async()=>{
  try{if(!phaseId())throw Error('Selecione uma sessão.');
    const pos=Number(document.getElementById('announcementForm').elements.position.value);
    const r=await phaseApi(`/api/events/${phaseId()}/announcements/${pos}`,'DELETE');
    phaseMessage(r.retracted?`${pos}º anúncio provisório retirado da saída.`:'Nenhum anúncio provisório nessa posição.');
    await refreshAudit();
  }catch(err){phaseMessage(err.message);}
};
phaseLoad();
