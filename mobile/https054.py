from pathlib import Path
import sys
root=Path(sys.argv[1])
java=root/'app/src/main/java/br/com/kiara/mobile'
(java/'ControlHttpsActivity.java').write_text(Path(sys.argv[2]).read_text(encoding='utf-8'),encoding='utf-8')
# Standalone test: do not ship the original local HTTP MainActivity.
for p in java.glob('*.java'):
    if p.name!='ControlHttpsActivity.java':p.unlink()
p=root/'app/build.gradle'
s=p.read_text()
assert "applicationId 'br.com.kiara.mobile'" in s
s=s.replace("applicationId 'br.com.kiara.mobile'","applicationId 'br.com.kiara.mobile.httpslab'")
import re
s,n=re.subn(r'versionCode \d+', 'versionCode 6', s)
assert n==1
s,n=re.subn(r"versionName '[^']+'","versionName '0.5.4-https-ensaio'",s)
assert n==1
p.write_text(s)
p=root/'app/src/main/AndroidManifest.xml'
p.write_text("""<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET"/>
    <application android:label="Kiara HTTPS Ensaio" android:allowBackup="false" android:usesCleartextTraffic="false" android:theme="@android:style/Theme.Material.NoActionBar">
        <activity android:name="br.com.kiara.mobile.ControlHttpsActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>
    </application>
</manifest>""",encoding='utf-8')
