"""Build native LAN candidate on top of the untouched 0.4 character sources."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if s.count(old)!=1:raise RuntimeError('Anchor: '+old[:100])
    s=s.replace(old,new,1)

replace('private String endpoint = "http://127.0.0.1:8790";','private String endpoint = LanEndpoint.BASE;')
replace('endpoint=getPreferences(0).getString("endpoint",endpoint);','endpoint=LanEndpoint.BASE;')
replace('MOBILE 0.4  •  PERSONAGEM ORIGINAL','MOBILE 0.6  •  APK NATIVO WI-FI')
replace('settings.setVisibility(getPreferences(0).contains("endpoint")?View.GONE:View.VISIBLE);','settings.setVisibility(View.GONE);')
replace('address.setHint("Endereço HTTPS do servidor");','address.setHint("Endereço local do Kiara");address.setEnabled(false);')
replace('Endereço inválido: use HTTPS ou USB local.','Endereço local inválido.')
replace('private final Runnable tick = new Runnable(){ public void run(){ if(active){ refresh(); handler.postDelayed(this, 1500); } }};', 'private final Runnable tick = new Runnable(){ public void run(){ if(active){ refresh(); handler.postDelayed(this, 5000); } }};')
start=s.index('    static String validate(')
end=s.index('    @Override protected void onStart()',start)
s=s[:start]+'''    static String validate(String value) throws Exception {return LanEndpoint.validate(value);}
'''+s[end:]
replace('Endereço não encontrado: verifique Tailscale','Endereço local indisponível')
replace('Verifique a ponte e o Tailscale','Abra o Kiara e Kiara Web no PC; confira o Wi-Fi')
replace('if(!active||g!=generation)return;','if(!active||g!=generation){if(active)refresh();return;}')
start=s.index('    static JSONObject getState(')
end=s.index('    private static String str(',start)
s=s[:start]+'''    static JSONObject getState(String base)throws Exception {
        String payload=LanEndpoint.read(base);
        JSONObject raw=new JSONObject(payload);
        if(!Boolean.TRUE.equals(raw.opt("connected"))||!"4.2.1".equals(raw.optString("version"))
            ||!(raw.opt("hold") instanceof Boolean)||!(raw.opt("publishing") instanceof Boolean))
            throw new JSONException("Resposta incompatível");
        String phase=raw.optString("phase");
        if(!phase.matches("espera|resultados|emergencia|encerrada|desconhecido"))throw new JSONException("Fase incompatível");
        if(raw.getBoolean("hold"))phase="emergencia";
        JSONObject state=new JSONObject();
        state.put("version","4.2.1");state.put("hold",raw.getBoolean("hold"));state.put("publishing",raw.getBoolean("publishing"));
        state.put("presentation",new JSONObject().put("phase",phase));
        for(String k:new String[]{"coordinator","backup","obs_sync"}){
            String v=raw.optString(k,"desconhecido");
            if(!v.matches("ok|falha|aguardando|iniciando|desativado|desconectado|manual|retomando|falha_manual|manual_pendente|desconhecido"))v="desconhecido";
            state.put(k,new JSONObject().put("status",v));
        }
        return state;
    }
'''+s[end:]
start=s.index('    private void render(){')
s=s[:start]+'''    private void render(){
        updateCharacter();
        body.removeAllViews();
        if(latest==null){card("Conexão indisponível","Abra o Kiara 4.2.1 e o Kiara Web no PC. Use o mesmo Wi-Fi. Nenhum dado antigo será mostrado.");return;}
        JSONObject p=latest.optJSONObject("presentation");
        if(tab==0){
            card("Situação da transmissão",friendly(str(p,"phase")));
            card("Publicação",latest.optBoolean("publishing")?"Habilitada":"Desabilitada");
            card("Emergência",latest.optBoolean("hold")?"Ativa":"Inativa");
            card("Consulta local","Conectado ao Kiara Web. Esta versão recebe somente o resumo; não recebe os prêmios nem envia comandos.");
        }else if(tab==1){
            card("Histórico","O serviço local aprovado fornece somente o resumo. Histórico não disponível nesta conexão.");
        }else{
            card("Servidor","Kiara "+str(latest,"version")+"\\nWi-Fi local • leitura");
            for(String k:new String[]{"coordinator","backup","obs_sync"}){
                card(k.equals("coordinator")?"Coordenação":k.equals("backup")?"Backup":"Sincronização OBS",str(latest.optJSONObject(k),"status"));
            }
        }
    }
}
'''
p.write_text(s,encoding='utf-8')
p=root/'app/build.gradle'
s=p.read_text()
assert "applicationId 'br.com.kiara.mobile.character'" in s and 'versionCode 4' in s
p.write_text(s.replace("applicationId 'br.com.kiara.mobile.character'","applicationId 'br.com.kiara.mobile.lan'").replace('versionCode 4','versionCode 6').replace("versionName '0.4-personagem'","versionName '0.6-lan-consulta'"))
p=root/'app/src/main/AndroidManifest.xml'
p.write_text(p.read_text().replace('Kiara Mobile 0.4','Kiara Mobile Wi-Fi'),encoding='utf-8')
p=root/'app/src/main/res/xml/network_security_config.xml'
p.write_text('<network-security-config>\\n  <base-config cleartextTrafficPermitted="false"/>\\n  <domain-config cleartextTrafficPermitted="true"><domain includeSubdomains="false">192.168.0.3</domain></domain-config>\\n</network-security-config>\\n'.replace('\\n','\n'),encoding='utf-8')
p=root/'app/src/main/java/br/com/kiara/mobile/LanEndpoint.java'
p.write_text(Path(__file__).with_name('LanEndpoint.java').read_text(encoding='utf-8'),encoding='utf-8')
