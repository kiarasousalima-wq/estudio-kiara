from pathlib import Path
import subprocess
import unittest

class BingoSoundPauseTests(unittest.TestCase):
 def test_emergency_stops_effect_that_was_already_playing(self):
  script=Path(__file__).resolve().parents[1]/'kiara3/static/live.js'
  harness=r'''
const vm=require('vm'),fs=require('fs'),assert=require('assert/strict'),els={},sounds=[];
class Audio{constructor(){this.paused=true;sounds.push(this);}play(){this.paused=false;return Promise.resolve();}pause(){this.paused=true;}}
const ctx={Intl,Date,console,Audio,KIARA_AUDIO_SETTINGS:{effects:true,volume:.4},AbortController,setTimeout(){return 1},clearTimeout(){},setInterval(){},fetch(){return new Promise(()=>{})},document:{getElementById(id){return els[id]??={textContent:'',innerHTML:'',querySelector(){return null}}}}};vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);
const state={now:'2026-11-29T10:00:00-03:00',screen_mode:'results',focus_game:'rio',events:[],historical_results:[],external_rankings:{},top5:{},presentation:{phase:'espera',events:[],next:null},palpites:[]};ctx.render(state);
const batch={bingo:true,visible:true,event_id:'ensaio',revision:'1',game:'rio',label:'PTM',draw_at:state.now,items:[{kind:'milhar',value:'0001',status:'BINGO',bingo:true}]};ctx.render({...state,palpites:[batch]});assert.equal(sounds.length,1);assert.equal(sounds[0].paused,false);
ctx.render({...state,hold:true,presentation:{...state.presentation,phase:'emergencia'}});assert.equal(sounds[0].paused,true,'Bingo remained audible after emergency');
'''
  result=subprocess.run(['node','-e',harness,str(script)],capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stdout+result.stderr)
