"""Isolated candidate after fullquery08.py. Preserve native query code and media."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);src=Path(__file__).parent
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
anchor='        Button waitMedia=button("Importar Kiara • espera");'
assert s.count(anchor)==1
s=s.replace(anchor,'        Button lab=button("Pareamento seguro • ensaio");settings.addView(lab);lab.setOnClickListener(v->startActivity(new android.content.Intent(this,PairingLabActivity.class)));\n'+anchor,1)
s=s.replace('MOBILE 0.8  •  CONSULTA NATIVA','MOBILE 0.9  •  ENSAIO DE PAREAMENTO')
p.write_text(s,encoding='utf-8')
for f in ('NativeTlsClient.java','SecurePairingStore.java','NativePairingSession.java','PairingLabActivity.java'):
    (p.parent/f).write_text((src/f).read_text(encoding='utf-8'),encoding='utf-8')
test=root/'app/src/androidTest/java/br/com/kiara/mobile';test.mkdir(parents=True,exist_ok=True)
(test/'SecurePairingInstrument.java').write_text((src/'SecurePairingInstrument.java').read_text(encoding='utf-8'),encoding='utf-8')
p=root/'app/build.gradle';s=p.read_text()
assert "applicationId 'br.com.kiara.mobile.fullquery'" in s and 'versionCode 8' in s
s=s.replace("applicationId 'br.com.kiara.mobile.fullquery'","applicationId 'br.com.kiara.mobile.pairinglab'").replace('versionCode 8','versionCode 9').replace("versionName '0.8-consulta-ensaio'","versionName '0.9-pareamento-ensaio'\n        testInstrumentationRunner 'br.com.kiara.mobile.SecurePairingInstrument'")
p.write_text(s)
p=root/'app/src/main/AndroidManifest.xml';s=p.read_text();assert 'android:allowBackup="false"' in s and s.count('</application>')==1
s=s.replace('Kiara Mobile Consulta','Kiara Pareamento Ensaio').replace('</application>','    <activity android:name="br.com.kiara.mobile.PairingLabActivity" android:exported="false"/>\n    </application>')
p.write_text(s,encoding='utf-8')
