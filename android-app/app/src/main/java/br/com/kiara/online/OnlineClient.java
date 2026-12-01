package br.com.kiara.online;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

final class OnlineClient {
 static final String BOOTSTRAP = "https://raw.githubusercontent.com/kiarasousalima-wq/estudio-kiara/refs/heads/android/interface-pc/android-app/online/bootstrap.json";
 static final class State {
  final boolean configured, available;
  final JSONObject data;
  State(boolean c,boolean a,JSONObject d){configured=c;available=a;data=d;}
 }
 static JSONObject fetch(String address) throws Exception {
  URI uri=new URI(address);
  if(!"https".equals(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null||uri.getFragment()!=null)throw new IOException("Endereço HTTPS inválido");
  HttpsURLConnection c=(HttpsURLConnection)uri.toURL().openConnection();
  c.setConnectTimeout(15000);c.setReadTimeout(90000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
  c.setRequestProperty("Accept","application/json");c.setRequestProperty("Cache-Control","no-cache");
  try {
   if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
   try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
    byte[] buf=new byte[4096];int n;
    while((n=in.read(buf))!=-1){if(out.size()+n>262144)throw new IOException("Resposta excessiva");out.write(buf,0,n);}
    return new JSONObject(out.toString(StandardCharsets.UTF_8.name()));
   }
  } finally {c.disconnect();}
 }
 static State load() throws Exception {
  JSONObject config=fetch(BOOTSTRAP);
  if(config.getInt("schema")!=1||!"kiara-android".equals(config.getString("service")))throw new IOException("Configuração incompatível");
  String url=config.isNull("endpoint")?"":config.optString("endpoint","");
  if(url.isEmpty())return new State(false,false,null);
  JSONObject payload=fetch(url);
  if(payload.getInt("schema")!=1||!"kiara-online".equals(payload.getString("service"))||!payload.getBoolean("ready"))throw new IOException("Serviço indisponível");
  if(payload.optJSONArray("live")==null||payload.optJSONArray("history")==null||payload.optJSONArray("agenda")==null)throw new IOException("Contrato incompleto");
  return new State(true,true,payload);
 }
}
