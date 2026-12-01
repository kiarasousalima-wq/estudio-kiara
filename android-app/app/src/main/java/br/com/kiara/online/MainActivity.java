package br.com.kiara.online;
import android.app.*;
import android.os.*;
import android.content.*;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.*;
import android.view.*;
import android.widget.*;
import java.util.concurrent.*;
import java.text.SimpleDateFormat;
import java.util.*;
import org.json.*;

public final class MainActivity extends Activity {
 final int BG=0xfffff0fa,PANEL=0xfffff9fd,INK=0xff49123f,PINK=0xffc60083,GOLD=0xffffdb38,MUTED=0xff795772,LINE=0xffddb4d4;
 final Handler ui=new Handler(Looper.getMainLooper());
 final ExecutorService worker=Executors.newSingleThreadExecutor();
 LinearLayout root,content,nav; TextView status,clock; ScrollView scroll,previewPane; Dialog previewDialog;
 String[] labels={"Central","Ao vivo","Histórico","Agenda","Mais"};
 final String[] games={"Rio","Look","Federal"};
 final String[] gameKeys={"rio","look","federal"};
 int selected=0,epoch=0,modality=0; boolean active=false,busy=false;
 String connection="Conectando à internet…", detail="Consultando servidor online";
 OnlineClient.State state;
 ConnectivityManager cm; ConnectivityManager.NetworkCallback callback;
 final Runnable poll=new Runnable(){public void run(){if(active){refresh();ui.postDelayed(this,30000);}}};
 final Runnable ticker=new Runnable(){public void run(){if(active){clock.setText(fortalezaClock());ui.postDelayed(this,1000);}}};
 @Override public void onCreate(Bundle b){super.onCreate(b);
  root=column();root.setBackgroundColor(BG);setContentView(root);
  root.setOnApplyWindowInsetsListener((v,i)->{if(Build.VERSION.SDK_INT>=30){android.graphics.Insets a=i.getInsets(WindowInsets.Type.systemBars());v.setPadding(a.left,a.top,a.right,a.bottom);}else{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());}return i;});
  LinearLayout header=column();header.setPadding(dp(18),dp(12),dp(18),dp(8));root.addView(header);
  TextView brand=text("✦  PALPITES HOJE DA KIARA",19,PINK,true);header.addView(brand);
  header.addView(text("CENTRAL DE TRANSMISSÃO  •  ANDROID",10,MUTED,true));
  clock=text("",12,MUTED,false);header.addView(clock);
  status=text(connection,13,INK,true);status.setPadding(dp(12),dp(8),dp(12),dp(8));status.setBackground(box(0xfff9dcf3,LINE,12));header.addView(status);
  scroll=new ScrollView(this);scroll.setFillViewport(true);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
  content=column();content.setPadding(dp(16),dp(8),dp(16),dp(16));scroll.addView(content);
  nav=new LinearLayout(this);nav.setGravity(Gravity.CENTER);nav.setPadding(dp(4),dp(4),dp(4),dp(8));nav.setBackgroundColor(PANEL);root.addView(nav);
  for(int i=0;i<labels.length;i++){final int index=i;TextView t=text(labels[i],12,INK,true);t.setGravity(Gravity.CENTER);t.setMinHeight(dp(54));t.setContentDescription(labels[i]);nav.addView(t,new LinearLayout.LayoutParams(0,-2,1));t.setOnClickListener(v->{selected=index;render();scroll.scrollTo(0,0);});}
  cm=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
  callback=new ConnectivityManager.NetworkCallback(){
   @Override public void onAvailable(Network n){ui.post(()->{if(active)refresh();});}
   @Override public void onCapabilitiesChanged(Network n,NetworkCapabilities c){ui.post(()->{if(active)refresh();});}
   @Override public void onLost(Network n){ui.post(()->{if(active)refresh();});}
  };
  render();
 }
 @Override protected void onStart(){super.onStart();active=true;epoch++;cm.registerDefaultNetworkCallback(callback);ui.post(poll);ui.post(ticker);}
 @Override protected void onStop(){active=false;epoch++;ui.removeCallbacks(poll);ui.removeCallbacks(ticker);cm.unregisterNetworkCallback(callback);super.onStop();}
 @Override protected void onDestroy(){if(previewDialog!=null)previewDialog.dismiss();worker.shutdownNow();super.onDestroy();}
 boolean hasInternet(){
  Network n=cm.getActiveNetwork();
  NetworkCapabilities c=n==null?null:cm.getNetworkCapabilities(n);
  return c!=null&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
 }
 void offline(){
  if(!"Sem internet".equals(connection))epoch++;
  state=null;connection="Sem internet";detail="Reconexão automática quando a internet voltar.";render();
 }
 void refresh(){
  if(!active)return;
  if(!hasInternet()){offline();return;}
  if(busy)return;
  if(state==null){connection="Conectando à internet…";detail="Consultando servidor online";render();}
  busy=true;final int token=epoch;
  worker.submit(()->{
   OnlineClient.State result=null;String err=null;
   try{result=OnlineClient.load();}catch(Exception e){err="Não foi possível acessar o serviço online";}
   final OnlineClient.State received=result;final String error=err;
   ui.post(()->{busy=false;if(!active||token!=epoch){if(active)refresh();return;}
    if(!hasInternet()){offline();return;}
    state=received;
    if(error!=null){connection="Serviço indisponível";detail=error+" • nova tentativa automática";}
    else{connection="Servidor online conectado";detail="Dados recebidos via HTTPS • "+received.data.optString("feed_status","consultando fontes");}
    render();
   });
  });
 }
 String fortalezaClock(){SimpleDateFormat f=new SimpleDateFormat("dd/MM  •  HH:mm:ss",new Locale("pt","BR"));f.setTimeZone(TimeZone.getTimeZone("America/Fortaleza"));return f.format(new Date());}
 int dp(float n){return (int)(n*getResources().getDisplayMetrics().density+0.5f);}
 LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
 GradientDrawable box(int color,int stroke,int r){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(r));d.setStroke(dp(1),stroke);return d;}
 TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);if(bold)t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);return t;}
 void title(String kicker,String title){content.addView(text(kicker,11,PINK,true));TextView t=text(title,28,INK,true);t.setPadding(0,dp(3),0,dp(16));content.addView(t);}
 LinearLayout card(String heading,String value){LinearLayout l=column();l.setPadding(dp(16),dp(14),dp(16),dp(14));l.setBackground(box(PANEL,LINE,16));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(12);content.addView(l,p);l.addView(text(heading,15,INK,true));if(!value.isEmpty()){TextView v=text(value,14,MUTED,false);v.setPadding(0,dp(8),0,0);l.addView(v);}return l;}
 void action(LinearLayout l,String s,Runnable click){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setBackground(box(PINK,PINK,10));l.addView(b,new LinearLayout.LayoutParams(-1,dp(48)));b.setOnClickListener(v->click.run());}
 boolean connected(){return state!=null&&state.available;}
 JSONArray list(String key){return connected()?state.data.optJSONArray(key):null;}
 void openTab(int tab){selected=tab;render();scroll.scrollTo(0,0);}
 String next(){return connected()?state.data.optString("next","Sem horário publicado"):"Aguardando servidor";}
 GradientDrawable gradient(int c1,int c2,int r){GradientDrawable d=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{c1,c2});d.setCornerRadius(dp(r));return d;}
 void sub(LinearLayout l,String s){TextView t=text(s,12,MUTED,false);t.setPadding(0,dp(6),0,dp(8));l.addView(t);}
 void filters(){
  LinearLayout row=new LinearLayout(this);row.setOrientation(LinearLayout.HORIZONTAL);
  LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.bottomMargin=dp(12);content.addView(row,rp);
  for(int i=0;i<games.length;i++){final int id=i;TextView t=text(games[i],14,i==modality?Color.WHITE:INK,true);
   t.setGravity(Gravity.CENTER);t.setMinHeight(dp(48));t.setBackground(box(i==modality?PINK:PANEL,i==modality?PINK:LINE,10));
   LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMargins(dp(2),0,dp(2),0);row.addView(t,p);
   t.setContentDescription("Modalidade "+games[i]);t.setOnClickListener(v->{modality=id;render();scroll.scrollTo(0,0);});
  }
 }
 JSONObject latestFor(JSONArray records,int game){
  if(records==null)return null;
  for(int i=0;i<records.length();i++){JSONObject item=records.optJSONObject(i);if(item!=null&&gameKeys[game].equalsIgnoreCase(item.optString("game")))return item;}
  return null;
 }
 String prize(JSONObject item,int i,int game){
  JSONArray p=item==null?null:item.optJSONArray("prizes");
  if(p==null||p.isNull(i))return "";
  Object raw=p.opt(i);if(!(raw instanceof String))return "";
  String v=(String)raw;return v.matches(game==2?"[0-9]{5,6}":i==6?"[0-9]{3,4}":"[0-9]{4}")?v:"";
 }
 String attribution(JSONObject item){
  if(item==null)return "";
  JSONArray s=item.optJSONArray("sources");String names="";if(s!=null)for(int i=0;i<s.length();i++){if(i>0)names+=" · ";names+=s.optString(i,"");}
  return item.optString("status","Publicado")+(names.isEmpty()?"":" • "+names);
 }
 void prizeTable(LinearLayout l,JSONObject item,int game,boolean compact){
  int count=game==2?5:7;
  if(item!=null)sub(l,attribution(item));
  LinearLayout head=new LinearLayout(this);head.setPadding(dp(9),dp(7),dp(9),dp(7));head.setBackground(box(0xfff9dcf3,LINE,8));l.addView(head);
  TextView pos=text("PRÊMIO",10,MUTED,true),val=text(game==2?"BILHETE":"MILHAR / CENTENA",10,MUTED,true);
  head.addView(pos,new LinearLayout.LayoutParams(0,-2,1));head.addView(val,new LinearLayout.LayoutParams(0,-2,2));
  for(int i=0;i<count;i++){
   String number=prize(item,i,game);LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);
   LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.topMargin=dp(4);l.addView(row,rp);
   TextView posText=text((i+1)+"º prêmio",compact?11:14,INK,true);posText.setPadding(dp(8),dp(6),dp(4),dp(6));row.addView(posText,new LinearLayout.LayoutParams(0,-2,1));
   TextView value=text(number.isEmpty()?"—":number,compact?16:23,number.isEmpty()?MUTED:INK,true);value.setGravity(Gravity.CENTER);value.setMinHeight(dp(compact?28:39));value.setBackground(box(number.isEmpty()?0xfff7e9f4:GOLD,number.isEmpty()?LINE:0xffe8bf14,7));
   value.setContentDescription((i+1)+"º prêmio: "+(number.isEmpty()?"indisponível":number));row.addView(value,new LinearLayout.LayoutParams(0,-2,2));
  }
 }
 LinearLayout stage(){
  LinearLayout frame=column();frame.setPadding(dp(15),dp(14),dp(15),dp(14));frame.setBackground(gradient(0xff7c005f,0xff260d39,15));
  TextView brand=text("PALPITES HOJE DA",11,Color.WHITE,true);brand.setGravity(Gravity.CENTER);frame.addView(brand);
  TextView name=text("✦  KIARA  ✦",30,GOLD,true);name.setGravity(Gravity.CENTER);frame.addView(name);
  TextView band=text("RESULTADOS DAS LOTERIAS",12,INK,true);band.setGravity(Gravity.CENTER);band.setPadding(dp(6),dp(8),dp(6),dp(8));band.setBackground(box(GOLD,GOLD,7));frame.addView(band);
  JSONObject item=latestFor(list("live"),modality);
  TextView heading=text(item==null?"AGUARDANDO RESULTADOS":item.optString("label",games[modality]),17,Color.WHITE,true);heading.setGravity(Gravity.CENTER);heading.setPadding(0,dp(14),0,dp(10));frame.addView(heading);
  TextView source=text(item==null?(connected()?"Nenhuma extração publicada":"Conexão indisponível"):games[modality]+" • "+item.optString("date",""),12,0xfff3cbe5,false);source.setGravity(Gravity.CENTER);frame.addView(source);
  LinearLayout scene=new LinearLayout(this);scene.setGravity(Gravity.CENTER_VERTICAL);
  LinearLayout.LayoutParams sceneParams=new LinearLayout.LayoutParams(-1,-2);sceneParams.topMargin=dp(8);frame.addView(scene,sceneParams);
  KiaraVideo avatar=new KiaraVideo(this,item!=null);
  LinearLayout.LayoutParams avatarParams=new LinearLayout.LayoutParams(0,dp(item==null?148:196),1);
  avatarParams.rightMargin=dp(8);scene.addView(avatar,avatarParams);
  LinearLayout table=column();table.setPadding(dp(5),dp(5),dp(5),dp(5));table.setBackground(box(PANEL,LINE,8));
  scene.addView(table,new LinearLayout.LayoutParams(0,-2,2));
  if(item!=null)prizeTable(table,item,modality,true);
  else {TextView waiting=text("Aguardando publicação",15,INK,true);waiting.setGravity(Gravity.CENTER);table.addView(waiting);sub(table,"Os resultados confirmados aparecerão aqui.");}
  TextView footer=text(connected()?"●  CONSULTA ONLINE":"○  AGUARDANDO CONEXÃO",11,GOLD,true);footer.setGravity(Gravity.CENTER);footer.setPadding(0,dp(14),0,0);frame.addView(footer);
  return frame;
 }
 void fullPreview(){
  if(previewDialog!=null&&previewDialog.isShowing())return;
  Dialog d=new Dialog(this);previewDialog=d;LinearLayout wrap=column();wrap.setPadding(dp(12),dp(12),dp(12),dp(12));wrap.setBackgroundColor(BG);
  ScrollView pane=new ScrollView(this);previewPane=pane;pane.addView(stage());wrap.addView(pane,new LinearLayout.LayoutParams(-1,0,1));
  action(wrap,"Fechar prévia",d::dismiss);
  d.setOnDismissListener(v->{previewPane=null;previewDialog=null;});
  d.setContentView(wrap);d.show();Window w=d.getWindow();if(w!=null)w.setLayout(-1,-1);
 }
 void liveResults(){
  filters();JSONObject item=latestFor(list("live"),modality);
  if(item==null)card("Nenhum dado disponível",connected()?"Nenhuma extração de "+games[modality]+" publicada.":detail);
  LinearLayout panel=card(games[modality].toUpperCase(new Locale("pt","BR")),item==null?"Aguardando publicação":item.optString("label","Extração")+"  •  "+item.optString("date",""));
  prizeTable(panel,item,modality,false);
  sub(panel,"Somente dados recebidos do servidor. Campos vazios não representam resultados.");
 }
 void history(){
  filters();JSONArray a=list("history");boolean found=false;
  if(a!=null)for(int i=0;i<Math.min(a.length(),100);i++){JSONObject e=a.optJSONObject(i);if(e==null||!gameKeys[modality].equalsIgnoreCase(e.optString("game")))continue;
   found=true;LinearLayout l=card(e.optString("label","Extração"),e.optString("date",""));prizeTable(l,e,modality,true);}
  if(!found)card("Nenhum dado disponível",connected()?"Não há histórico de "+games[modality]+" publicado.":detail);
 }
 void sourcesPanel(){
  if(!connected()){card("Fontes",detail);return;}
  LinearLayout p=card("Fontes e histórico",state.data.optString("feed_status","Sem informação de coleta"));
  sub(p,state.data.optString("history_scope","Histórico conforme dados recebidos"));
  JSONObject h=state.data.optJSONObject("source_health");if(h!=null){Iterator<String> keys=h.keys();while(keys.hasNext()){JSONObject v=h.optJSONObject(keys.next());if(v!=null)sub(p,v.optString("name")+" / "+v.optString("game")+" • "+v.optString("status"));}}
 }
 void schedule(){
  JSONArray a=list("agenda");
  card("Próxima extração",next());
  if(connected())card("Horários de referência",state.data.optString("agenda_scope","Horários informados pelo servidor"));
  if(a==null||a.length()==0){card("Nenhum dado disponível",connected()?"Nenhum horário publicado pelo servidor.":detail);return;}
  for(int i=0;i<Math.min(a.length(),100);i++){JSONObject e=a.optJSONObject(i);if(e!=null)card(e.optString("label","Extração"),e.optString("date",""));}
 }
 void render(){
  if(content==null)return;
  if(previewPane!=null){previewPane.removeAllViews();previewPane.addView(stage());}
  status.setText(connection);status.setTextColor(connected()?0xff127953:INK);
  status.setBackground(box(connected()?0xffe1f5e9:0xfff9dcf3,connected()?0xffa6c9b1:LINE,12));
  for(int i=0;i<nav.getChildCount();i++){TextView t=(TextView)nav.getChildAt(i);t.setTextColor(i==selected?Color.WHITE:INK);t.setBackground(box(i==selected?PINK:PANEL,i==selected?PINK:PANEL,10));}
  content.removeAllViews();
  switch(selected){
   case 0:
    title("CENTRAL DE TRANSMISSÃO","Kiara ao vivo");
    LinearLayout preview=card("Prévia da transmissão","");preview.addView(stage());
    sub(preview,"Personagem Kiara • vídeo original incorporado");
    action(preview,"Abrir prévia em tela cheia",this::fullPreview);
    LinearLayout nextCard=card("Próxima extração",next());action(nextCard,"Ver agenda",()->openTab(3));
    LinearLayout results=card("Últimos resultados",connected()?"Consulta online por modalidade":detail);
    action(results,"Abrir resultados",()->openTab(1));
    LinearLayout hist=card("Histórico de extrações","Consulte resultados publicados.");action(hist,"Abrir histórico",()->openTab(2));
    card("Conexão",detail);break;
   case 1:title("RESULTADOS DAS LOTERIAS","Ao vivo");liveResults();break;
   case 2:title("FONTES E HISTÓRICO","Histórico");history();break;
   case 3:title("HORÁRIOS E EXTRAÇÕES","Agenda");schedule();break;
   default:title("CENTRAL KIARA","Mais");
    card("Sistema","Android independente • HTTPS • sem configuração de IP");
    action(card("Conexão",detail),"Atualizar agora",()->refresh());
    card("Visual e áudio","Identidade do painel PC. Vídeos da personagem incorporados ao aplicativo; reprodução silenciosa e automática.");
    card("Captura ao vivo","Não integrada nesta etapa.");
    sourcesPanel();
    break;
  }
 }
}
