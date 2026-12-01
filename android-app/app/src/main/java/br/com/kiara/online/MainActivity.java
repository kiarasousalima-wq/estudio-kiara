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
 LinearLayout root,content,nav; TextView status,clock; ScrollView scroll;
 String[] labels={"Central","Ao vivo","Histórico","Agenda","Mais"};
 int selected=0,epoch=0; boolean active=false,busy=false;
 String connection="Conectando à internet…", detail="Consultando servidor online";
 OnlineClient.State state;
 ConnectivityManager cm; ConnectivityManager.NetworkCallback callback;
 final Runnable poll=new Runnable(){public void run(){if(active){refresh();ui.postDelayed(this,30000);}}};
 final Runnable ticker=new Runnable(){public void run(){if(active){clock.setText(new SimpleDateFormat("dd/MM  •  HH:mm:ss",new Locale("pt","BR")).format(new Date()));ui.postDelayed(this,1000);}}};
 @Override public void onCreate(Bundle b){super.onCreate(b);
  root=column();root.setBackgroundColor(BG);setContentView(root);
  root.setOnApplyWindowInsetsListener((v,i)->{if(Build.VERSION.SDK_INT>=30){android.graphics.Insets a=i.getInsets(WindowInsets.Type.systemBars());v.setPadding(a.left,a.top,a.right,a.bottom);}else{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());}return i;});
  LinearLayout header=column();header.setPadding(dp(18),dp(12),dp(18),dp(8));root.addView(header);
  TextView brand=text("✦  PALPITES HOJE DA KIARA",19,PINK,true);header.addView(brand);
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
 @Override protected void onDestroy(){worker.shutdownNow();super.onDestroy();}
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
    else{connection="Servidor online conectado";detail="Dados recebidos via HTTPS. A disponibilidade de resultados depende das fontes." ;}
    render();
   });
  });
 }
 int dp(float n){return (int)(n*getResources().getDisplayMetrics().density+0.5f);}
 LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
 GradientDrawable box(int color,int stroke,int r){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(r));d.setStroke(dp(1),stroke);return d;}
 TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);if(bold)t.setTypeface(Typeface.DEFAULT,Typeface.BOLD);return t;}
 void title(String kicker,String title){content.addView(text(kicker,11,PINK,true));TextView t=text(title,28,INK,true);t.setPadding(0,dp(3),0,dp(16));content.addView(t);}
 LinearLayout card(String heading,String value){LinearLayout l=column();l.setPadding(dp(16),dp(14),dp(16),dp(14));l.setBackground(box(PANEL,LINE,16));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(12);content.addView(l,p);l.addView(text(heading,15,INK,true));if(!value.isEmpty()){TextView v=text(value,14,MUTED,false);v.setPadding(0,dp(8),0,0);l.addView(v);}return l;}
 void action(LinearLayout l,String s,Runnable click){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(Color.WHITE);b.setBackground(box(PINK,PINK,10));l.addView(b,new LinearLayout.LayoutParams(-1,dp(48)));b.setOnClickListener(v->click.run());}
 void records(String key,String empty){
  JSONArray a=state!=null&&state.available?state.data.optJSONArray(key):null;
  if(a==null||a.length()==0){card("Nenhum dado disponível",a==null?detail:empty);return;}
  for(int i=0;i<Math.min(a.length(),100);i++){JSONObject e=a.optJSONObject(i);if(e==null)continue;
   LinearLayout l=card(e.optString("label","Extração"),e.optString("date",""));
   JSONArray prizes=e.optJSONArray("prizes");
   if(prizes!=null)for(int j=0;j<Math.min(prizes.length(),7);j++){String value=prizes.optString(j,"");if(!value.matches("[0-9]{4}|[0-9]{6}"))continue;TextView row=text((j+1)+"º  "+value,20,INK,true);row.setPadding(dp(10),dp(7),dp(10),dp(7));row.setBackground(box(GOLD,GOLD,8));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.topMargin=dp(6);l.addView(row,p);}
  }
 }
 void render(){
  if(content==null)return;
  status.setText(connection);status.setTextColor(state!=null&&state.available?0xff127953:INK);
  for(int i=0;i<nav.getChildCount();i++){TextView t=(TextView)nav.getChildAt(i);t.setTextColor(i==selected?Color.WHITE:INK);t.setBackground(box(i==selected?PINK:PANEL,i==selected?PINK:PANEL,10));}
  content.removeAllViews();
  switch(selected){
   case 0:
    title("CENTRAL DE TRANSMISSÃO","Kiara ao vivo");
    LinearLayout stage=card("Prévia da transmissão","");
    TextView preview=text("✦  KIARA\n\nAGUARDANDO DADOS",24,GOLD,true);preview.setGravity(Gravity.CENTER);preview.setBackground(box(0xff85005d,GOLD,14));stage.addView(preview,new LinearLayout.LayoutParams(-1,dp(154)));
    stage.addView(text("Personagem e vídeo: mídia ainda não integrada.",12,MUTED,false));
    action(stage,"Abrir resultados",()->{selected=1;render();scroll.scrollTo(0,0);});
    card("Conexão",detail);card("Próxima extração",state!=null&&state.available?state.data.optString("next","Sem horário publicado"):"Aguardando servidor");
    card("Histórico e agenda","Acesse pelas abas inferiores.");break;
   case 1:title("RESULTADOS","Ao vivo");records("live","Nenhuma extração publicada.");break;
   case 2:title("CONSULTA","Histórico");records("history","Nenhum resultado publicado.");break;
   case 3:title("PROGRAMAÇÃO","Agenda");records("agenda","Nenhum horário publicado.");break;
   default:title("CENTRAL KIARA","Mais");card("Visual e áudio","Identidade do painel PC; mídia original pendente.");card("Captura ao vivo","Integração não implementada nesta etapa.");card("Fontes","Servidor de dados ainda não homologado.");card("Sistema","Android independente • HTTPS • sem configuração de IP");action(card("Conexão",detail),"Atualizar agora",()->refresh());break;
  }
 }
}
