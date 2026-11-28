'use strict';
// Decorative transition, never a source of results or a scene controller.
class TransitionState {
    constructor(){this.previous=null;this.active=null;}
    step(s){
        if(!s||s.emergency||s.automation!=='auto'){
            this.previous=null;this.active=null;return 'cancel';
        }
        const previous=this.previous;this.previous=s;
        const openingSafe=s.scene==='results'&&s.panels.length>0&&s.panels.every(p=>p.phase==='countdown'&&p.entries.length===0);
        if(previous?.scene==='waiting'&&openingSafe){this.active='opening';return 'opening';}
        if(previous?.scene==='results'&&s.scene==='waiting'&&previous.panels.length>0&&previous.panels.every(p=>p.phase==='confirmed')){this.active='closing';return 'closing';}
        if((this.active==='opening'&&!openingSafe)||(this.active==='closing'&&s.scene!=='waiting')){this.active=null;return 'cancel';}
        return 'none';
    }
    finished(){this.active=null;}
}
if(typeof module!=='undefined')module.exports={TransitionState};
if(typeof window!=='undefined'&&typeof document!=='undefined'){
    (()=>{
        if(!['/live','/preview'].includes(location.pathname)||new URLSearchParams(location.search).get('draft')==='1')return;
        const state=new TransitionState();let current=null,timer=null;
        function remove(){clearTimeout(timer);timer=null;if(current){const v=current;current=null;v.pause();v.remove();v.removeAttribute('src');v.load();}state.finished();}
        function show(action){
            remove();state.active=action;
            const v=document.createElement('video');current=v;v.className='transition-clip';v.muted=true;v.defaultMuted=true;v.playsInline=true;v.preload='auto';v.setAttribute('aria-hidden','true');v.hidden=true;
            v.src='/web/assets/vinhetas/'+(action==='opening'?'abertura':'encerramento')+'.mp4';
            const finish=()=>{if(current===v)remove();};
            v.addEventListener('playing',()=>{if(current===v)v.hidden=false;},{once:true});
            v.addEventListener('ended',finish,{once:true});v.addEventListener('error',finish,{once:true});
            document.querySelector('.layout-stage').append(v);
            timer=setTimeout(finish,6500);
            try{const playing=v.play();playing?.catch(finish);}catch(e){finish();}
        }
        window.updateBroadcastTransition=s=>{const action=state.step(s);if(action==='cancel')remove();else if(action==='opening'||action==='closing')show(action);};
    })();
}
