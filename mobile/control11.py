"""Apply after lanpairing10.py, separate APK; no real command support."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
java=root/'app/src/main/java/br/com/kiara/mobile'
def patch(path,pairs):
    s=path.read_text(encoding='utf-8')
    for old,new in pairs:
        if s.count(old)!=1:raise RuntimeError('anchor: '+old[:100])
        s=s.replace(old,new,1)
    path.write_text(s,encoding='utf-8')
patch(java/'LanTlsClient.java',[
    ('/** Native Java TLS client proof, loopback only. No Android UI or production commands. */','/** Pinned Wi-Fi transport; only the isolated emergency simulation is supported. */'),
    ('    private static String line(InputStream in)throws IOException{', '''    Reply prepareEmergency(String token)throws Exception{
        return request("/api/controle/preparar",credential(token),"{\\"action\\":\\"ativar_emergencia\\"}");
    }
    Reply confirmEmergency(String token,String ticket)throws Exception{
        if(ticket==null||!ticket.matches("[A-Za-z0-9_-]{32}"))throw new IllegalArgumentException("invalid ticket");
        return request("/api/controle/confirmar",credential(token),"{\\"action\\":\\"ativar_emergencia\\",\\"confirmation\\":\\""+ticket+"\\"}");
    }
    private static String line(InputStream in)throws IOException{'''),
])
patch(java/'LanPairingSession.java',[
    ('    void forgetLocal()throws Exception{synchronized(LOCK){store.forgetLocal();}}','''    interface Proceed {boolean allowed();}
    String simulateEmergency(Proceed proceed)throws Exception{
        synchronized(LOCK){
            SecurePairingStore.Identity id=store.load();
            if(id==null)throw new IOException("Pareamento necessário");
            LanTlsClient client=new LanTlsClient(context,id.host,id.pin);
            if(!proceed.allowed())return "Ensaio cancelado.";
            if(state())return "Emergência simulada já ativa.";
            if(!proceed.allowed())return "Ensaio cancelado.";
            LanTlsClient.Reply prep=client.prepareEmergency(id.token);
            if(prep.status==404)return "Controle simulado desabilitado no computador.";
            if(prep.status!=200)return "Preparação recusada. Nenhum comando confirmado.";
            JSONObject response=new JSONObject(prep.body);
            Object ticket=response.opt("confirmation"),ttl=response.opt("expires_in");
            if(!(ticket instanceof String)||!((String)ticket).matches("[A-Za-z0-9_-]{32}")||!(ttl instanceof Integer)||((Integer)ttl)!=30)
                return "Preparação inválida. Nenhum comando confirmado.";
            if(!proceed.allowed())return "Ensaio cancelado.";
            try{
                LanTlsClient.Reply confirmed=client.confirmEmergency(id.token,(String)ticket);
                if(confirmed.status==409)return "Confirmação vencida ou inválida.";
                if(confirmed.status==403||confirmed.status==404)return "Controle recusado.";
                if(confirmed.status==200&&"verificado".equals(new JSONObject(confirmed.body).optString("status"))&&state())
                    return "Emergência simulada verificada.";
            }catch(Exception uncertain){/* No command retry, including readback failure. */}
            return "Resultado incerto. Consulte o ensaio; não reenvie.";
        }
    }
    void forgetLocal()throws Exception{synchronized(LOCK){store.forgetLocal();}}'''),
])
patch(java/'PairingLabActivity.java',[
    ('private Button pair,read,forget;','private Button pair,read,forget,emergency;'),
    ('private boolean busy,active;','private boolean busy;\\n    private volatile boolean active;'),
    ('private int epoch;','private volatile int epoch;'),
    ('status=label("");box.addView(status);','emergency=button(box,"Simular emergência");\\n        status=label("");box.addView(status);'),
    ('        forget.setOnClickListener','''        emergency.setOnClickListener(v->{
            if(!active||busy||!session.paired())return;
            final int dialogEpoch=epoch;
            new android.app.AlertDialog.Builder(this)
                .setTitle("Somente simulação")
                .setMessage("Ativar a emergência no servidor de ensaio? O Kiara principal e o OBS não serão alterados.")
                .setNegativeButton("Cancelar",null)
                .setPositiveButton("Simular",(d,w)->{
                    if(!active||busy||epoch!=dialogEpoch)return;
                    final int expected=epoch+1;
                    run(()->session.simulateEmergency(()->active&&epoch==expected));
                }).show();
        });
        forget.setOnClickListener'''),
    ('forget.setEnabled(!busy&&paired);','forget.setEnabled(!busy&&paired);emergency.setEnabled(!busy&&paired);'),
])
# Convert only the two explicitly inserted escaped line breaks into physical newlines.
p=java/'PairingLabActivity.java'
s=p.read_text(encoding='utf-8').replace('busy;\\n    private volatile','busy;\n    private volatile').replace('emergência");\\n        status','emergência");\n        status')
p.write_text(s,encoding='utf-8')
patch(java/'MainActivity.java',[('MOBILE 0.10  •  PAREAMENTO WI-FI','MOBILE 0.11  •  CONTROLE SIMULADO')])
patch(root/'app/build.gradle',[
    ("applicationId 'br.com.kiara.mobile.lanpairing'","applicationId 'br.com.kiara.mobile.controltest'"),
    ('versionCode 10','versionCode 11'),
    ("versionName '0.10-pareamento-wifi-ensaio'","versionName '0.11-controle-simulado'"),
])
patch(root/'app/src/main/AndroidManifest.xml',[('Kiara Pareamento Wi-Fi','Kiara Controle Ensaio')])
