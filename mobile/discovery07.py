"""Apply after lan06.py. No production changes."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if s.count(old)!=1:raise RuntimeError('Anchor: '+old[:100])
    s=s.replace(old,new,1)
replace('MOBILE 0.6  •  APK NATIVO WI-FI','MOBILE 0.7  •  DESCOBERTA WI-FI')
replace('endpoint=LanEndpoint.BASE;','endpoint=LanEndpoint.BASE;') if False else None
replace('        endpoint=LanEndpoint.BASE;','        endpoint=getPreferences(0).getString("lan07-endpoint",LanEndpoint.BASE);\n        try{endpoint=LanDiscovery.base(endpoint);}catch(Exception e){endpoint=LanEndpoint.BASE;}')
replace('return LanEndpoint.validate(value);','return LanDiscovery.base(value);')
replace('getPreferences(0).edit().putString("endpoint",endpoint).apply();','getPreferences(0).edit().putString("lan07-endpoint",endpoint).apply();')
replace('JSONObject data=null;String problem="";try{data=getState(base);}','JSONObject data=null;String problem="",selected=base;try{WifiLan.Result answer=WifiLan.query(getApplicationContext(),base);data=getState(answer.payload);selected=answer.base;}')
replace('final String error=problem;final JSONObject result=data;','final String error=problem,connectedBase=selected;final JSONObject result=data;')
replace('if(result!=null){latest=result;','if(result!=null){endpoint=connectedBase;address.setText(endpoint);getPreferences(0).edit().putString("lan07-endpoint",endpoint).apply();latest=result;')
replace('static JSONObject getState(String base)throws Exception {\n        String payload=LanEndpoint.read(base);','static JSONObject getState(String payload)throws Exception {')
replace('e.getMessage().matches("HTTP (403|503|404)")','e.getMessage().matches("HTTP (403|503|404)|Conecte ao Wi-Fi local|Mais de um Kiara encontrado|Kiara não localizado no Wi-Fi|Mais de uma rede Wi-Fi local")')
p.write_text(s,encoding='utf-8')
for file in ('LanDiscovery.java','WifiLan.java'):
    (p.parent/file).write_text(Path(__file__).with_name(file).read_text(encoding='utf-8'),encoding='utf-8')
# Old transport class is retained only as a compile-time constant, not used for requests.
(p.parent/'LanEndpoint.java').write_text('package br.com.kiara.mobile; final class LanEndpoint { static final String BASE=LanDiscovery.DEFAULT; }',encoding='utf-8')
p=root/'app/build.gradle'
s=p.read_text()
assert "applicationId 'br.com.kiara.mobile.lan'" in s
p.write_text(s.replace("applicationId 'br.com.kiara.mobile.lan'","applicationId 'br.com.kiara.mobile.discovery'").replace('versionCode 6','versionCode 7').replace("versionName '0.6-lan-consulta'","versionName '0.7-descoberta-ensaio'"))
p=root/'app/src/main/AndroidManifest.xml'
s=p.read_text().replace('Kiara Mobile Wi-Fi','Kiara Wi-Fi Descoberta')
s=s.replace('<uses-permission android:name="android.permission.INTERNET" />','<uses-permission android:name="android.permission.INTERNET" />\n    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />')
p.write_text(s,encoding='utf-8')
# Dynamic IPv4 cannot be predeclared. All requests go through WifiLan.read,
# which requires private IPv4, fixed port, actual Wi-Fi network and same subnet.
p=root/'app/src/main/res/xml/network_security_config.xml'
p.write_text('<network-security-config><base-config cleartextTrafficPermitted="true"/></network-security-config>\n',encoding='utf-8')
