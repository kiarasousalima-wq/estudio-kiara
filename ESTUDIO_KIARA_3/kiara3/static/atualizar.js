(function(){'use strict';
var line=document.getElementById('upd-line'),btn=document.getElementById('upd-check');if(!btn)return;
btn.onclick=function(){line.textContent='Consultando o canal de atualização…';btn.disabled=true;
fetch('/api/update',{cache:'no-store'}).then(function(r){return r.json()}).then(function(u){
if(u.error)line.textContent='Versão instalada: '+u.installed+'. Não foi possível consultar agora: '+u.error;
else if(u.available)line.textContent='Versão instalada: '+u.installed+'. HÁ VERSÃO NOVA ('+(u.version||u.latest)+'). Feche o programa e execute ATUALIZAR_KIARA_3.bat.';
else line.textContent='Versão instalada: '+u.installed+'. Você já está na mais recente.'}).catch(function(){line.textContent='Servidor local indisponível.'}).then(function(){btn.disabled=false})};
})();
