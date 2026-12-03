package br.com.kiara.online;

import java.io.*;
import java.net.*;
import java.util.HashSet;
import java.util.Set;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.*;
import javax.net.ssl.*;
import org.json.*;
import android.os.SystemClock;

/** Client for the existing Windows 4.2.1 OperationalLan contract, never the public feed. */
final class PcRemoteClient {
 static final int PORT=18796;
 static final String EMERGENCY="ativar_emergencia", RELEASE="desativar_emergencia", AUTO="obs_automatico", OPEN_OBS="abrir_obs", CONNECT_OBS="conectar_obs";
 static final String WAITING="tela_aguardando", RESULTS="tela_resultados", CLOSED="tela_encerramento", SCHEDULE="tela_programacao";
 static String screenLabel(String action){
  if(WAITING.equals(action))return "Aguardando";
  if(RESULTS.equals(action))return "Resultados";
  if(CLOSED.equals(action))return "Encerramento";
  if(SCHEDULE.equals(action))return "Programação automática";
  return null;
 }
 static final class Address {
  final String host,pin; final byte[] fingerprint;
  Address(String host,String pin)throws IOException {
   if(host==null||!host.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}")||pin==null||!pin.matches("[0-9a-f]{64}"))throw new IOException("Identidade local inválida");
   String[] parts=host.split("\\.");int[] n=new int[4];
   for(int i=0;i<4;i++){n[i]=Integer.parseInt(parts[i]);if(n[i]>255||!Integer.toString(n[i]).equals(parts[i]))throw new IOException("IPv4 inválido");}
   if(!(n[0]==10||(n[0]==172&&n[1]>=16&&n[1]<=31)||(n[0]==192&&n[1]==168))||n[3]==0||n[3]==255)throw new IOException("Somente rede IPv4 privada");
   this.host=host;this.pin=pin;fingerprint=new byte[32];
   for(int i=0;i<32;i++)fingerprint[i]=(byte)Integer.parseInt(pin.substring(2*i,2*i+2),16);
  }
  void verify(X509Certificate cert)throws CertificateException{
   try {cert.checkValidity();if(!MessageDigest.isEqual(fingerprint,MessageDigest.getInstance("SHA-256").digest(cert.getEncoded())))throw new CertificateException("Identidade diferente");}
   catch(CertificateException e){throw e;}catch(Exception e){throw new CertificateException("Identidade não validada");}
  }
 }
 static final class Pairing {
  final Address address;final String code;
  Pairing(String input)throws IOException{
   String[] p=input==null?new String[0]:input.trim().split("\\|",-1);
   if(p.length!=5||!"KIARA2".equals(p[0])||!"18796".equals(p[2])||!secret(p[4]))throw new IOException("Código de pareamento inválido");
   address=new Address(p[1],p[3]);code=p[4];
  }
 }
 static boolean secret(String value){return value!=null&&value.matches("[A-Za-z0-9_-]{43}");}
 static boolean action(String a){return EMERGENCY.equals(a)||RELEASE.equals(a)||AUTO.equals(a)||OPEN_OBS.equals(a)||CONNECT_OBS.equals(a)||screenLabel(a)!=null;}
 interface Transport{JSONObject call(String path,JSONObject body,String token)throws Exception;}
 static final class HttpsTransport implements Transport{
  final Address address; final SSLSocketFactory factory;
  HttpsTransport(Address address)throws Exception {
   this.address=address;
   X509TrustManager pinTrust=new X509TrustManager(){
    public void checkClientTrusted(X509Certificate[] c,String auth)throws CertificateException{throw new CertificateException("Client authentication not supported");}
    public void checkServerTrusted(X509Certificate[] c,String auth)throws CertificateException{if(c==null||c.length!=1)throw new CertificateException("Expected pinned leaf");address.verify(c[0]);}
    public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
   };
   SSLContext ctx=SSLContext.getInstance("TLS");ctx.init(null,new TrustManager[]{pinTrust},null);factory=ctx.getSocketFactory();
  }
  public JSONObject call(String path,JSONObject body,String token)throws Exception {
   if(!("/operacao/parear".equals(path)||"/operacao/estado".equals(path)||"/operacao/obs".equals(path)||"/operacao/preparar".equals(path)||"/operacao/confirmar".equals(path)))throw new IOException("Rota inválida");
   if(token!=null&&!secret(token))throw new IOException("Credencial inválida");
   HttpsURLConnection c=(HttpsURLConnection)new URL("https",address.host,PORT,path).openConnection(Proxy.NO_PROXY);
   c.setSSLSocketFactory(factory);
   // The existing PC certificate has a loopback SAN. This one connection authenticates
   // the exact leaf fingerprint from the local pairing code, never a global trust bypass.
   c.setHostnameVerifier((hostname,session)->{
    try {if(!address.host.equals(hostname))return false;java.security.cert.Certificate[] chain=session.getPeerCertificates();if(chain.length!=1||!(chain[0] instanceof X509Certificate))return false;address.verify((X509Certificate)chain[0]);return true;}
    catch(Exception e){return false;}
   });
   c.setConnectTimeout(4000);c.setReadTimeout(6000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
   c.setRequestProperty("Accept","application/json");c.setRequestProperty("Cache-Control","no-cache");
   if(token!=null)c.setRequestProperty("Authorization","Bearer "+token);
   try{
    if(body!=null){
     byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);if(bytes.length>1024)throw new IOException("Pedido excessivo");
     c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(bytes.length);
     try(OutputStream o=c.getOutputStream()){o.write(bytes);}
    }
    int status=c.getResponseCode();
    if(status!=200){
     if(status==503&&"/operacao/confirmar".equals(path)){
      try(InputStream error=c.getErrorStream()){
       if(error!=null){ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] chunk=new byte[128];int n;
        while((n=error.read(chunk))!=-1&&bytes.size()+n<=256)bytes.write(chunk,0,n);
        String reason=new JSONObject(bytes.toString("UTF-8")).optString("reason","");
        if("nao_encontrado".equals(reason))throw new IOException("OBS Studio não encontrado na instalação do PC.");
        if("falha".equals(reason))throw new IOException("O PC não conseguiu confirmar a abertura do OBS Studio.");
        if("senha_necessaria".equals(reason))throw new IOException("A senha WebSocket do OBS precisa ser informada uma vez no painel do PC.");
        if("websocket_indisponivel".equals(reason))throw new IOException("Ative o servidor WebSocket do OBS no PC e confira a porta 4455.");
        if("falha_conexao".equals(reason))throw new IOException("O PC não conseguiu conectar o Kiara ao OBS.");
       }
      }catch(JSONException ignored){}
     }
     throw new IOException("PC recusou a operação (HTTP "+status+")");
    }
    if(!"application/json".equals(c.getHeaderField("Content-Type")))throw new IOException("Resposta inválida");
    try(InputStream i=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
     byte[] b=new byte[512];int n;while((n=i.read(b))!=-1){if(out.size()+n>4096)throw new IOException("Resposta excessiva");out.write(b,0,n);}
     return new JSONObject(out.toString("UTF-8"));
    }
   }finally{c.disconnect();}
  }
 }
 final Address address;private final String token;private final Transport transport;
 PcRemoteClient(Address a,String token)throws Exception{this(a,token,new HttpsTransport(a));}
 PcRemoteClient(Address a,String token,Transport transport)throws IOException{if(a==null||!secret(token)||transport==null)throw new IOException("Pareamento inválido");address=a;this.token=token;this.transport=transport;}
 String credential(){return token;}
 private static boolean real(JSONObject o)throws Exception{return Boolean.FALSE.equals(o.get("simulation"));}
 static PcRemoteClient pair(Pairing p)throws Exception{
  Transport t=new HttpsTransport(p.address);
  JSONObject r=t.call("/operacao/parear",new JSONObject().put("pairing",p.code),null);
  Object value=r.get("token");if(!real(r)||!(value instanceof String)||!secret((String)value))throw new IOException("Pareamento não confirmado");
  return new PcRemoteClient(p.address,(String)value,t);
 }
 static final class Status {
  final boolean hold,canOpenObs,canConnectObs,canRelease,canAuto;
  final String obs;
  private final Set<String> screens;
  Status(boolean h,String o,boolean canOpen,boolean canConnect){this(h,o,canOpen,canConnect,false,true);}
  Status(boolean h,String o,boolean canOpen,boolean canConnect,boolean release,boolean auto){this(h,o,canOpen,canConnect,release,auto,new HashSet<>());}
  Status(boolean h,String o,boolean canOpen,boolean canConnect,boolean release,boolean auto,Set<String> screens){
   hold=h;obs=o;canOpenObs=canOpen;canConnectObs=canConnect;canRelease=release;canAuto=auto;
   this.screens=new HashSet<>(screens);
  }
  boolean hasScreenSelector(){return !screens.isEmpty();}
  boolean canSelectScreen(String action){return !hold&&screens.contains(action);}
 }
 Status status()throws Exception{
  JSONObject a=transport.call("/operacao/estado",null,token),b=transport.call("/operacao/obs",null,token);
  Object h=a.get("hold"),m=b.get("obs");
  if(!real(a)||!real(b)||!(h instanceof Boolean)||!("automatico".equals(m)||"manual".equals(m)||"incerto".equals(m)))throw new IOException("Estado real não comprovado");
  JSONArray actions=a.optJSONArray("actions");boolean canOpen=false,canConnect=false,canRelease=false,canAuto=false;
  Set<String> screens=new HashSet<>();
  if(actions!=null)for(int i=0;i<actions.length();i++){String action=actions.optString(i);if(OPEN_OBS.equals(action))canOpen=true;if(CONNECT_OBS.equals(action))canConnect=true;if(RELEASE.equals(action))canRelease=true;if(AUTO.equals(action))canAuto=true;if(screenLabel(action)!=null)screens.add(action);}
  return new Status((Boolean)h,(String)m,canOpen,canConnect,canRelease,canAuto,screens);
 }
 static final class Ticket {
  private final PcRemoteClient owner;private final String action,value;private final long deadline;private boolean used;
  Ticket(PcRemoteClient owner,String action,String value,long deadline){this.owner=owner;this.action=action;this.value=value;this.deadline=deadline;}
 }
 Ticket prepare(String action)throws Exception{
  if(!action(action))throw new IOException("Ação proibida");
  long start=SystemClock.elapsedRealtime();JSONObject r=transport.call("/operacao/preparar",new JSONObject().put("action",action),token);
  Object value=r.get("confirmation");if(!(value instanceof String)||!((String)value).matches("[A-Za-z0-9_-]{32}")||!(r.get("expires_in") instanceof Number)||r.getInt("expires_in")!=30)throw new IOException("Confirmação inválida");
  return new Ticket(this,action,(String)value,start+30000);
 }
 String confirm(Ticket t)throws Exception{
  if(t==null||t.owner!=this)throw new IOException("Confirmação inválida");
  synchronized(t){if(t.used||SystemClock.elapsedRealtime()>=t.deadline)throw new IOException("Confirmação expirada");t.used=true;}
  JSONObject r=transport.call("/operacao/confirmar",new JSONObject().put("action",t.action).put("confirmation",t.value),token);
  if(!"verificado".equals(r.get("status")))throw new IOException("Operação não verificada");
  if(OPEN_OBS.equals(t.action)||CONNECT_OBS.equals(t.action)){
   String effect=r.optString("effect","");
   if(OPEN_OBS.equals(t.action)&&!"iniciado".equals(effect)&&!"ja_aberto".equals(effect))throw new IOException("Abertura do OBS não comprovada");
   if(CONNECT_OBS.equals(t.action)&&!"conectado".equals(effect))throw new IOException("Conexão do OBS não comprovada");
   return effect;
  }
  return "verificado";
 }
}
