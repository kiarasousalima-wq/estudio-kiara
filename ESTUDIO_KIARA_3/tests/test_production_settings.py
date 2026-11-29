import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kiara3.production_settings import ProductionSettings


class ProductionSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.settings = ProductionSettings(self.root)

    def test_changes_survive_restart_and_preserve_other_sections(self):
        self.settings.write({'layout': {'theme': 'glass', 'mascot': {'x': 4}}})
        self.settings.write({'audio': {'volume': 0.3, 'effects': False}})
        saved = ProductionSettings(self.root).read()
        self.assertEqual(saved['layout']['theme'], 'glass')
        self.assertEqual(saved['layout']['mascot']['x'], 4)
        self.assertEqual(saved['layout']['mascot']['y'], 0)
        self.assertEqual(saved['audio']['volume'], 0.3)
        saved['layout']['mascot']['x'] = 99
        self.assertEqual(self.settings.read()['layout']['mascot']['x'], 4)

    def test_invalid_values_do_not_replace_previous_settings(self):
        self.settings.write({'layout': {'theme': 'glass'}})
        for invalid in ({'layout': {'fontScale': 4}}, {'layout': {'glow': True}},
                        {'audio': {'effects': 'yes'}}, {'audio': {'track': '../../a.mp3'}},
                        {'layout': {'arbitraryCSS': 'url(foo)'}}, {'extra': True},
                        {'audio': {'volume': float('nan')}}, {'audio': {'volume': 10 ** 1000}}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.settings.write(invalid)
        self.assertEqual(self.settings.read()['layout']['theme'], 'glass')

    def test_concurrent_section_updates_write_complete_json(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda n: self.settings.write({'layout': {'glow': n / 10}}), range(10)))
        self.assertIn(json.loads((self.root / 'production.json').read_text())['layout']['glow'],
                      [n / 10 for n in range(10)])
        self.assertEqual(list(self.root.glob('production-*.tmp')), [])

    def test_corrupt_settings_are_quarantined_and_defaults_remain_editable(self):
        for raw in ('{', '{"layout":{"theme":"unsupported"}}'):
            (self.root / 'production.json').write_text(raw)
            restored = self.settings.read()
            self.assertEqual(restored['layout']['theme'], 'neon')
            backup = self.root / self.settings.last_recovery
            self.assertEqual(backup.read_text(), raw)
            self.settings.write({'layout': {'theme': 'glass'}})
            self.assertEqual(self.settings.read()['layout']['theme'], 'glass')
            self.assertEqual(backup.read_text(), raw)

    @unittest.skipUnless(shutil.which('node'), 'Node não instalado')
    def test_closing_video_uses_same_audio_owner_and_music_changes_immediately(self):
        script = Path(__file__).resolve().parents[1] / 'kiara3/static/production_tools.js'
        harness = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync(process.argv[1],'utf8');
const settings={layout:{theme:'neon',fontScale:1,glow:1,mascot:{visible:true,x:0,y:0},ranking:{visible:true},ticker:{visible:true}},audio:{enabled:true,track:'a'.repeat(32)+'.wav',volume:.2,loop:true,effects:true,effectsVolume:.4}};
let sharedValue=null;
const localStorage={getItem(){return sharedValue;},setItem(key,value){sharedValue=value;},removeItem(){sharedValue=null;}};
function tab(id,preview=false){
 const state={media:[],music:[],events:{},observer:null};
 const stage={dataset:{},classList:{add(){},toggle(){}},style:{setProperty(){}}};
 class Audio{constructor(){this.paused=true;state.music.push(this);}addEventListener(){}play(){this.paused=false;return Promise.resolve();}pause(){this.paused=true;}}
 const document={querySelector:s=>s==='.studio-stage'?stage:s==='.studio-closing-video'?state.media[0]:null,querySelectorAll:()=>state.media,body:{},createElement:()=>({}),head:{append(){}},getElementById:()=>null};
 const window={crypto:{randomUUID:()=>id},addEventListener:(name,fn)=>state.events[name]=fn,parent:{}};
 class MutationObserver{constructor(fn){state.observer=fn;}observe(){}}
 const context={window,document,Audio,MutationObserver,URLSearchParams,location:{origin:'http://localhost',search:preview?'?preview=1':''},localStorage,fetch:async()=>({ok:true,json:async()=>settings}),setInterval(){},Math,Date};
 vm.runInNewContext(code,context);state.window=window;return state;
}
const video=()=>({muted:true,defaultMuted:true,paused:false,pause(){this.paused=true;}});
(async()=>{
 const owner=tab('owner'),other=tab('other'),preview=tab('preview',true);await new Promise(r=>setImmediate(r));
 assert.equal(owner.music[0].paused,false);assert.equal(other.music.length,0);
 owner.media.push(video());other.media.push(video());preview.media.push(video());
 assert.equal(typeof owner.window.KIARA_SYNC_AUDIO,'function');
 owner.window.KIARA_SYNC_AUDIO();other.window.KIARA_SYNC_AUDIO();preview.window.KIARA_SYNC_AUDIO();
 assert.equal(owner.music[0].paused,true,'music overlaps closing video before polling');
 assert.equal(owner.media[0].muted,false);assert.equal(other.media[0].muted,true);assert.equal(preview.media[0].muted,true);
 // Ownership loss must silence video synchronously on a storage event.
 localStorage.setItem('',JSON.stringify({id:'other',at:Date.now()}));owner.events.storage({key:'kiara-live-audio-owner'});other.events.storage({key:'kiara-live-audio-owner'});
 assert.equal(owner.media[0].muted,true);assert.equal(other.media[0].muted,false);
 const removed=other.media.pop();other.observer();
 assert.equal(removed.muted,true);assert.equal(removed.paused,true);assert.equal(other.music[0].paused,false,'music did not resume when video was removed');
 // A DOM insertion also pauses music immediately without an explicit renderer call.
 other.media.push(video());other.observer();assert.equal(other.music[0].paused,true);assert.equal(other.media[0].muted,false);
})().catch(error=>{console.error(error);process.exitCode=1;});
'''
        result = subprocess.run(['node', '-e', harness, str(script)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_music_import_uses_generated_paths_and_validates_signature(self):
        wav = b'RIFF' + (36).to_bytes(4, 'little') + b'WAVEfmt ' + b'\0' * 40
        item = self.settings.import_music('minha música.wav', base64.b64encode(wav).decode())
        self.assertEqual(self.settings.music_path(item['id']).read_bytes(), wav)
        self.assertEqual(self.settings.music_list()['items'][0]['name'], 'minha música.wav')
        self.assertEqual(item['url'], '/media/music/' + item['id'])
        for name, payload in [('../../fora.wav', wav), ('arquivo.mp3', b'<html>'),
                              ('arquivo.exe', wav), ('x.ogg', b'OggS'), ('x.wav', b'')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.settings.import_music(name, base64.b64encode(payload).decode())
        with self.assertRaises(ValueError):
            self.settings.music_path('../production.json')
        with self.assertRaises(ValueError):
            self.settings.import_music('x.mp3', 'not-base64!')

    @unittest.skipUnless(shutil.which('node'), 'Node não instalado')
    def test_live_player_does_not_restart_non_looping_music_or_leak_players(self):
        script = Path(__file__).resolve().parents[1] / 'kiara3/static/production_tools.js'
        harness = r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const code=fs.readFileSync(process.argv[1],'utf8');
async function check(preview){
 let interval,created=0,plays=0,events={},elements=[],fetches=[];
 const stage={dataset:{},classList:{add(){},toggle(){}},style:{setProperty(){}}};
 const audio={enabled:true,track:'a'.repeat(32)+'.wav',volume:.2,loop:false,effects:true,effectsVolume:.4};
 const settings={layout:{theme:'neon',fontScale:1,glow:1,mascot:{visible:true,x:0,y:0},ranking:{visible:true},ticker:{visible:true}},audio};
 class Audio{constructor(){created++;this.paused=true;this.handlers={};elements.push(this);}addEventListener(k,fn){this.handlers[k]=fn;}play(){plays++;this.paused=false;return Promise.resolve();}pause(){this.paused=true;}}
 const video={muted:false,defaultMuted:false};
 const document={querySelector:s=>s==='.studio-stage'?stage:null,querySelectorAll:()=>[video],body:{},createElement:()=>({}),head:{append(){}},getElementById:()=>null};
 const window={crypto:{randomUUID:()=>preview?'preview':'live'},addEventListener:(k,fn)=>events[k]=fn,parent:{}};
 const localStorage={value:null,getItem(){return this.value;},setItem(k,v){this.value=v;},removeItem(){this.value=null;}};
 const context={window,document,Audio,URLSearchParams,location:{origin:'http://localhost',search:preview?'?preview=1':''},localStorage,fetch:async(path,opts)=>{fetches.push([path,opts]);return {ok:true,json:async()=>settings};},setInterval:fn=>interval=fn,Math,Date};
 vm.runInNewContext(code,context);await new Promise(r=>setImmediate(r));
 if(preview){assert.equal(video.muted,true,'preview closing video was audible');assert.equal(created,0);assert.equal(window.KIARA_AUDIO_SETTINGS.effects,false);events.message({origin:'http://localhost',source:window.parent,data:{type:'kiara-production-preview',layout:{...settings.layout,theme:'glass'}}});assert.equal(stage.dataset.productionTheme,'glass');assert.equal(fetches.length,1);}
 else{assert.equal(created,1);assert.equal(plays,1);elements[0].paused=true;elements[0].ended=true;if(elements[0].handlers.ended)elements[0].handlers.ended();await interval();await interval();assert.equal(created,1);assert.equal(plays,1,'non-looping track was restarted');assert.equal(window.KIARA_AUDIO_SETTINGS.volume,.4);}
}
check(false).then(()=>check(true)).catch(error=>{console.error(error);process.exitCode=1;});
'''
        result = subprocess.run(['node', '-e', harness, str(script)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
