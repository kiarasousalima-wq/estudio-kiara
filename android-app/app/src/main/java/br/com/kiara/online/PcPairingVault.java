package br.com.kiara.online;
import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import java.nio.charset.StandardCharsets;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import org.json.JSONObject;

/** Device-bound encrypted pairing. No raw token in preferences, backup or logs. */
final class PcPairingVault {
 private static final String ALIAS="kiara.pc.pairing.v1", AAD="KIARA2-local";
 private final SharedPreferences prefs;
 PcPairingVault(Context c){prefs=c.getSharedPreferences("kiara_pc_link",Context.MODE_PRIVATE);}
 private SecretKey key(boolean create)throws Exception{
  KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
  if(ks.containsAlias(ALIAS))return (SecretKey)ks.getKey(ALIAS,null);
  if(!create)throw new java.io.IOException("Identidade local indisponível");
  KeyGenerator g=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
  g.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
   .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
  return g.generateKey();
 }
 void save(PcRemoteClient client)throws Exception{
  Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.ENCRYPT_MODE,key(true));c.updateAAD(AAD.getBytes(StandardCharsets.UTF_8));
  byte[] data=new JSONObject().put("host",client.address.host).put("pin",client.address.pin).put("token",client.credential()).toString().getBytes(StandardCharsets.UTF_8);
  String iv=Base64.encodeToString(c.getIV(),Base64.NO_WRAP),enc=Base64.encodeToString(c.doFinal(data),Base64.NO_WRAP);
  if(!prefs.edit().putString("iv",iv).putString("ciphertext",enc).commit())throw new java.io.IOException("Pareamento não salvo");
 }
 PcRemoteClient load()throws Exception{
  String iv=prefs.getString("iv",null),enc=prefs.getString("ciphertext",null);if(iv==null&&enc==null)return null;
  if(iv==null||enc==null||enc.length()>4096)throw new java.io.IOException("Pareamento inválido");
  byte[] nonce=Base64.decode(iv,Base64.NO_WRAP);if(nonce.length!=12)throw new java.io.IOException("Pareamento inválido");
  Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,nonce));c.updateAAD(AAD.getBytes(StandardCharsets.UTF_8));
  JSONObject d=new JSONObject(new String(c.doFinal(Base64.decode(enc,Base64.NO_WRAP)),StandardCharsets.UTF_8));
  return new PcRemoteClient(new PcRemoteClient.Address(d.getString("host"),d.getString("pin")),d.getString("token"));
 }
 void clear()throws Exception{
  if(!prefs.edit().clear().commit())throw new java.io.IOException("Não foi possível esquecer o pareamento");
  KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);if(ks.containsAlias(ALIAS))ks.deleteEntry(ALIAS);
 }
}
