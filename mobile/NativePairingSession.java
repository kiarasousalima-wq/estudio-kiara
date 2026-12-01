package br.com.kiara.mobile;

import android.content.Context;
import java.io.IOException;
import org.json.JSONObject;

/** Bridge between already-tested TLS transport and Android's encrypted local storage.
 * Loopback simulation only; no command is exposed through this integration.
 */
final class NativePairingSession {
    private static final Object LOCK=new Object();
    private final SecurePairingStore store;
    NativePairingSession(Context context){store=new SecurePairingStore(context);}
    boolean paired(){return store.hasRecord();}
    void pair(int port,String pin,String code)throws Exception {
        synchronized(LOCK){
            if(store.hasRecord())throw new IOException("Pareamento já existe");
            // Validate endpoint/identity before attempting the only pairing request.
            new SecurePairingStore.Identity(port,pin,"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA");
            NativeTlsClient.Reply response=new NativeTlsClient(port,pin).pair(code);
            if(response.status!=200)throw new IOException("Pareamento recusado");
            JSONObject j=new JSONObject(response.body);
            if(!Boolean.TRUE.equals(j.opt("simulation"))||!(j.opt("token") instanceof String))throw new IOException("Resposta incompatível");
            store.saveNew(new SecurePairingStore.Identity(port,pin,j.getString("token")));
        }
    }
    boolean state()throws Exception{
        synchronized(LOCK){
            SecurePairingStore.Identity id=store.load();
            if(id==null)throw new IOException("Pareamento necessário");
            NativeTlsClient.Reply response=new NativeTlsClient(id.port,id.pin).state(id.token);
            if(response.status!=200)throw new IOException(response.status==403?"Autorização recusada":"Ensaio indisponível");
            JSONObject j=new JSONObject(response.body);
            if(!Boolean.TRUE.equals(j.opt("simulation"))||!(j.opt("hold") instanceof Boolean))throw new IOException("Resposta incompatível");
            return j.getBoolean("hold");
        }
    }
    void forgetLocal()throws Exception{synchronized(LOCK){store.forgetLocal();}}
}
