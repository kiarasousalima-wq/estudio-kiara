from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
old='MOBILE 0.4  •  PERSONAGEM ORIGINAL'
assert s.count(old)==1
s=s.replace(old,'MOBILE 0.5.3  •  ENSAIO ADMINISTRATIVO')
old='LinearLayout nav=new LinearLayout(this);nav.setPadding'
assert s.count(old)==1
s=s.replace(old,'Button lab=button("Central administrativa • ENSAIO");root.addView(lab);lab.setOnClickListener(v->startActivity(new android.content.Intent(this,ControlLabActivity.class)));\n        '+old)
p.write_text(s,encoding='utf-8')
p.with_name('ControlLabActivity.java').write_text(Path(sys.argv[2]).read_text(encoding='utf-8'),encoding='utf-8')
p=root/'app/build.gradle'
s=p.read_text()
assert "applicationId 'br.com.kiara.mobile.character'" in s
s=s.replace("applicationId 'br.com.kiara.mobile.character'","applicationId 'br.com.kiara.mobile.controllab'").replace('versionCode 4','versionCode 5').replace("versionName '0.4-personagem'","versionName '0.5.3-ensaio'")
p.write_text(s)
p=root/'app/src/main/AndroidManifest.xml'
s=p.read_text().replace('Kiara Mobile 0.4','Kiara Mobile 0.5.3')
assert s.count('</application>')==1
s=s.replace('</application>','<activity android:name="br.com.kiara.mobile.ControlLabActivity" android:exported="false"/></application>')
p.write_text(s,encoding='utf-8')
