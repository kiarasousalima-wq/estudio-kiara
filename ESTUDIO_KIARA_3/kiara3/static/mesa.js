(function(){'use strict';
var NOMES='Avestruz Águia Burro Borboleta Cachorro Cabra Carneiro Camelo Cobra Coelho Cavalo Elefante Galo Gato Jacaré Leão Macaco Porco Pavão Peru Touro Tigre Urso Veado Vaca'.split(' ');
var $=function(i){return document.getElementById(i)},sel=$('mesa-event'),rows=$('mesa-rows'),last='',touched=false;
function grupo(v){if(v.length<2)return 0;var d=Number(v.slice(-2));return d===0?25:Math.ceil(d/4)}
function S(){return typeof state!=='undefined'?state:null}
function ev(){return ((S()||{}).events||[]).find(function(e){return e.id===sel.value})}
function limite(){var e=ev();return e&&e.game==='federal'?5:7}
function dig(){var e=ev();return e&&e.game==='federal'?6:4}
function build(){var n=limite(),d=dig(),h='';for(var i=0;i<n;i++)h+='<div class="mesa-row"><span class="ord">'+(i+1)+'º</span><input id="mesa-'+i+'" inputmode="numeric" autocomplete="off" maxlength="'+d+'" placeholder="'+(d===6?'000000':'0000')+'" aria-label="'+(i+1)+'º prêmio"><span class="gr" id="mesa-g'+i+'">—</span><span class="an" id="mesa-a'+i+'">—</span><span class="ok" id="mesa-o'+i+'"></span></div>';rows.innerHTML=h;
for(var k=0;k<n;k++)(function(k){var el=$('mesa-'+k);el.oninput=function(){el.value=el.value.replace(/\D/g,'');var g=el.value.length>=2?grupo(el.value):0;$('mesa-g'+k).textContent=g?('0'+g).slice(-2):'—';$('mesa-a'+k).textContent=g?NOMES[g-1]:'—';if(el.value.length===d&&k<n-1)$('mesa-'+(k+1)).focus()};el.onkeydown=function(e){if(e.key==='Enter'){e.preventDefault();if(k<n-1)$('mesa-'+(k+1)).focus();else $('mesa-show').click()}}})(k)}
function marks(){var e=ev(),n=limite(),h=$('mesa-hint');if(!e){if(h)h.textContent='Nenhuma extração aberta ou próxima. Adicione uma na aba Agenda.';return}var t=new Date(e.draw_at).getTime(),now=Date.now();if(h){if(now>=t-600000&&now<t+5400000){h.textContent='Janela aberta: pode digitar agora.';h.className='mesa-hint open'}else if(now<t-600000){h.textContent='A digitação abre 10 minutos antes (às '+new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Fortaleza',hour:'2-digit',minute:'2-digit'}).format(new Date(t-600000))+').';h.className='mesa-hint'}else{h.textContent='Janela encerrada para esta extração.';h.className='mesa-hint'}}for(var i=0;i<n;i++){var o=$('mesa-o'+i),p=(e.provisional||[])[i],c=e.verification&&String(e.verification.status||'').indexOf('confirmado')===0&&Boolean(e.verification.prizes?.[i]);if(o)o.textContent=c?'confirmado':(p?'na tela':'')}}
function fill(){var st=S();if(!st||!st.events)return;var lim=Date.now()-90*60000,list=st.events.filter(function(e){return !e.canceled_at&&new Date(e.draw_at).getTime()>lim}).sort(function(a,b){return new Date(a.draw_at)-new Date(b.draw_at)}).slice(0,14),key=list.map(function(e){return e.id}).join('|');
if(key!==last){var cur=sel.value;last=key;sel.innerHTML=list.map(function(e){return '<option value="'+e.id+'">'+({rio:'Rio',look:'Look Goiás',federal:'Federal'}[e.game]||e.game)+' · '+e.label+' · '+new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Fortaleza',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date(e.draw_at))+'</option>'}).join('');
if(cur&&[].some.call(sel.options,function(o){return o.value===cur}))sel.value=cur;else if(!touched){var now=Date.now(),pick=list.find(function(e){var t=new Date(e.draw_at).getTime();return now>=t-600000&&now<t+5400000})||list[0];if(pick)sel.value=pick.id}build()}
else if(!rows.children.length)build();marks()}
sel.onchange=function(){touched=true;build();marks()};
var src=$('mesa-source');try{src.value=localStorage.getItem('kiara-origem')||''}catch(x){}
function toast(m){var t=$('toast');if(!t)return;t.textContent=m;t.classList.remove('hide');clearTimeout(toast.t);toast.t=setTimeout(function(){t.classList.add('hide')},4500)}
function send(path,data){return fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Kiara-Token':window.KIARA_TOKEN},body:JSON.stringify(data)}).then(function(r){return r.json().then(function(v){if(!r.ok)throw Error(v.error||'Falha na operação');return v})})}
function valores(){var o=[];for(var i=0;i<limite();i++)o.push($('mesa-'+i).value.trim());return o}
$('mesa-show').onclick=function(){var v=valores(),s=src.value.trim(),id=sel.value,e=ev(),d=dig();
if(!id)return toast('Escolha a extração.');if(s.length<3)return toast('Informe a origem ou canal onde o resultado foi anunciado.');
var fila=[];v.forEach(function(x,i){if(x){if(x.length!==d&&!(i===6&&limite()===7&&x.length===3))return fila.push(Promise.reject(Error((i+1)+'º prêmio precisa de '+d+' dígitos.')));fila.push(i+1)}});
for(var f of fila)if(typeof f!=='number'){f.catch(function(x){toast(x.message)});return}
if(!fila.length)return toast('Digite ao menos um prêmio.');
try{localStorage.setItem('kiara-origem',s)}catch(x){}
var ok=0;(function next(k){if(k>=fila.length){toast(ok+' prêmio(s) provisório(s) na tela. Confira nos sites antes de confirmar.');if(typeof refresh==='function')refresh();return}
send('/api/provisional',{event_id:id,position:fila[k],value:v[fila[k]-1],source:s}).then(function(){ok++;next(k+1)}).catch(function(x){toast('Parou no '+fila[k]+'º prêmio: '+x.message);if(typeof refresh==='function')refresh()})})(0)};
$('mesa-confirm').onclick=function(){var v=valores(),id=sel.value;while(v.length>5&&!v[v.length-1])v.pop();if(v.some(function(x){return !x}))return toast('Preencha os prêmios em sequência, sem deixar posições vazias.');
var nome=$('mesa-conf-name').value.trim()||'conferencia_manual';send('/api/observations',{event_id:id,source_id:nome,prizes:v}).then(function(){toast('Conferência registrada.');if(typeof refresh==='function')refresh()}).catch(function(x){toast(x.message)})};
$('mesa-clear').onclick=function(){for(var i=0;i<limite();i++){var el=$('mesa-'+i);el.value='';el.oninput()}$('mesa-0').focus()};
fill();setInterval(fill,1500);
})();
