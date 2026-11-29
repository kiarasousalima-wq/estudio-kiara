import shutil
import subprocess
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / 'kiara3/static/production_tools.js'

# Run the shipped script. Only browser APIs are supplied by this Node harness.
HARNESS = r'''
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const code=fs.readFileSync(process.argv[1],'utf8');
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function world(){
 const settings={
  layout:{theme:'neon',fontScale:1,glow:1,mascot:{visible:true,x:0,y:0},ranking:{visible:true},ticker:{visible:true}},
  audio:{enabled:true,track:'a'.repeat(32)+'.wav',volume:.2,loop:true,effects:true,effectsVolume:.4}
 };
 const stored=new Map();
 const localStorage={getItem:key=>stored.get(key)??null,setItem:(key,value)=>stored.set(key,String(value)),removeItem:key=>stored.delete(key)};
 function tab(id,preview=false){
  const state={emergency:false,closing:false,media:[],music:[],events:{},nodes:new Map(),observer:null,refresh:null,blockedPlay:false,rejectPlay:null};
  const stage={dataset:{},classList:{add(){},toggle(){}},style:{setProperty(){}}};
  class Audio{
   constructor(){this.paused=true;this.currentTime=0;this.handlers={};this.plays=0;state.music.push(this);}
   addEventListener(name,fn){this.handlers[name]=fn;}
   play(){this.plays++;if(state.blockedPlay)return new Promise((resolve,reject)=>state.rejectPlay=reject);this.paused=false;return Promise.resolve();}
   pause(){this.paused=true;}
  }
  const document={
   querySelector(selector){
    if(selector==='.studio-stage')return stage;
    if(selector==='.studio-emergency')return state.emergency?{}:null;
    if(selector==='.studio-closing-video')return state.closing?state.media[0]:null;
    return null;
   },
   querySelectorAll:()=>state.media,
   body:{append:node=>state.nodes.set(node.id,node)},head:{append(){}},
   createElement(){return {events:{},addEventListener(name,fn){this.events[name]=fn;},remove(){state.nodes.delete(this.id);}};},
   getElementById:id=>state.nodes.get(id)??null
  };
  class MutationObserver{constructor(fn){state.observer=fn;}observe(){}}
  const context={
   document,Audio,MutationObserver,URLSearchParams,localStorage,Math,Date,
   crypto:{randomUUID:()=>id},parent:{},
   addEventListener:(name,fn)=>state.events[name]=fn,
   location:{origin:'http://localhost',search:preview?'?preview=1':''},
   fetch:async()=>({ok:true,json:async()=>JSON.parse(JSON.stringify(settings))}),
   setInterval:fn=>state.refresh=fn
  };
  context.window=context;
  vm.runInNewContext(code,context,{filename:'production_tools.js'});
  state.window=context;
  return state;
 }
 return {settings,localStorage,tab};
}
const video=()=>({muted:false,defaultMuted:false,paused:false,pause(){this.paused=true;}});
'''


@unittest.skipUnless(shutil.which('node'), 'Node não instalado')
class EmergencyAudioTests(unittest.TestCase):
    def run_browser_script(self, scenario):
        program = HARNESS + '\n(async()=>{\n' + scenario + r'''
})().catch(error=>{console.error(error);process.exitCode=1;});
'''
        result = subprocess.run(
            ['node', '-e', program, str(SCRIPT)], capture_output=True, text=True, timeout=10
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_emergency_pauses_music_immediately_and_resumes_from_same_position(self):
        self.run_browser_script(r'''
const {tab,localStorage}=world();
const owner=tab('owner'),other=tab('other'),preview=tab('preview',true);
await tick();
assert.equal(owner.music[0].paused,false);
assert.equal(other.music.length,0);
assert.equal(preview.music.length,0);
const music=owner.music[0];music.currentTime=42;
owner.emergency=true;
owner.window.KIARA_SYNC_AUDIO();
assert.equal(music.paused,true,'emergency left the owner music playing');
assert.equal(owner.window.KIARA_AUDIO_SETTINGS.effects,false,'emergency left bingo effects enabled');
assert.equal(JSON.parse(localStorage.getItem('kiara-live-audio-owner')).id,'owner','emergency released the audio lease');
owner.emergency=false;
owner.window.KIARA_SYNC_AUDIO();
other.window.KIARA_SYNC_AUDIO();preview.window.KIARA_SYNC_AUDIO();
assert.equal(owner.music.length,1,'emergency created another music player');
assert.equal(music.paused,false,'music did not resume after emergency');
assert.equal(music.currentTime,42,'emergency restarted the music');
assert.equal(owner.window.KIARA_AUDIO_SETTINGS.effects,true);
assert.equal(other.window.KIARA_AUDIO_SETTINGS.effects,false);
assert.equal(preview.window.KIARA_AUDIO_SETTINGS.effects,false);
assert.equal(other.music.length,0);assert.equal(preview.music.length,0);
''')

    def test_emergency_observer_mutes_media_across_owner_changes_and_preview(self):
        self.run_browser_script(r'''
const {tab,localStorage}=world();
const owner=tab('owner'),other=tab('other'),preview=tab('preview',true);
const tabs=[owner,other,preview];await tick();
for(const state of tabs){state.media.push(video());state.closing=true;state.window.KIARA_SYNC_AUDIO();}
assert.equal(owner.media[0].muted,false);
assert.equal(other.media[0].muted,true);assert.equal(preview.media[0].muted,true);
for(const state of tabs){state.emergency=true;state.observer();}
for(const state of tabs){
 assert.equal(state.media[0].muted,true,'emergency left a media element audible');
 assert.equal(state.media[0].defaultMuted,true);
 assert.equal(state.window.KIARA_AUDIO_SETTINGS.effects,false);
}
localStorage.setItem('kiara-live-audio-owner',JSON.stringify({id:'other',at:Date.now()}));
for(const state of tabs)state.events.storage({key:'kiara-live-audio-owner'});
assert.equal(other.media[0].muted,true,'new owner unmuted media during emergency');
for(const state of tabs){state.emergency=false;state.observer();}
assert.equal(owner.media[0].muted,true);assert.equal(other.media[0].muted,false);assert.equal(preview.media[0].muted,true);
assert.equal(owner.music[0].paused,true);
assert.equal(other.music.length,0,'closing video did not keep background music paused');
const removed=other.media.pop();other.closing=false;other.observer();
assert.equal(removed.muted,true);assert.equal(removed.paused,true);
assert.equal(other.music[0].paused,false,'new owner did not resume music after closing video removal');
''')

    def test_emergency_release_respects_music_toggle_and_finished_non_looping_track(self):
        self.run_browser_script(r'''
const {tab,settings}=world();const owner=tab('owner');await tick();
const music=owner.music[0];
owner.emergency=true;owner.observer();
assert.equal(music.paused,true,'DOM emergency did not pause music');
settings.audio.enabled=false;await owner.refresh();
owner.emergency=false;owner.observer();
assert.equal(music.paused,true,'emergency release ignored disabled music');
settings.audio.enabled=true;settings.audio.loop=false;await owner.refresh();
assert.equal(music.paused,false);
music.paused=true;music.handlers.ended();const plays=music.plays;
owner.emergency=true;owner.observer();owner.emergency=false;owner.observer();
assert.equal(music.paused,true,'emergency release restarted a finished non-looping track');
assert.equal(music.plays,plays);
''')

    def test_autoplay_failure_and_unlock_cannot_bypass_emergency(self):
        self.run_browser_script(r'''
{
 const {tab}=world();const owner=tab('owner');owner.blockedPlay=true;await tick();
 owner.emergency=true;owner.window.KIARA_SYNC_AUDIO();
 owner.rejectPlay(Error('autoplay blocked'));await tick();
 assert.equal(owner.nodes.has('production-unlock'),false,'late playback rejection recreated unlock during emergency');
 owner.blockedPlay=false;owner.emergency=false;owner.window.KIARA_SYNC_AUDIO();
 assert.equal(owner.music[0].paused,false,'late autoplay rejection prevented music from resuming');
}
{
 const {tab}=world();const owner=tab('owner');owner.blockedPlay=true;await tick();
 owner.rejectPlay(Error('autoplay blocked'));await tick();
 const button=owner.nodes.get('production-unlock');assert.ok(button);
 owner.emergency=true;owner.window.KIARA_SYNC_AUDIO();
 assert.equal(owner.nodes.has('production-unlock'),false);
 owner.blockedPlay=false;await button.events.click();
 assert.equal(owner.music[0].paused,true,'queued unlock click played music during emergency');
 owner.emergency=false;owner.window.KIARA_SYNC_AUDIO();
 assert.equal(owner.music[0].paused,false,'music failed to resume after blocked emergency');
}
''')


if __name__ == '__main__':
    unittest.main()
