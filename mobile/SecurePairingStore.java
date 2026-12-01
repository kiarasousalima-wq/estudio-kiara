package br.com.kiara.mobile;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/** Local-only storage for the isolated native pairing. Never stores a pairing code. */
final class SecurePairingStore {
    static final String PREFS="kiara_secure_pairing_v1", RECORD="record";
    static final String ALIAS="kiara-native-ensaios-v1";
    private static final byte[] AAD="kiara-native-ensaios-v1".getBytes(StandardCharsets.US_ASCII);
    private static final Object LOCK=new Object();
    private final SharedPreferences prefs;
    static final class Identity {
        final String pin,token;
        final int port;
        Identity(int port,String pin,String token){
            if(port<1024||port>65535||pin==null||!pin.matches("[0-9a-f]{64}")||token==null||!token.matches("[A-Za-z0-9_-]{43}"))throw new IllegalArgumentException("Identidade inválida");
            this.port=port;this.pin=pin;this.token=token;
        }
    }
    SecurePairingStore(Context context){
        prefs=context.getApplicationContext().getSharedPreferences(PREFS,Context.MODE_PRIVATE);
    }
    private KeyStore keys()throws Exception {
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);return ks;
    }
    private SecretKey key(boolean create)throws Exception {
        KeyStore ks=keys();
        if(!ks.containsAlias(ALIAS)){
            if(!create)throw new IOException("Chave local ausente");
            KeyGenerator gen=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
            gen.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256).setRandomizedEncryptionRequired(true).build());
            gen.generateKey();
            ks=keys();
        }
        java.security.Key k=ks.getKey(ALIAS,null);
        if(!(k instanceof SecretKey))throw new IOException("Chave inválida");
        return (SecretKey)k;
    }
    boolean hasRecord(){synchronized(LOCK){return prefs.contains(RECORD);}}
    void saveNew(Identity id)throws Exception{
        synchronized(LOCK){
            if(prefs.contains(RECORD))throw new IOException("Remova o pareamento anterior explicitamente");
            Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.ENCRYPT_MODE,key(true));c.updateAAD(AAD);
            byte[] iv=c.getIV();if(iv.length!=12)throw new IOException("IV inválido");
            byte[] plain=new JSONObject().put("v",1).put("port",id.port).put("pin",id.pin).put("token",id.token).toString().getBytes(StandardCharsets.UTF_8);
            byte[] encrypted;
            try{encrypted=c.doFinal(plain);}finally{java.util.Arrays.fill(plain,(byte)0);}
            String record=Base64.encodeToString(iv,Base64.NO_WRAP)+":"+Base64.encodeToString(encrypted,Base64.NO_WRAP);
            if(!prefs.edit().putString(RECORD,record).commit())throw new IOException("Gravação não confirmada");
        }
    }
    Identity load()throws Exception{
        synchronized(LOCK){
            String record=prefs.getString(RECORD,null);if(record==null)return null;
            if(record.length()>2048)throw new IOException("Registro inválido");
            String[] p=record.split(":",-1);if(p.length!=2)throw new IOException("Registro inválido");
            byte[] iv=Base64.decode(p[0],Base64.NO_WRAP),enc=Base64.decode(p[1],Base64.NO_WRAP);
            if(iv.length!=12||enc.length<16||enc.length>1024)throw new IOException("Registro inválido");
            Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,iv));c.updateAAD(AAD);
            byte[] plain=c.doFinal(enc);
            try{
                JSONObject j=new JSONObject(new String(plain,StandardCharsets.UTF_8));
                if(j.length()!=4||j.getInt("v")!=1||!(j.opt("port") instanceof Integer))throw new IOException("Versão inválida");
                return new Identity(j.getInt("port"),j.getString("pin"),j.getString("token"));
            }finally{java.util.Arrays.fill(plain,(byte)0);}
        }
    }
    void forgetLocal()throws Exception{
        synchronized(LOCK){
            // Invalidate key first. If disk cleanup fails, the old ciphertext cannot be reused.
            KeyStore ks=keys();if(ks.containsAlias(ALIAS))ks.deleteEntry(ALIAS);
            if(!prefs.edit().remove(RECORD).commit())throw new IOException("Remoção não confirmada");
        }
    }
}
