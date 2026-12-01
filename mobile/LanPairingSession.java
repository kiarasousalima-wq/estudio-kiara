package br.com.kiara.mobile;

import android.content.Context;
import java.io.IOException;
import org.json.JSONObject;

/** Native LAN-only pairing, read only, persistent authorization. */
final class LanPairingSession {
    private static final Object LOCK=new Object();
    private final Context context;
    private final SecurePairingStore store;
    LanPairingSession(Context c){context=c.getApplicationContext();store=new SecurePairingStore(context);}
    boolean paired(){return store.hasRecord();}
    void pair(String input)throws Exception{
        synchronized(LOCK){
            if(store.hasRecord())throw new IOException("Pareamento já existe");
            PairingPayload p=PairingPayload.parse(input);
            LanTlsClient.Reply r=new LanTlsClient(context,p.host,p.pin).pair(p.code);
            if(r.status!=200)throw new IOException("Pareamento recusado");
            JSONObject j=new JSONObject(r.body);
            if(!Boolean.TRUE.equals(j.opt("simulation"))||!(j.opt("token") instanceof String))throw new IOException("Resposta incompatível");
            store.saveNew(new SecurePairingStore.Identity(p.host,p.pin,j.getString("token")));
        }
    }
    boolean state()throws Exception{
        synchronized(LOCK){
            SecurePairingStore.Identity id=store.load();
            if(id==null)throw new IOException("Pareamento necessário");
            LanTlsClient.Reply r=new LanTlsClient(context,id.host,id.pin).state(id.token);
            if(r.status!=200)throw new IOException("Autorização ou serviço indisponível");
            JSONObject j=new JSONObject(r.body);
            if(!Boolean.TRUE.equals(j.opt("simulation"))||!(j.opt("hold") instanceof Boolean))throw new IOException("Resposta incompatível");
            return j.getBoolean("hold");
        }
    }
    void forgetLocal()throws Exception{synchronized(LOCK){store.forgetLocal();}}
}
