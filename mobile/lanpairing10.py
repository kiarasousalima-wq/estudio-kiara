"""Apply after pairing09.py, isolated 0.10 candidate."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=Path(__file__).parent
java=root/'app/src/main/java/br/com/kiara/mobile'
def patch(path,pairs):
    s=path.read_text(encoding='utf-8')
    for old,new in pairs:
        if s.count(old)!=1:raise RuntimeError('anchor: '+old[:90])
        s=s.replace(old,new,1)
    path.write_text(s,encoding='utf-8')
for f in ('PairingPayload.java','LanTlsClient.java','LanPairingSession.java'):
    (java/f).write_text((src/f).read_text(encoding='utf-8'),encoding='utf-8')
patch(java/'SecurePairingStore.java',[
    ('final int port;','final String host;'),
    ('Identity(int port,String pin,String token){','Identity(String host,String pin,String token){'),
    ('if(port<1024||port>65535||pin==null','if(pin==null'),
    ('this.port=port;this.pin=pin;this.token=token;','this.host=PairingPayload.privateHost(host);this.pin=pin;this.token=token;'),
    ('.put("v",1).put("port",id.port)','.put("v",2).put("host",id.host)'),
    ('j.getInt("v")!=1||!(j.opt("port") instanceof Integer)','j.getInt("v")!=2||!(j.opt("host") instanceof String)'),
    ('new Identity(j.getInt("port"),j.getString("pin"),j.getString("token"))','new Identity(j.getString("host"),j.getString("pin"),j.getString("token"))'),
])
# Old loopback-only classes and test instrumentation are not in this separate candidate.
(java/'NativePairingSession.java').unlink()
(java/'NativeTlsClient.java').unlink()
test=root/'app/src/androidTest/java/br/com/kiara/mobile/SecurePairingInstrument.java'
test.unlink()
patch(java/'PairingLabActivity.java',[
    ('private EditText port,pin,code;','private EditText code;'),
    ('private NativePairingSession session;','private LanPairingSession session;'),
    ('new NativePairingSession(getApplicationContext())','new LanPairingSession(getApplicationContext())'),
    ('Somente laboratório local. Nenhum comando na transmissão.','Ensaio Wi-Fi criptografado. Nenhum comando na transmissão.'),
    ('        port=field(box,"Porta do ensaio",InputType.TYPE_CLASS_NUMBER);\n        pin=field(box,"Identidade do certificado",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);\n        code=field(box,"Código de pareamento",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);','        code=field(box,"Cole o código único exibido no PC",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);'),
    ('                final int p=Integer.parseInt(port.getText().toString().trim());\n                final String f=pin.getText().toString().trim(),c=code.getText().toString().trim();\n                code.setText("");pin.setText("");port.setText("");\n                run(()->{session.pair(p,f,c);return "Pareamento salvo. Consulte o ensaio.";});','                final String c=code.getText().toString().trim();PairingPayload.parse(c);\n                code.setText("");\n                run(()->{session.pair(c);return "Pareamento salvo. Consulte o ensaio.";});'),
    ('port.setEnabled(!busy&&!paired);pin.setEnabled(!busy&&!paired);',''),
    ('code.setText("");pin.setText("");port.setText("");super.onStop();','code.setText("");super.onStop();'),
])
patch(java/'MainActivity.java',[('MOBILE 0.9  •  ENSAIO DE PAREAMENTO','MOBILE 0.10  •  PAREAMENTO WI-FI')])
patch(root/'app/build.gradle',[
    ("applicationId 'br.com.kiara.mobile.pairinglab'","applicationId 'br.com.kiara.mobile.lanpairing'"),
    ('versionCode 9','versionCode 10'),
    ("versionName '0.9-pareamento-ensaio'","versionName '0.10-pareamento-wifi-ensaio'"),
    ("\n        testInstrumentationRunner 'br.com.kiara.mobile.SecurePairingInstrument'",''),
])
patch(root/'app/src/main/AndroidManifest.xml',[('Kiara Pareamento Ensaio','Kiara Pareamento Wi-Fi')])
