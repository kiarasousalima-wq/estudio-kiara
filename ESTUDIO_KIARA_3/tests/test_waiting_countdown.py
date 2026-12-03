import subprocess
from pathlib import Path
import unittest

class WaitingCountdownTests(unittest.TestCase):
 def test_waiting_mode_counts_nearest_draw_even_inside_opening_window(self):
  script=Path(__file__).resolve().parents[1]/'kiara3/static/live.js'
  harness=r'''
const vm=require('vm'),fs=require('fs'),assert=require('assert/strict');const els={};
const ctx={Intl,Date,console,AbortController,setTimeout(){return 1},clearTimeout(){},setInterval(){},fetch(){return new Promise(()=>{})},document:{getElementById(id){return els[id]??={textContent:'',innerHTML:'',querySelector(){return null}}}}};vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);
const event=(game,time)=>({game,label:game+' '+time,draw_at:'2026-11-29T'+time+':00-03:00'});
const rio=event('rio','11:00'),look=event('look','11:20'),canceled={...event('federal','10:57'),canceled_at:'2026-11-29T10:50:00-03:00'};
const s={now:'2026-11-29T10:55:00-03:00',screen_mode:'waiting',focus_game:'auto',events:[look,rio,canceled],historical_results:[],external_rankings:{},top5:{},presentation:{phase:'resultados',events:[rio],next:look}};
ctx.render(s);let html=els['live-content'].innerHTML;assert.match(html,/RIO/);assert.match(html,/00:05:00/);assert.doesNotMatch(html,/00:25:00/);
ctx.render({...s,now:'2026-11-29T11:01:00-03:00'});html=els['live-content'].innerHTML;assert.match(html,/LOOK/);assert.match(html,/00:19:00/);
ctx.render({...s,events:[],presentation:{phase:'espera',events:[],next:look}});assert.match(els['live-content'].innerHTML,/00:25:00/);
ctx.render({...s,events:[],presentation:{phase:'espera',events:[],next:null}});assert.match(els['live-content'].innerHTML,/Aguardando a próxima extração/);
'''
  result=subprocess.run(['node','-e',harness,str(script)],capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)
