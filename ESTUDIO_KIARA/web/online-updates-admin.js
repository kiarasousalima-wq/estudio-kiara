const updateApi=api;
const updateNote=document.getElementById('updateNote');
async function loadUpdateStatus(){
  try{
    const s=await updateApi('/api/updates/status');
    document.getElementById('updateRepository').value=s.repository||'';
    document.getElementById('updateCurrent').textContent=`Versão local: ${s.current} · Canal: ${s.repository||'não configurado'}`;
    updateNote.textContent=s.repository?`Canal ativo: ${s.repository}. Clique em Verificar nova versão.`:'Canal ainda não configurado.';
  }catch(e){updateNote.textContent=e.message;}
}
document.getElementById('updateChannelForm').onsubmit=async e=>{
  e.preventDefault();
  try{
    const repository=document.getElementById('updateRepository').value.trim();
    const s=await updateApi('/api/updates/channel','PUT',{repository});
    updateNote.textContent=`Canal salvo: ${s.repository}. Apenas releases públicos deste repositório serão consultados.`;
    await loadUpdateStatus();
  }catch(err){updateNote.textContent=err.message;}
};
document.getElementById('updateCheck').onclick=async()=>{
  updateNote.textContent='Consultando o GitHub…';
  try{
    const s=await updateApi('/api/updates/check','POST');
    updateNote.textContent=s.available?`Versão ${s.latest} disponível (${s.name}). Feche o Estúdio e execute ATUALIZAR_ESTUDIO_KIARA.bat nesta pasta.`:
      `A versão local ${s.current} já está atualizada no canal configurado.`;
  }catch(err){updateNote.textContent=err.message;}
};
loadUpdateStatus();
