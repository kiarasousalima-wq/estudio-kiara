const {readFileSync}=require('node:fs');const vm=require('node:vm');const assert=require('node:assert/strict');
const els={};const context={Intl,Date,console,AbortController,setTimeout(){return 1},clearTimeout(){},setInterval(){},fetch(){return new Promise(()=>{})},document:{getElementById(id){return els[id]??=( {textContent:'',innerHTML:'',querySelector(){return null}})}}};vm.createContext(context);vm.runInContext(readFileSync('kiara3/static/live.js','utf8'),context);
function state(over={}){return {now:'2026-11-28T10:00:00-03:00',screen_mode:'results',focus_game:'auto',events:[],historical_results:[],external_rankings:{},top5:{},presentation:{phase:'espera',events:[],next:null},...over}}
function show(s){context.render(s);return els['live-content'].innerHTML}
const event=(game,at='2026-11-28T09:20:00-03:00')=>({game,draw_at:at,label:'PT 09h20',historical:true,display:'resultado',verification:{prizes:['1234','0001','4567','9000','0192']}});
assert.match(show(state({screen_mode:'auto'})),/LIVE EM INSTANTES/);
assert.match(show(state({screen_mode:'closed'})),/encerramento.webm/);
let html=show(state({focus_game:'rio'}));assert.match(html,/Resultado RIO/);assert.doesNotMatch(html,/Resultado LOOK/);
html=show(state({focus_game:'look'}));assert.match(html,/Resultado LOOK/);assert.doesNotMatch(html,/Resultado RIO/);
html=show(state({focus_game:'federal'}));assert.match(html,/Resultado FEDERAL/);assert.match(html,/Resultado LOOK/);
const h=[event('rio'),event('look','2026-11-27T09:20:00-03:00')];
html=show(state({historical_results:h}));assert.match(html,/1º PRÊMIO DO DIA/);assert.match(html,/PT 09h20/);
assert.equal(context.rankingGame(state({now:'2026-11-28T10:00:00-03:00'})),'rio');
assert.equal(context.rankingGame(state({now:'2026-11-28T10:01:00-03:00',focus_game:'rio'})),'look');
assert.equal(context.firstPrize(state({historical_results:h})).game,'rio');
assert.equal(context.firstPrize(state({historical_results:[h[1]]})),null);
console.log('10 cenários da tela pública passaram');

const seven=event('rio');seven.verification.prizes=['0001','0002','0003','0004','0005','0006','558'];assert.match(context.column('rio',seven,null),/>558</);assert.match(context.column('rio',seven,null),/>0006</);console.log('Sete prêmios visíveis, incluindo centena final sem zero inventado');
