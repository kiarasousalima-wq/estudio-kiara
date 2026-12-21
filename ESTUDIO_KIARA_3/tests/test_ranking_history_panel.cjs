const {readFileSync}=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const raw=readFileSync('kiara3/static/painel.js','utf8'),ctx=vm.createContext({Intl,Date});
vm.runInContext(raw.slice(0,raw.indexOf('let state=null;'))+raw.slice(raw.indexOf('function rankingHistoryDetails'),raw.indexOf('function render(s)')),ctx);
const current={status:'externo',source:'https://example.invalid/rio',checked_at:'2026-12-05T12:00:00-03:00',items:[{name:'Teste',group:1,days:3}]};
const historical={...current,status:'historico_externo'};
function show(r){return ctx.rankingHistoryDetails({external_rankings:{rio:r}})}
assert.match(show(current),/Leitura externa atual/);
assert.doesNotMatch(show(current),/Registro histórico:/);
const stale=show({status:'falha',items:[],last_valid:historical,history_storage:'persistido'});
assert.match(stale,/não atual/);
assert.match(stale,/2026/);
assert.match(stale,/Teste \(01\) · 3 dias/);
assert.match(stale,/example\.invalid/);
assert.match(show({status:'aguardando',items:[]}),/Sem leitura externa válida/);
assert.match(show({status:'falha',items:[],history_storage:'indisponivel'}),/em disco indisponível/);
assert.doesNotMatch(show({status:'falha',last_valid:{...historical,items:[{name:'<script>',group:1,days:3}]}}),/<script>/);
console.log('5 verificacoes do historico no painel passaram');
