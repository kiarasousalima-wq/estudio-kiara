(function(){'use strict';
/* Anima só o que mudou. A live se redesenha a cada segundo; por isso o efeito é
   reaplicado com atraso negativo, continuando de onde estava, sem piscar nem reiniciar. */
var root=document.getElementById('live-content');if(!root||!window.MutationObserver)return;
var prev=null,started={},DUR=1800;
function snap(){var m=new Map();[].forEach.call(root.querySelectorAll('.studio-column'),function(c){var k=c.getAttribute('aria-label')||'';[].forEach.call(c.querySelectorAll('.studio-row'),function(r,i){var n=r.querySelector('.studio-row-number');m.set(k+'#'+i,{el:r,v:n?n.textContent.trim():''})})});return m}
function apply(el,age){var d=(-age)+'ms';el.classList.add('fx-new');el.style.animationDelay=d;[].forEach.call(el.querySelectorAll('.studio-row-number,.studio-row-info'),function(c){c.style.animationDelay=d})}
function diff(){var now=snap(),t=Date.now();
now.forEach(function(o,k){var p=prev&&prev.get(k);if(p&&p.v!==o.v&&o.v&&o.v!=='—')started[k]={t:t,v:o.v};
var s=started[k];if(s&&s.v===o.v&&t-s.t<DUR)apply(o.el,t-s.t);else if(s&&t-s.t>=DUR)delete started[k]});
prev=now}
new MutationObserver(function(){diff()}).observe(root,{childList:true,subtree:true});diff();
})();
