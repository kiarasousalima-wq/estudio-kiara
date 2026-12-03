const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const els={},requests=[],timers=new Map();let id=0,tick;
const context={Intl,Date,console,AbortController,
 setInterval(fn){tick=fn},
 setTimeout(fn){timers.set(++id,fn);return id},
 clearTimeout(n){timers.delete(n)},
 fetch(url,options){return new Promise((resolve,reject)=>{const r={url,options,resolve,reject};requests.push(r);options.signal.addEventListener('abort',()=>reject(Error('timeout')),{once:true})})},
 document:{getElementById(key){return els[key]??={textContent:'',innerHTML:'',querySelector(){return null}}}}
};
vm.createContext(context);vm.runInContext(fs.readFileSync('kiara3/static/live.js','utf8'),context);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const state=(phase='espera')=>({now:'2026-12-03T10:00:00-03:00',screen_mode:'auto',publishing:true,focus_game:'auto',events:[],historical_results:[],top5:{},presentation:{phase,events:[],next:null}});
const reply=(n,phase)=>requests[n].resolve({ok:true,json:async()=>state(phase)});
(async()=>{
 assert.equal(requests.length,1);tick();tick();assert.equal(requests.length,1,'one in-flight request');
 reply(0,'emergencia');await flush();assert.match(els['live-content'].innerHTML,/Voltamos em instantes/);
 tick();assert.equal(requests.length,2);
 for(const fn of timers.values())fn();
 await flush();assert.equal(requests[1].options.signal.aborted,true);assert.equal(els['live-status'].textContent,'SEM CONEXÃO');assert.match(els['live-content'].innerHTML,/Conexão indisponível/);
 assert.match(els['footer-detail'].textContent,/nova tentativa/);assert.equal(timers.size,0);
 tick();reply(2,'espera');await flush();assert.equal(els['live-status'].textContent,'TELA DE ESPERA');assert.equal(timers.size,0);
 console.log('PASS: consulta única, emergência, timeout, recuperação e limpeza de timers');
})().catch(e=>{console.error(e);process.exitCode=1});
