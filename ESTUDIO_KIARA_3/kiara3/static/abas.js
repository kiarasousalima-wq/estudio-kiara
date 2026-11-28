(function(){'use strict';
var tabs=[].slice.call(document.querySelectorAll('.tab')),panels=[].slice.call(document.querySelectorAll('.tab-panel'));
function show(k){tabs.forEach(function(t){var on=t.dataset.tab===k;t.classList.toggle('active',on);t.setAttribute('aria-selected',on)});panels.forEach(function(p){p.classList.toggle('hide',p.id!=='panel-'+k)});try{localStorage.setItem('kiara-aba',k)}catch(e){}}
tabs.forEach(function(t,i){t.onclick=function(){show(t.dataset.tab)};t.onkeydown=function(e){var n=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;if(n){var x=tabs[(i+n+tabs.length)%tabs.length];x.focus();show(x.dataset.tab)}}});
var saved;try{saved=localStorage.getItem('kiara-aba')}catch(e){}
if(saved&&document.getElementById('panel-'+saved))show(saved);
function chip(id,text,cls){var c=document.getElementById(id);if(!c)return;c.lastChild.textContent=text;c.className='chip'+(cls?' '+cls:'')}
function txt(id){var e=document.getElementById(id);return e?e.textContent.trim():''}
function pulse(){var pub=txt('status-pub'),nx=txt('status-next'),sub=txt('status-next-sub');
chip('chip-pub',pub||'—',/habilitad/i.test(pub)?'good':'');
chip('chip-next',(nx&&nx!=='—')?nx:'—');}
function backup(){fetch('/api/state',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){var b=s.backup||{},d=document.getElementById('backup-detail');
if(b.status==='ok'){var h=(b.at||'').slice(11,16);chip('chip-backup','OK · '+h,'good');if(d)d.textContent='Última cópia: '+b.file+' ('+(b.at||'').replace('T',' ')+').'}
else if(b.status==='falha'){chip('chip-backup','FALHOU','bad');if(d)d.textContent='Falha na última cópia: '+(b.detail||'')}
else{chip('chip-backup','aguardando');if(d)d.textContent='Primeira cópia em instantes.'}}).catch(function(){})}
pulse();backup();setInterval(pulse,1500);setInterval(backup,60000);
})();
