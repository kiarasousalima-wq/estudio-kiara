'use strict';
(()=>{
 const idle=document.getElementById('kiaraIdle'),reaction=document.getElementById('kiaraReaction'),still=document.querySelector('.mascot img');
 let enabled=false,mode='still',last=null,serial=0,cooldown=0;
 function show(v){for(const el of [idle,reaction,still])el.hidden=el!==v;}
 function stop(){++serial;enabled=false;mode='still';idle.pause();reaction.pause();show(still);}
 function play(v,kind,reset=false){const ticket=++serial;mode=kind;const other=v===idle?reaction:idle;other.pause();if(reset)v.currentTime=0;const pending=v.play();if(pending)pending.then(()=>{if(ticket===serial&&enabled)show(v)}).catch(()=>{if(ticket===serial)stop()});}
 function signature(s){const map=new Map();for(const p of s?.panels||[])for(const e of p.entries||[])map.set(`${p.event.id}:${e.position}`,e.number);return map;}
 reaction.addEventListener('ended',()=>{if(enabled&&mode==='reaction')play(idle,'idle',true)});
 for(const v of [idle,reaction])v.addEventListener('error',()=>{if((v===idle&&mode==='idle')||(v===reaction&&mode==='reaction'))stop()});
 window.updateMascot=(settings,visible,state,allowReaction)=>{
  const a=settings||{enabled:true,speed:100,reaction:true};const current=signature(state);
  const changed=last!==null&&[...current].some(([k,v])=>last.get(k)!==v);last=current;
  if(!a.enabled||!visible){if(enabled||mode!=='still')stop();return;}
  for(const v of [idle,reaction])v.playbackRate=a.speed/100;
  if(!enabled){enabled=true;play(idle,'idle',true);return;}
  if(!a.reaction&&mode==='reaction'){play(idle,'idle',true);return;}
  if(allowReaction&&a.reaction&&changed&&mode==='idle'&&Date.now()>=cooldown){cooldown=Date.now()+4500;play(reaction,'reaction',true)}
 };
})();
