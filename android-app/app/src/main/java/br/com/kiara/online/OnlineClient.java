package br.com.kiara.online;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

final class OnlineClient {
 static final String ENDPOINT = "https://kiara-android-online.onrender.com/v1/state";
 static final class State {
  final boolean available;
  final JSONObject data;
  State(boolean a,JSONObject d){available=a;data=d;}
 }
 static JSONObject fetch(String address) throws Exception {
  URI uri=new URI(address);
  if(!"https".equals(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null||uri.getFragment()!=null)throw new IOException("Endereço HTTPS inválido");
  HttpsURLConnection c=(HttpsURLConnection)uri.toURL().openConnection();
  c.setConnectTimeout(15000);c.setReadTimeout(90000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
  c.setRequestProperty("Accept","application/json");c.setRequestProperty("Cache-Control","no-cache");
  if(ENDPOINT.equals(address))c.setRequestProperty("X-Kiara-Calendar","2");
  try {
   if(c.getResponseCode()!=200)throw new IOException("HTTP "+c.getResponseCode());
   try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
    byte[] buf=new byte[4096];int n;
    while((n=in.read(buf))!=-1){if(out.size()+n>262144)throw new IOException("Resposta excessiva");out.write(buf,0,n);}
    return new JSONObject(out.toString(StandardCharsets.UTF_8.name()));
   }
  } finally {c.disconnect();}
 }
 // Port of the existing PC 5.1 last_results/historical_results exclusion rule:
 // canceled, conflicting and explicitly withdrawn records must never return as live/history.
 static boolean excluded(JSONObject row){
  if(row.optBoolean("withdrawn",false)||row.optBoolean("canceled",false)||(!row.isNull("canceled_at")&&!row.optString("canceled_at","").isEmpty()))return true;
  String status=row.optString("status","").toLowerCase(java.util.Locale.ROOT);
  JSONObject publication=row.optJSONObject("publication");
  JSONObject verification=row.optJSONObject("verification");
  return "conflito".equals(status)||"cancelada".equals(status)||"retirado".equals(status)||
   (publication!=null&&"retirado".equals(publication.optString("action")))||
   (verification!=null&&"conflito".equals(verification.optString("status")));
 }
 static String identity(String game,String draw)throws IOException{
  long t=PresentationRules.timestamp(draw);
  if(!SnapshotRules.validGame(game)||t<0)throw new IOException("Identidade de retirada inválida");
  return game+"|"+t;
 }
 static JSONObject enforceWithdrawals(JSONObject payload)throws Exception{
  java.util.Set<String> blocks=new java.util.HashSet<>();
  if(payload.has("withdrawals")){
   JSONArray withdrawn=payload.getJSONArray("withdrawals");
   if(withdrawn.length()>1000)throw new IOException("Lista de retiradas excessiva");
   for(int i=0;i<withdrawn.length();i++){
    JSONArray pair=withdrawn.getJSONArray(i);
    if(pair.length()!=2)throw new IOException("Retirada inválida");
    blocks.add(identity(pair.getString(0),pair.getString(1)));
   }
  }
  for(String key:new String[]{"live","history","position_checks"}){
   if(!payload.has(key))continue;
   JSONArray records=payload.getJSONArray(key),out=new JSONArray();
   for(int i=0;i<records.length();i++){
    JSONObject row=records.optJSONObject(i);
    if(row==null||excluded(row))continue;
    boolean blocked=blocks.contains(identity(row.optString("game"),row.optString("draw_at")));
    // A conflict marker contains no result and must remain visible for diagnostics.
    if(!blocked||("position_checks".equals(key)&&"conflict".equals(row.optString("position_state"))))out.put(row);
   }
   payload.put(key,out);
  }
  return payload;
 }
 static State load() throws Exception {
  JSONObject payload=fetch(ENDPOINT);
  if(payload.getInt("schema")!=1||!"kiara-online".equals(payload.getString("service"))||!payload.getBoolean("ready"))throw new IOException("Serviço indisponível");
  if(payload.optJSONArray("live")==null||payload.optJSONArray("history")==null||payload.optJSONArray("agenda")==null)throw new IOException("Contrato incompleto");
  return new State(true,enforceWithdrawals(payload));
 }
}
