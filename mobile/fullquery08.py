"""Build on the 0.7 candidate, restore 0.4 native renderer using filtered schema 1."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);original=Path(sys.argv[2]).read_text(encoding='utf-8')
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if s.count(old)!=1:raise RuntimeError('Anchor: '+old[:90])
    s=s.replace(old,new,1)
replace('MOBILE 0.7  •  DESCOBERTA WI-FI','MOBILE 0.8  •  CONSULTA NATIVA')
replace('private void render(){','private void renderSummary(){')
replace('    static JSONObject getState(String payload)throws Exception {\n        JSONObject raw=new JSONObject(payload);','''    static JSONObject getState(String payload)throws Exception {
        JSONObject raw=new JSONObject(payload);
        if(raw.has("schema")){
            if(!(raw.opt("schema") instanceof Integer)||raw.getInt("schema")!=1
              ||!Boolean.TRUE.equals(raw.opt("connected"))||!"4.2.1".equals(raw.optString("version"))
              ||!(raw.opt("hold") instanceof Boolean)||!(raw.opt("publishing") instanceof Boolean))
                throw new JSONException("Resposta incompatível");
            JSONObject p=raw.optJSONObject("presentation");
            JSONArray a=p==null?null:p.optJSONArray("events"), h=raw.optJSONArray("historical_results");
            String phase=raw.optString("phase");
            if(p==null||a==null||h==null||a.length()>100||h.length()>60||!phase.matches("espera|resultados|emergencia|encerrada")||!phase.equals(p.optString("phase"))||!raw.optString("now").matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+-][0-9]{2}:[0-9]{2}"))
                throw new JSONException("Apresentação incompatível");
            JSONObject safe=new JSONObject();
            boolean hold=raw.getBoolean("hold")||phase.equals("emergencia"), publishing=raw.getBoolean("publishing");
            safe.put("schema",1);safe.put("version","4.2.1");safe.put("now",raw.getString("now"));safe.put("hold",hold);safe.put("publishing",publishing);
            JSONObject view=new JSONObject().put("phase",hold?"emergencia":phase).put("events",new JSONArray()).put("next",JSONObject.NULL);
            JSONArray history=new JSONArray();
            if(!hold){
                JSONArray events=new JSONArray();
                for(int i=0;i<a.length();i++){JSONObject e=MobileProjection.event(a.optJSONObject(i),publishing,false,false);if(e!=null)events.put(e);}
                view.put("events",events);JSONObject next=MobileProjection.event(p.optJSONObject("next"),false,false,true);
                if(next!=null)view.put("next",next);
                if(publishing)for(int i=0;i<h.length();i++){JSONObject e=MobileProjection.event(h.optJSONObject(i),true,true,false);if(e!=null)history.put(e);}
            }
            safe.put("presentation",view);safe.put("historical_results",history);
            for(String k:new String[]{"coordinator","backup","obs_sync"}){
                String v=raw.optString(k,"desconhecido");
                if(!v.matches("ok|falha|aguardando|iniciando|desativado|desconectado|manual|retomando|falha_manual|manual_pendente|desconhecido"))v="desconhecido";
                safe.put(k,new JSONObject().put("status",v));
            }
            return safe;
        }''')
render=original[original.index('    private void render(){'):original.rindex('}')]
render=render.replace('        updateCharacter();','        if(latest==null||latest.optInt("schema",0)!=1){renderSummary();return;}\n        updateCharacter();',1)
render=render.replace('            if(latest.optBoolean("hold",false))','            card("Publicação",latest.optBoolean("publishing")?"Habilitada":"Desabilitada");\n            if(latest.optBoolean("hold",false))',1)
render=render.replace('        }else if(tab==1){','        }else if(tab==1){\n            if(latest.optBoolean("hold",false)||!latest.optBoolean("publishing",false)){card("Histórico indisponível","Publicação pausada ou desabilitada.");return;}',1)
s=s[:s.rindex('}')]+render+'}\n'
p.write_text(s,encoding='utf-8')
p.parent.joinpath('MobileProjection.java').write_text(Path(__file__).with_name('MobileProjection.java').read_text(encoding='utf-8'),encoding='utf-8')
p=p.parent/'WifiLan.java';s=p.read_text(encoding='utf-8')
replace('    static String read(Link l,String input)throws IOException{','''    static String read(Link l,String input)throws IOException{
        try{return readPath(l,input,"/api/mobile/state",262144);}
        catch(FileNotFoundException e){return readPath(l,input,"/api/resumo",16384);}
    }
    static String readPath(Link l,String input,String path,int limit)throws IOException{
        if(!path.equals("/api/mobile/state")&&!path.equals("/api/resumo"))throw new IOException("Rota não autorizada");''')
replace('new URL(base+"/api/resumo")','new URL(base+path)')
replace('int code=c.getResponseCode();if(code!=200)','int code=c.getResponseCode();if(code==404)throw new FileNotFoundException("HTTP 404");if(code!=200)')
replace('out.size()+n>16384','out.size()+n>limit')
p.write_text(s,encoding='utf-8')
p=root/'app/build.gradle';s=p.read_text();assert "applicationId 'br.com.kiara.mobile.discovery'" in s
p.write_text(s.replace("applicationId 'br.com.kiara.mobile.discovery'","applicationId 'br.com.kiara.mobile.fullquery'").replace('versionCode 7','versionCode 8').replace("versionName '0.7-descoberta-ensaio'","versionName '0.8-consulta-ensaio'"))
p=root/'app/src/main/AndroidManifest.xml';p.write_text(p.read_text().replace('Kiara Wi-Fi Descoberta','Kiara Mobile Consulta'),encoding='utf-8')
