package br.com.kiara.online;
import android.app.*;
import android.os.*;
import android.content.*;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.*;
import android.media.AudioManager;
import android.media.ToneGenerator;
import android.media.MediaPlayer;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.content.res.AssetFileDescriptor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.LruCache;
import android.util.Log;
import java.io.InputStream;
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
 boolean autoPreview=false,previewPaused=false,soundEnabled=false,baselineReady=false;
 int soundVolume=45,lastPreviewGame=-1;
 long lastDue=-1L;
 final long[] scheduledDraw={-1L,-1L,-1L},observedDraw={-1L,-1L,-1L},receivedAt={-1L,-1L,-1L};
 String lastPreviewPhase="";
 boolean internalStaticClock=false;
 SharedPreferences prefs;
 HistorySnapshot historySnapshot;
 int historyDay=0;
 long displayedSnapshot=-1L;
 boolean displayedPositionChecks;
 ToneGenerator tone;
 KiaraLocalMedia localMedia;
 boolean musicEnabled=false;
 boolean transitionsEnabled=false;
 boolean animalMotionEnabled=false;
 Dialog animalLibraryDialog;
 PcRemotePanel pcRemotePanel;
 boolean testMode=false;
 final TransitionRules transitionRules=new TransitionRules();
 TransitionRules.Scene lastTransitionScene;
 TransitionRules.Action nextTransition=TransitionRules.Action.NONE;
 TransitionClip activeClip;
 Dialog clipDialog;
 int musicVolume=25;
 final Map<String,String> seenResults=new HashMap<>();
 final String COUNTDOWN_TAG="kiara_countdown",UPDATED_TAG="kiara_checked_at";
 String connection="Conectando à internet…", detail="Consultando servidor online";
 OnlineClient.State state;
 ConnectivityManager cm; ConnectivityManager.NetworkCallback callback;
 final Runnable poll=new Runnable(){public void run(){if(active){refresh();ui.postDelayed(this,pollDelay());}}};
 final Runnable ticker=new Runnable(){public void run(){if(active){
  if(!internalStaticClock){clock.setText(fortalezaClock());updateClockViews();}
  if(autoPreview&&(selected==0||previewPane!=null)&&(previewChanged()||transitionScene()!=lastTransitionScene))rerenderPreservingScroll();
  if(displayedPositionChecks&&!positionChecksFresh())rerenderPreservingScroll();
  if(selected==2&&displayedSnapshot>=0&&!SnapshotRules.validAge(System.currentTimeMillis(),displayedSnapshot))rerenderPreservingScroll();
  ui.postDelayed(this,1000);
 }}};
 @Override public void onCreate(Bundle b){super.onCreate(b);
  // Only internal debug builds can suppress periodic visual changes for UI automation.
  internalStaticClock=(getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0 &&
      getIntent().getBooleanExtra("kiara_test_static_clock",false);
  prefs=getSharedPreferences("kiara_local",MODE_PRIVATE);
  historySnapshot=new HistorySnapshot(this);
  autoPreview=prefs.getBoolean("auto_preview",false);
  previewPaused=prefs.getBoolean("preview_paused",false);
  soundEnabled=prefs.getBoolean("sound_enabled",false);
  soundVolume=Math.max(0,Math.min(100,prefs.getInt("sound_volume",45)));
  musicEnabled=prefs.getBoolean("music_enabled",false);
  transitionsEnabled=prefs.getBoolean("transitions_enabled",false);
  animalMotionEnabled=prefs.getBoolean("animal_motion_enabled",false);
  testMode=prefs.getBoolean("local_test_mode",false);
  musicVolume=Math.max(0,Math.min(100,prefs.getInt("music_volume",25)));
  localMedia=new KiaraLocalMedia(this);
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
  clock.setText(fortalezaClock());render();
 }
 @Override protected void onStart(){super.onStart();active=true;BackgroundNoticeJob.setForeground(true);epoch++;cm.registerDefaultNetworkCallback(callback);ui.post(poll);ui.post(ticker);syncMusic();}
 @Override protected void onStop(){active=false;BackgroundNoticeJob.setForeground(false);epoch++;baselineReady=false;seenResults.clear();stopLocalAudio();cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();ui.removeCallbacks(poll);ui.removeCallbacks(ticker);cm.unregisterNetworkCallback(callback);if(animalLibraryDialog!=null)animalLibraryDialog.dismiss();if(pcRemotePanel!=null)pcRemotePanel.close();super.onStop();}
 @Override protected void onDestroy(){stopLocalAudio();cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();if(previewDialog!=null)previewDialog.dismiss();if(pcRemotePanel!=null)pcRemotePanel.close();worker.shutdownNow();super.onDestroy();}
 boolean hasInternet(){
  Network n=cm.getActiveNetwork();
  NetworkCapabilities c=n==null?null:cm.getNetworkCapabilities(n);
  return c!=null&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
 }
 void offline(){
  if(!"Sem internet".equals(connection))epoch++;
  state=null;baselineReady=false;seenResults.clear();BackgroundNoticeJob.resetBaseline(this);stopLocalAudio();cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();connection="Sem internet";detail="Reconexão automática quando a internet voltar.";render();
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
    String previous=visualSignature();boolean wasConnected=connected();
    if(error!=null){baselineReady=false;seenResults.clear();BackgroundNoticeJob.resetBaseline(this);stopLocalAudio();cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();}
    else {historySnapshot.replace(received.data,System.currentTimeMillis());BackgroundNoticeJob.accept(this,received.data,System.currentTimeMillis(),false);observePresentation(received);observeResults(received);}
    state=received;
    if(error!=null){connection="Serviço indisponível";detail=error+" • nova tentativa automática";}
    else{connection="Servidor online conectado";detail="Dados recebidos via HTTPS • "+received.data.optString("feed_status","consultando fontes");}
    if(!wasConnected&&connected())syncMusic();
    rememberDue();
    if(!previous.equals(visualSignature())||(autoPreview&&(selected==0||previewPane!=null)&&previewChanged()))rerenderPreservingScroll();
    else if(!internalStaticClock)updateClockViews();
   });
  });
 }
 long timestamp(JSONObject item){return item==null?-1L:PresentationRules.timestamp(item.optString("draw_at",""));}
 long presentationTimestamp(JSONObject item,JSONObject payload){
  long raw=timestamp(item);
  if(item==null||!"federal".equals(item.optString("game")))return raw;
  JSONArray calendar=payload==null?null:payload.optJSONArray("federal_calendar");
  if(calendar==null||calendar.length()>31)return -1L;
  for(int i=0;i<calendar.length();i++){
   JSONObject slot=calendar.optJSONObject(i);if(slot==null||!"federal".equals(slot.optString("game")))continue;
   long value=PresentationRules.federalPresentationTime(raw,timestamp(slot));
   if(value>=0)return value;
  }
  return -1L;
 }
 long[] timesFor(String key){
  long[] result={-1L,-1L,-1L};JSONArray arr=list(key);long now=System.currentTimeMillis();
  if(arr!=null)for(int i=0;i<arr.length();i++){JSONObject item=arr.optJSONObject(i);if(item==null)continue;
   long t="live".equals(key)?presentationTimestamp(item,state.data):timestamp(item);if(t<0)continue;
   for(int g=0;g<3;g++)if(gameKeys[g].equals(item.optString("game"))){
    if("agenda".equals(key)){if(t>=now&&(result[g]<0||t<result[g]))result[g]=t;}
    else if(t<=now&&t>result[g]&&!item.optBoolean("archived",false))result[g]=t;
   }
  }
  return result;
 }
 long nextTime(){
  long next=Long.MAX_VALUE;for(long t:timesFor("agenda"))if(t>=0)next=Math.min(next,t);
  return next==Long.MAX_VALUE?-1L:next;
 }
 void rememberDue(){
  long now=System.currentTimeMillis();JSONArray agenda=list("agenda");
  if(agenda!=null)for(int i=0;i<agenda.length();i++){long t=timestamp(agenda.optJSONObject(i));
   if(t>=now-20*PresentationRules.MINUTE&&t<=now+10*PresentationRules.MINUTE&&(lastDue<now-20*PresentationRules.MINUTE||Math.abs(t-now)<Math.abs(lastDue-now)))lastDue=t;
  }
 }
 long pollDelay(){
  if(!connected())return 30000L;
  long latest=-1L;for(long t:timesFor("live"))latest=Math.max(latest,t);
  long next=nextTime(),now=System.currentTimeMillis();
  if(lastDue>=now-20*PresentationRules.MINUTE&&lastDue<=now+10*PresentationRules.MINUTE)next=lastDue;
  return PresentationRules.pollDelay(now,next,latest);
 }
 void observePresentation(OnlineClient.State received){
  long now=System.currentTimeMillis();
  JSONArray agenda=received.data.optJSONArray("agenda");
  for(int g=0;g<3;g++){
   if(g==2||scheduledDraw[g]>=0&&(scheduledDraw[g]+90*PresentationRules.MINUTE<=now||scheduledDraw[g]>now+10*PresentationRules.MINUTE))scheduledDraw[g]=-1L;
   JSONArray events=g==2?received.data.optJSONArray("federal_calendar"):agenda;
   if(events!=null)for(int i=0;i<events.length();i++){
    JSONObject item=events.optJSONObject(i);if(item==null||!gameKeys[g].equals(item.optString("game")))continue;
    long t=timestamp(item);
    if(t>=now-90*PresentationRules.MINUTE&&t<=now+10*PresentationRules.MINUTE&&t>scheduledDraw[g])scheduledDraw[g]=t;
   }
   JSONObject item=latestFor(received.data.optJSONArray("live"),g);
   long draw=presentationTimestamp(item,received.data);
   if(draw>=0&&draw<=now&&item!=null&&!item.optBoolean("archived",false)&&draw!=observedDraw[g]){
    observedDraw[g]=draw;
    // Startup or reconnect must not revive an old result as a new announcement.
    receivedAt[g]=baselineReady&&PresentationRules.recentResult(now,draw)?now:draw;
   }
  }
 }
 long[] previewSchedule(){
  long now=System.currentTimeMillis();long[] upcoming=timesFor("agenda");long[] result=scheduledDraw.clone();
  for(int g=0;g<3;g++){
   if(result[g]<0||now>=result[g]+90*PresentationRules.MINUTE)result[g]=upcoming[g];
   else if(upcoming[g]>=0&&upcoming[g]-now<=10*PresentationRules.MINUTE&&upcoming[g]>result[g])result[g]=upcoming[g];
   long checked=timestamp(latestPositionCheck(g));
   if(checked>=0&&(checked>result[g]||result[g]>now+10*PresentationRules.MINUTE))result[g]=checked;
  }
  return result;
 }
 int previewGame(){
  if(!autoPreview)return modality;
  if(!connected())return modality==2?0:modality;
  return PresentationRules.editorialGame(System.currentTimeMillis(),previewSchedule(),timesFor("live"),receivedAt,modality);
 }
 PresentationRules.Phase previewPhase(int game){
  if(!connected()||previewPaused)return PresentationRules.Phase.WAITING;
  long now=System.currentTimeMillis();
  if(autoPreview&&game==2&&!PresentationRules.federalEditorialWindow(now))return PresentationRules.Phase.WAITING;
  return PresentationRules.phase(now,previewSchedule()[game],timesFor("live")[game],receivedAt[game]);
 }
 String phaseKey(int game){return autoPreview?previewPhase(game).name():"MANUAL";}
 boolean previewChanged(){int g=previewGame();return lastPreviewGame!=g||!phaseKey(g).equals(lastPreviewPhase);}
 String countdownText(){
  if(!connected())return "Horário indisponível sem conexão";
  long target=nextTime();
  return "Próxima extração · "+PresentationRules.countdown(System.currentTimeMillis(),target);
 }
 String checkedText(){
  if(!connected())return "Última consulta · indisponível";
  long t=PresentationRules.timestamp(state.data.optString("checked_at",""));
  if(t<0)return "Última consulta · não informada";
  SimpleDateFormat f=new SimpleDateFormat("dd/MM HH:mm:ss",new Locale("pt","BR"));
  f.setTimeZone(TimeZone.getTimeZone("America/Fortaleza"));
  String stamp="Última consulta das fontes · "+f.format(new Date(t));
  long now=System.currentTimeMillis();
  if(t>now)return stamp+" · horário inconsistente";
  return NoticeRules.fresh(now,t)?stamp:stamp+" · consulta antiga, não revalidada";
 }
 void addCountdown(LinearLayout l,int color){TextView t=text(countdownText(),14,color,true);t.setTag(COUNTDOWN_TAG);t.setGravity(Gravity.CENTER);t.setPadding(0,dp(7),0,dp(7));l.addView(t);}
 void addChecked(LinearLayout l){TextView t=text(checkedText(),12,MUTED,false);t.setTag(UPDATED_TAG);t.setPadding(0,dp(6),0,dp(8));l.addView(t);}
 void updateClockViews(){
  for(View v:new View[]{root,previewPane})if(v!=null){
   TextView timer=v.findViewWithTag(COUNTDOWN_TAG);if(timer!=null)timer.setText(countdownText());
   TextView checked=v.findViewWithTag(UPDATED_TAG);if(checked!=null)checked.setText(checkedText());
  }
 }
 boolean positionChecksFresh(){
  return connected()&&NoticeRules.fresh(System.currentTimeMillis(),PresentationRules.timestamp(state.data.optString("checked_at","")));
 }
 JSONObject latestPositionCheck(int game){return connected()?PositionChecks.latest(state.data,gameKeys[game],System.currentTimeMillis()):null;}
 JSONObject latestDisplay(int game,boolean automatic){
  JSONObject live=latestFor(list("live"),game),check=latestPositionCheck(game);
  if(automatic){
   PresentationRules.Phase phase=previewPhase(game);
   if(phase==PresentationRules.Phase.WAITING)return null;
   if(phase!=PresentationRules.Phase.RESULT){
    long scheduled=previewSchedule()[game];
    return timestamp(check)>=0&&timestamp(check)>=scheduled?check:null;
   }
  }
  if(check==null)return live;
  long checked=timestamp(check),published=timestamp(live);
  if(checked>published)return check;
  if(checked==published&&!"complete".equals(check.optString("position_state")))return check;
  return live;
 }
 String visualSignature(){
  if(!connected())return connection+"|"+detail;
  StringBuilder s=new StringBuilder(connection);
  s.append('|').append(HistorySnapshot.temporaryOutage(state.data));
  for(String key:new String[]{"live","history","position_checks","agenda","federal_calendar","next","feed_status","source_health","archive_status","archive_count","history_scope","agenda_scope"})
   s.append('|').append(state.data.optString(key,""));
  return s.toString();
 }
 void rerenderPreservingScroll(){int y=scroll.getScrollY();render();scroll.post(()->scroll.scrollTo(0,y));}
 void observeResults(OnlineClient.State received){
  Map<String,String> next=new HashMap<>();JSONArray rows=received.data.optJSONArray("live");
  boolean changed=false;long now=System.currentTimeMillis();
  if(rows!=null)for(int i=0;i<rows.length();i++){
   JSONObject item=rows.optJSONObject(i);if(item==null||item.optBoolean("archived",false))continue;
   long draw=timestamp(item);if(draw<0||draw>now)continue;
   int game=Arrays.asList(gameKeys).indexOf(item.optString("game",""));if(game<0)continue;
   String key=gameKeys[game]+"|"+draw;StringBuilder fingerprint=new StringBuilder();
   int count=0;for(int p=0;p<(game==2?5:7);p++){String value=prize(item,p,game);if(!value.isEmpty())count++;fingerprint.append(value).append('|');}
   if(count<5)continue;
   String value=fingerprint.toString();next.put(key,value);
   if(baselineReady&&PresentationRules.recentResult(now,presentationTimestamp(item,received.data))&&!value.equals(seenResults.get(key)))changed=true;
  }
  // First sync/reconnect establishes a baseline; unchanged or archived data never triggers sound.
  seenResults.putAll(next);if(seenResults.size()>128){seenResults.clear();seenResults.putAll(next);}
  if(changed&&soundEnabled&&LocalOperation.automaticAudio(previewPaused,testMode,true))playTone();
  baselineReady=true;
 }
 void releaseTone(){if(tone!=null){try{tone.release();}catch(RuntimeException ignored){}tone=null;}if(localMedia!=null)localMedia.stopEffect();}
 void stopLocalAudio(){releaseTone();if(localMedia!=null)localMedia.stopAll();}
 void syncMusic(){
  if(localMedia==null)return;
  if(active&&musicEnabled&&LocalOperation.automaticAudio(previewPaused,testMode,connected())&&hasInternet())localMedia.playMusic(musicVolume);
  else localMedia.stopMusic();
 }
 void playTone(){
  if(!active||previewPaused||soundVolume==0)return;
  releaseTone();
  if(localMedia!=null&&localMedia.playEffect(soundVolume))return;
  try{
   ToneGenerator local=new ToneGenerator(AudioManager.STREAM_NOTIFICATION,soundVolume);tone=local;
   local.startTone(ToneGenerator.TONE_PROP_ACK,220);
   ui.postDelayed(()->{if(tone==local)releaseTone();},350);
  }catch(RuntimeException ignored){releaseTone();}
 }
 void toggleAuto(){cancelTransitions();autoPreview=!autoPreview;prefs.edit().putBoolean("auto_preview",autoPreview).apply();render();}
 void togglePause(){
  if(previewPaused){
   new AlertDialog.Builder(this).setTitle("Retomar prévia?")
     .setMessage(testMode?"O modo de teste continuará ativo. Nenhum resultado real será exibido na prévia.":"A prévia voltará a seguir os dados verificados e a modalidade escolhida.")
     .setNegativeButton("Cancelar",null).setPositiveButton("Retomar", (d,w)->setPaused(false)).show();
  }else setPaused(true);
 }
 void setPaused(boolean value){
  cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();previewPaused=value;
  if(previewPaused)stopLocalAudio();else syncMusic();
  prefs.edit().putBoolean("preview_paused",previewPaused).apply();render();
 }
 void toggleTestMode(){
  boolean desired=!testMode;
  new AlertDialog.Builder(this).setTitle(desired?"Ativar modo de teste local?":"Voltar ao modo real?")
   .setMessage(desired?"A prévia e a aba Ao vivo exibirão somente espaços vazios de ensaio, salvo se a pausa de segurança estiver ativa. O histórico real permanece separado. Não haverá publicação nem alteração do banco.":"Os dados verificados poderão reaparecer. A pausa de emergência continuará ativa se estiver ligada.")
   .setNegativeButton("Cancelar",null).setPositiveButton(desired?"Ativar teste":"Voltar ao real",(d,w)->{
    cancelTransitions();if(clipDialog!=null)clipDialog.dismiss();testMode=desired;
    prefs.edit().putBoolean("local_test_mode",testMode).apply();
    stopLocalAudio();if(!testMode)syncMusic();render();
   }).show();
 }
 void operationControls(LinearLayout l){
  LocalOperation.Output output=LocalOperation.output(previewPaused,testMode,connected());
  sub(l,output==LocalOperation.Output.EMERGENCY?"EMERGÊNCIA ATIVA · saída local bloqueada":testMode?"MODO TESTE · nenhum número real na prévia":output==LocalOperation.Output.OFFLINE?"MODO REAL · aguardando conexão":"MODO REAL · dados verificados");
  action(l,testMode?"Voltar ao modo real":"Ativar modo de teste",this::toggleTestMode);
  sub(l,"O modo e a pausa ficam salvos neste aparelho. Não alteram fontes, histórico, servidor ou OBS.");
 }
 void presentationControls(LinearLayout l){
  sub(l,autoPreview?"Prévia automática: entra na janela 10 min antes do horário de referência, exibe resultado por até 20 min após a observação válida e volta à espera. Alterna modalidades ativas por minuto.":"Prévia manual: acompanha a modalidade escolhida nas abas.");
  action(l,autoPreview?"Modo automático · ativado":"Modo automático · desativado",this::toggleAuto);
  action(l,previewPaused?"Retomar prévia":"Pausar prévia",this::togglePause);
  operationControls(l);
 }
 void audioControls(){
  LinearLayout l=card("Aviso sonoro","Som opcional somente para resultados verificados recebidos durante uso do aplicativo. Sem alertas para o histórico ou na primeira conexão.");
  Switch sw=new Switch(this);sw.setText("Som de atualização");sw.setTextColor(INK);sw.setChecked(soundEnabled);l.addView(sw);
  sw.setOnCheckedChangeListener((button,enabled)->{soundEnabled=enabled;prefs.edit().putBoolean("sound_enabled",enabled).apply();if(!enabled)releaseTone();});
  TextView volume=text("Volume: "+soundVolume+"%",13,INK,false);l.addView(volume);
  SeekBar bar=new SeekBar(this);bar.setMax(100);bar.setProgress(soundVolume);l.addView(bar);
  bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
   public void onProgressChanged(SeekBar seek,int progress,boolean fromUser){soundVolume=progress;volume.setText("Volume: "+progress+"%");}
   public void onStartTrackingTouch(SeekBar seek){}
   public void onStopTrackingTouch(SeekBar seek){prefs.edit().putInt("sound_volume",soundVolume).apply();}
  });
  action(l,"Testar som",this::playTone);
  musicControls();
 }
 void musicControls(){
  boolean available=localMedia!=null&&localMedia.musicAvailable;
  LinearLayout l=card("Música de fundo",available?"Faixa instrumental local recuperada da versão PC. Reprodução opcional em primeiro plano; não é áudio do OBS.":"Faixa original indisponível nesta compilação.");
  Switch sw=new Switch(this);sw.setText("Música local");sw.setTextColor(INK);sw.setChecked(musicEnabled&&available);sw.setEnabled(available);l.addView(sw);
  sw.setOnCheckedChangeListener((button,enabled)->{musicEnabled=enabled;prefs.edit().putBoolean("music_enabled",enabled).apply();syncMusic();});
  TextView volume=text("Volume da música: "+musicVolume+"%",13,INK,false);l.addView(volume);
  SeekBar bar=new SeekBar(this);bar.setMax(100);bar.setProgress(musicVolume);bar.setEnabled(available);l.addView(bar);
  bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener(){
   public void onProgressChanged(SeekBar seek,int progress,boolean fromUser){musicVolume=progress;volume.setText("Volume da música: "+progress+"%");if(localMedia!=null)localMedia.setMusicVolume(progress);}
   public void onStartTrackingTouch(SeekBar seek){}
   public void onStopTrackingTouch(SeekBar seek){prefs.edit().putInt("music_volume",musicVolume).apply();}
  });
  sub(l,"Desativada por padrão. Pausa local, perda de conexão ou de foco sonoro interrompem a reprodução.");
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
  String v=(String)raw;return SnapshotRules.validPrize(gameKeys[game],i,v)?v:"";
 }
 String attribution(JSONObject item){
  if(item==null)return "";
  JSONArray s=item.optJSONArray("sources");String names="";if(s!=null)for(int i=0;i<s.length();i++){if(i>0)names+=" · ";names+=s.optString(i,"");}
  return item.optString("status","Publicado")+(names.isEmpty()?"":" • "+names);
 }
 void prizeTable(LinearLayout l,JSONObject item,int game,boolean compact){
  int count=game==2?5:7;
  if(item!=null){
   sub(l,attribution(item));int filled=0;for(int p=0;p<count;p++)if(!prize(item,p,game).isEmpty())filled++;
   sub(l,filled+" de "+count+" posições disponíveis");
   if(item.optBoolean("position_check",false)){displayedPositionChecks=true;sub(l,"Conferência individual · campos não confirmados ficam vazios. Não é um anúncio oficial.");}
  }
  LinearLayout head=new LinearLayout(this);head.setPadding(dp(9),dp(7),dp(9),dp(7));head.setBackground(box(0xfff9dcf3,LINE,8));l.addView(head);
  TextView pos=text("PRÊMIO",10,MUTED,true),val=text(game==2?"BILHETE":"MILHAR / CENTENA",10,MUTED,true);
  head.addView(pos,new LinearLayout.LayoutParams(0,-2,1));head.addView(val,new LinearLayout.LayoutParams(0,-2,2));
  for(int i=0;i<count;i++){
   String number=prize(item,i,game);LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);
   LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.topMargin=dp(4);l.addView(row,rp);
   String posLabel=(i+1)+"º prêmio";
   JSONArray checks=item==null?null:item.optJSONArray("position_statuses");
   if(checks!=null){String st=checks.optString(i,"");posLabel+="\n"+("confirmed".equals(st)?"Conferido":"conflict".equals(st)?"Conflito":"withheld".equals(st)?"Bloqueado":"Pendente");}
   TextView posText=text(posLabel,compact?11:14,INK,true);posText.setPadding(dp(8),dp(6),dp(4),dp(6));row.addView(posText,new LinearLayout.LayoutParams(0,-2,1));
   TextView value=text(number.isEmpty()?"—":number,compact?16:23,number.isEmpty()?MUTED:INK,true);value.setGravity(Gravity.CENTER);value.setMinHeight(dp(compact?28:39));value.setBackground(box(number.isEmpty()?0xfff7e9f4:GOLD,number.isEmpty()?LINE:0xffe8bf14,7));
   value.setContentDescription((i+1)+"º prêmio: "+(number.isEmpty()?"indisponível":number));
   if(game!=2&&!number.isEmpty()){
    LinearLayout cell=column();cell.setBackground(box(GOLD,0xffe8bf14,7));
    value.setBackgroundColor(Color.TRANSPARENT);cell.addView(value,new LinearLayout.LayoutParams(-1,-2));
    TextView animal=text(PresentationRules.animalLabel(number),compact?10:14,INK,true);animal.setGravity(Gravity.CENTER);
    animal.setPadding(dp(2),0,dp(2),dp(5));
    Bitmap art=localMedia==null?null:localMedia.animalArt(number);
    if(art!=null){
     LinearLayout artRow=new LinearLayout(this);artRow.setGravity(Gravity.CENTER);artRow.setPadding(dp(2),0,dp(2),dp(4));
     ImageView icon=new AnimalMotionView(this,PresentationRules.animalGroup(number),animalMotionEnabled&&i==0&&(selected==0||selected==1||previewPane!=null)&&!previewPaused&&!testMode&&connected());icon.setImageBitmap(art);icon.setScaleType(ImageView.ScaleType.FIT_CENTER);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
     int size=dp(compact?26:42);artRow.addView(icon,new LinearLayout.LayoutParams(size,size));
     LinearLayout.LayoutParams ap=new LinearLayout.LayoutParams(-2,-2);ap.leftMargin=dp(3);artRow.addView(animal,ap);cell.addView(artRow);
    }else cell.addView(animal);
    row.addView(cell,new LinearLayout.LayoutParams(0,-2,2));
   }else row.addView(value,new LinearLayout.LayoutParams(0,-2,2));
  }
 }
 LinearLayout stage(){
  LinearLayout frame=column();frame.setPadding(dp(15),dp(14),dp(15),dp(14));frame.setBackground(gradient(0xff7c005f,0xff260d39,15));
  TextView brand=text("PALPITES HOJE DA",11,Color.WHITE,true);brand.setGravity(Gravity.CENTER);frame.addView(brand);
  TextView name=text("✦  KIARA  ✦",30,GOLD,true);name.setGravity(Gravity.CENTER);frame.addView(name);
  TextView band=text("RESULTADOS DAS LOTERIAS",12,INK,true);band.setGravity(Gravity.CENTER);band.setPadding(dp(6),dp(8),dp(6),dp(8));band.setBackground(box(GOLD,GOLD,7));frame.addView(band);
  int game=previewGame();lastPreviewGame=game;lastPreviewPhase=phaseKey(game);
  PresentationRules.Phase phase=previewPhase(game);
  LocalOperation.Output output=LocalOperation.output(previewPaused,testMode,connected());
  JSONObject item=output!=LocalOperation.Output.REAL?null:latestDisplay(game,autoPreview);
  String waitingHeading=autoPreview&&phase==PresentationRules.Phase.DELAYED?"RESULTADO ATRASADO":autoPreview&&phase==PresentationRules.Phase.PENDING?"RESULTADOS · AGUARDANDO PUBLICAÇÃO":"AGUARDANDO RESULTADOS";
  TextView heading=text(previewPaused?"PRÉVIA PAUSADA":testMode?"MODO TESTE · SEM RESULTADOS REAIS":item==null?waitingHeading:item.optString("label",games[game]),17,Color.WHITE,true);heading.setGravity(Gravity.CENTER);heading.setPadding(0,dp(14),0,dp(10));frame.addView(heading);
  boolean resultWindow=autoPreview&&output==LocalOperation.Output.REAL&&(phase==PresentationRules.Phase.PENDING||phase==PresentationRules.Phase.DELAYED||phase==PresentationRules.Phase.RESULT);
  String sourceText=previewPaused?"Emergência local · números ocultos":testMode?"Ensaio local · nenhum resultado publicado":item!=null?games[game]+" • "+item.optString("date","")+" • Resultado recebido":!connected()?"Conexão indisponível":resultWindow?games[game]+" • Horário de referência · aguardando fonte":autoPreview?games[game]+" • Fora da janela de apresentação":games[game]+" • Nenhuma extração verificada";
  TextView source=text(sourceText,12,0xfff3cbe5,false);source.setGravity(Gravity.CENTER);frame.addView(source);
  addCountdown(frame,GOLD);
  LinearLayout scene=new LinearLayout(this);scene.setGravity(Gravity.CENTER_VERTICAL);
  LinearLayout.LayoutParams sceneParams=new LinearLayout.LayoutParams(-1,-2);sceneParams.topMargin=dp(8);frame.addView(scene,sceneParams);
  KiaraVideo avatar=new KiaraVideo(this,item!=null||resultWindow);
  LinearLayout.LayoutParams avatarParams=new LinearLayout.LayoutParams(0,dp(item==null&&!resultWindow?148:196),1);
  avatarParams.rightMargin=dp(8);scene.addView(avatar,avatarParams);
  LinearLayout table=column();table.setPadding(dp(5),dp(5),dp(5),dp(5));table.setBackground(box(PANEL,LINE,8));
  scene.addView(table,new LinearLayout.LayoutParams(0,-2,2));
  if(item!=null||resultWindow||output==LocalOperation.Output.TEST)prizeTable(table,item,game,true);
  else {TextView waiting=text(previewPaused?"Prévia pausada":"Aguardando publicação",15,INK,true);waiting.setGravity(Gravity.CENTER);table.addView(waiting);sub(table,previewPaused?"Use Retomar prévia na Central.":"Os resultados confirmados aparecerão aqui.");}
  TextView footer=text(previewPaused?"PAUSA DE SEGURANÇA":testMode?"TESTE LOCAL · NÃO PUBLICAR":connected()?"●  CONSULTA ONLINE":"○  AGUARDANDO CONEXÃO",11,GOLD,true);footer.setGravity(Gravity.CENTER);footer.setPadding(0,dp(14),0,0);frame.addView(footer);
  return frame;
 }
 TransitionRules.Scene transitionScene(){
  int activeGames=0,confirmed=0,countdown=0;long now=System.currentTimeMillis();
  long[] schedule=previewSchedule();
  for(int i=0;i<3;i++){
   PresentationRules.Phase phase=previewPhase(i);
   if(phase==PresentationRules.Phase.WAITING)continue;
   activeGames++;
   if(phase==PresentationRules.Phase.RESULT)confirmed++;
   if(phase==PresentationRules.Phase.PENDING&&schedule[i]>now)countdown++;
  }
  if(activeGames==0)return TransitionRules.Scene.WAITING;
  if(confirmed==activeGames)return TransitionRules.Scene.CONFIRMED;
  if(countdown==activeGames)return TransitionRules.Scene.COUNTDOWN;
  return TransitionRules.Scene.ACTIVE;
 }
 boolean transitionAllowed(){return active&&connected()&&autoPreview&&!previewPaused&&!testMode&&transitionsEnabled&&(selected==0||previewPane!=null)&&clipDialog==null;}
 void cancelTransitions(){
  transitionRules.step(false,null);lastTransitionScene=null;nextTransition=TransitionRules.Action.NONE;
  if(activeClip!=null){activeClip.finish();activeClip=null;}
 }
 void updateTransitions(){
  if(activeClip!=null){activeClip.finish();activeClip=null;transitionRules.finished();}
  lastTransitionScene=transitionScene();
  nextTransition=transitionRules.step(transitionAllowed(),lastTransitionScene);
 }
 View wrappedStage(boolean allowClip){
  FrameLayout frame=new FrameLayout(this);
  frame.addView(stage(),new FrameLayout.LayoutParams(-1,-2));
  if(allowClip&&(nextTransition==TransitionRules.Action.OPENING||nextTransition==TransitionRules.Action.CLOSING)){
   String path=nextTransition==TransitionRules.Action.OPENING?"kiara/vinhetas/abertura.mp4":"kiara/vinhetas/encerramento.mp4";
   activeClip=new TransitionClip(this,path);frame.addView(activeClip,new FrameLayout.LayoutParams(-1,-1));
   nextTransition=TransitionRules.Action.NONE;
  }
  return frame;
 }
 void previewClip(String filename){
  if(clipDialog!=null||!active||previewPaused||!connected())return;
  cancelTransitions();Dialog d=new Dialog(this);clipDialog=d;
  LinearLayout wrap=column();wrap.setPadding(dp(12),dp(12),dp(12),dp(12));wrap.setBackgroundColor(BG);
  wrap.addView(text("Vinheta de ensaio · reprodução silenciosa",14,INK,true));
  TransitionClip clip=new TransitionClip(this,"kiara/vinhetas/"+filename);
  wrap.addView(clip,new LinearLayout.LayoutParams(-1,dp(220)));
  action(wrap,"Fechar vinheta",d::dismiss);
  d.setOnDismissListener(v->{clip.finish();clipDialog=null;cancelTransitions();});
  d.setContentView(wrap);d.show();
 }
 void animalLibraryControls(){
  int available=0;
  for(int group=1;group<=25;group++)if(localMedia.animalArtForGroup(group)!=null)available++;
  LinearLayout p=card("Biblioteca dos 25 animais",available+" de 25 ilustrações locais disponíveis · movimentos 2D recuperados da etapa 13.");
  Switch sw=new Switch(this);sw.setText("Movimento do animal em destaque");sw.setTextColor(INK);sw.setChecked(animalMotionEnabled);p.addView(sw);
  sw.setOnCheckedChangeListener((v,on)->{animalMotionEnabled=on;prefs.edit().putBoolean("animal_motion_enabled",on).apply();});
  action(p,"Abrir biblioteca de animais",this::openAnimalLibrary);
  sub(p,"A biblioteca não representa uma extração. Movimentos desativados por padrão e respeitam a configuração de animações do Android.");
 }
 void openAnimalLibrary(){
  if(animalLibraryDialog!=null)return;
  Dialog dialog=new Dialog(this);animalLibraryDialog=dialog;
  LinearLayout wrap=column();wrap.setPadding(dp(16),dp(16),dp(16),dp(16));wrap.setBackgroundColor(BG);
  wrap.addView(text("Biblioteca de animais · prévia da arte",17,INK,true));
  Spinner selector=new Spinner(this);String[] names=new String[25];for(int i=0;i<25;i++)names[i]=PresentationRules.animalLabelForGroup(i+1);
  ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,names);
  adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);selector.setAdapter(adapter);wrap.addView(selector);
  FrameLayout image=new FrameLayout(this);wrap.addView(image,new LinearLayout.LayoutParams(-1,dp(200)));
  TextView caption=text("",13,INK,false);wrap.addView(caption);
  selector.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
   public void onItemSelected(AdapterView<?> parent,View view,int position,long id){
    int group=position+1;image.removeAllViews();
    Bitmap art=localMedia.animalArtForGroup(group);
    if(art==null){caption.setText("Arte indisponível · "+names[position]);return;}
    AnimalMotionView icon=new AnimalMotionView(MainActivity.this,group,true);icon.setScaleType(ImageView.ScaleType.FIT_CENTER);icon.setImageBitmap(art);
    icon.setContentDescription("Ilustração de "+names[position]);image.addView(icon,new FrameLayout.LayoutParams(-1,-1));
    caption.setText(names[position]+" · movimento 2D original · "+AnimalMotion.duration(group)+" ms");
   }
   public void onNothingSelected(AdapterView<?> parent){image.removeAllViews();caption.setText("Selecione um animal.");}
  });
  action(wrap,"Fechar biblioteca",dialog::dismiss);
  dialog.setOnDismissListener(v->{image.removeAllViews();animalLibraryDialog=null;});
  dialog.setContentView(wrap);dialog.show();Window w=dialog.getWindow();if(w!=null)w.setLayout(-1,-2);
 }
 void transitionControls(){
  LinearLayout p=card("Vinhetas recuperadas","Abertura e encerramento originais de ensaio do PC. Não são a arte final aprovada.");
  Switch sw=new Switch(this);sw.setText("Vinhetas automáticas na prévia");sw.setChecked(transitionsEnabled);p.addView(sw);
  sw.setOnCheckedChangeListener((v,on)->{transitionsEnabled=on;prefs.edit().putBoolean("transitions_enabled",on).apply();cancelTransitions();});
  action(p,"Ver abertura de ensaio",()->previewClip("abertura.mp4"));
  action(p,"Ver encerramento de ensaio",()->previewClip("encerramento.mp4"));
  sub(p,"Desativadas por padrão; não iniciam transmissão. Interrompidas por dados novos, perda de conexão ou pausa.");
 }
 void fullPreview(){
  if(previewDialog!=null&&previewDialog.isShowing())return;
  Dialog d=new Dialog(this);previewDialog=d;LinearLayout wrap=column();wrap.setPadding(dp(12),dp(12),dp(12),dp(12));wrap.setBackgroundColor(BG);
  ScrollView pane=new ScrollView(this);previewPane=pane;pane.addView(wrappedStage(false));wrap.addView(pane,new LinearLayout.LayoutParams(-1,0,1));
  action(wrap,"Fechar prévia",d::dismiss);
  d.setOnDismissListener(v->{cancelTransitions();previewPane=null;previewDialog=null;});
  d.setContentView(wrap);d.show();Window w=d.getWindow();if(w!=null)w.setLayout(-1,-1);
 }
 void liveResults(){
  filters();
  if(previewPaused){card("PAUSA DE SEGURANÇA","A saída de resultados está bloqueada neste aparelho. O histórico confirmado permanece separado.");return;}
  if(testMode){LinearLayout p=card("MODO TESTE · SEM RESULTADOS REAIS","Estrutura de ensaio isolada. Nenhum resultado recebido será exibido nesta aba.");prizeTable(p,null,modality,false);return;}
  JSONObject item=latestDisplay(modality,false);
  if(item==null)card("Nenhum dado disponível",connected()?"Nenhuma extração de "+games[modality]+" publicada.":detail);
  LinearLayout panel=card(games[modality].toUpperCase(new Locale("pt","BR")),item==null?"Aguardando publicação":item.optString("label","Extração")+"  •  "+item.optString("date",""));
  prizeTable(panel,item,modality,false);
  addChecked(panel);
  sub(panel,"Somente dados recebidos do servidor. Campos vazios não representam resultados.");
 }
 String fortalezaDay(long millis){
  SimpleDateFormat f=new SimpleDateFormat("yyyy-MM-dd",Locale.ROOT);f.setTimeZone(TimeZone.getTimeZone("America/Fortaleza"));return f.format(new Date(millis));
 }
 void dailySummary(JSONArray a,String day,boolean cached){
  if(a==null)return;
  int[] counts=new int[3];long[] latest={-1L,-1L,-1L};
  Set<String> unique=new HashSet<>();long now=System.currentTimeMillis();
  if(a!=null)for(int i=0;i<a.length();i++){
   JSONObject item=a.optJSONObject(i);if(item==null)continue;long t=timestamp(item);
   int game=Arrays.asList(gameKeys).indexOf(item.optString("game",""));
   if(game<0||t<0||t>now||!day.equals(fortalezaDay(t))||!unique.add(gameKeys[game]+"|"+t))continue;
   counts[game]++;latest[game]=Math.max(latest[game],t);
  }
  LinearLayout p=card("Resumo do dia",day+" · Fortaleza · "+(cached?"cópia local não revalidada":"registros recebidos do servidor"));
  SimpleDateFormat f=new SimpleDateFormat("HH:mm",Locale.ROOT);f.setTimeZone(TimeZone.getTimeZone("America/Fortaleza"));
  for(int g=0;g<3;g++)sub(p,games[g]+" · "+counts[g]+" registro(s)"+(latest[g]>=0?" · último às "+f.format(new Date(latest[g])):""));
  sub(p,"Resumo dos registros recebidos, não garantia de cobertura de todas as extrações.");
 }
 void history(){
  filters();historyDayFilters();
  JSONArray a=connected()?HistorySnapshot.currentHistory(state.data,System.currentTimeMillis()):null;displayedSnapshot=-1L;
  boolean cached=false;
  if(a==null){
   HistorySnapshot.Copy copy=historySnapshot.read(System.currentTimeMillis());
   if(copy!=null){
    a=copy.rows;cached=true;displayedSnapshot=copy.checked;
    card("Cópia local do histórico","Última consulta "+formatSnapshotTime(copy.checked)+". Dados antigos, não revalidados. Correções posteriores podem não estar incluídas. Nunca usados na tela Ao vivo.");
   }else card("Histórico indisponível","Nenhuma cópia local válida. Aguarde uma nova consulta verificada do servidor.");
  }
  long now=System.currentTimeMillis();String day=SnapshotRules.dayOffset(now,historyDay==2?-1:0);
  dailySummary(a,day,cached);
  boolean found=false;
  if(a!=null)for(int i=0;i<Math.min(a.length(),SnapshotRules.MAX_ROWS);i++){
   JSONObject e=a.optJSONObject(i);
   if(e==null||!gameKeys[modality].equalsIgnoreCase(e.optString("game")))continue;
   long time=timestamp(e);
   if(time<0||time>now||(historyDay!=0&&!day.equals(SnapshotRules.day(time))))continue;
   found=true;LinearLayout l=card(e.optString("label","Extração"),e.optString("date",""));if(cached)sub(l,"Cópia local · não revalidada");prizeTable(l,e,modality,true);
  }
  if(!found)card("Nenhum dado disponível",a!=null?"Nenhum registro de "+games[modality]+" no período selecionado.":detail);
 }
 void historyDayFilters(){
  LinearLayout row=new LinearLayout(this);content.addView(row);
  String[] names={"Todos","Hoje","Ontem"};
  for(int i=0;i<names.length;i++){
   final int id=i;TextView t=text(names[i],13,i==historyDay?Color.WHITE:INK,true);
   t.setGravity(Gravity.CENTER);t.setMinHeight(dp(44));t.setBackground(box(i==historyDay?PINK:PANEL,i==historyDay?PINK:LINE,10));
   LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMargins(dp(2),0,dp(2),dp(8));row.addView(t,p);
   t.setContentDescription("Histórico "+names[i]);t.setOnClickListener(v->{historyDay=id;render();scroll.scrollTo(0,0);});
  }
 }
 String formatSnapshotTime(long time){
  SimpleDateFormat f=new SimpleDateFormat("dd/MM/yyyy HH:mm:ss",new Locale("pt","BR"));f.setTimeZone(TimeZone.getTimeZone("America/Fortaleza"));
  return f.format(new Date(time));
 }
 void noticePanel(){
  boolean enabled=BackgroundNoticeJob.enabled(this),permitted=BackgroundNoticeJob.permitted(this);
  LinearLayout p=card("Notificações em segundo plano",enabled?(permitted?"Ativadas · consulta periódica do próprio servidor":"Ativadas, mas bloqueadas nas permissões do Android"):"Desativadas por padrão");
  sub(p,"Consulta periódica de aproximadamente 15 minutos ou mais, conforme bateria, internet e agendamento do Android. Não promete entrega instantânea nem mostra números nas notificações.");
  action(p,enabled?"Desativar notificações":"Ativar notificações",()->{
   if(BackgroundNoticeJob.enabled(this)){BackgroundNoticeJob.disable(this);render();return;}
   if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED){
    requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},BackgroundNoticeJob.PERMISSION_REQUEST);
   }else enableNotices();
  });
  sub(p,"A primeira consulta estabelece a referência; teste, emergência, dados antigos e repetidos não geram avisos.");
 }
 void enableNotices(){
  if(BackgroundNoticeJob.enable(this)){
   if(connected())BackgroundNoticeJob.accept(this,state.data,System.currentTimeMillis(),false);
   Toast.makeText(this,"Notificações agendadas",Toast.LENGTH_SHORT).show();
  }else Toast.makeText(this,"Agendamento indisponível. Confira as permissões do Android.",Toast.LENGTH_LONG).show();
  render();
 }
 @Override public void onRequestPermissionsResult(int requestCode,String[] permissions,int[] grantResults){
  super.onRequestPermissionsResult(requestCode,permissions,grantResults);
  if(requestCode==BackgroundNoticeJob.PERMISSION_REQUEST){
   if(grantResults.length>0&&grantResults[0]==android.content.pm.PackageManager.PERMISSION_GRANTED)enableNotices();
   else {Toast.makeText(this,"Notificações não ativadas.",Toast.LENGTH_SHORT).show();render();}
  }
 }
 void recoveryPanel(){
  HistorySnapshot.Copy copy=historySnapshot.read(System.currentTimeMillis());
  LinearLayout p=card("Recuperação e diagnóstico",copy==null?"Cópia local ainda indisponível.":"Cópia de "+copy.rows.length()+" registros · "+formatSnapshotTime(copy.checked));
  sub(p,"Retenção máxima da cópia local: 24 horas desde a consulta. Uma nova resposta válida substitui a cópia. Durante indisponibilidade temporária, a cópia válida é preservada e identificada como antiga.");
  action(p,"Limpar cópia local",()->new AlertDialog.Builder(this).setTitle("Limpar somente a cópia local?").setMessage("O histórico do servidor e as configurações ficam intactos.").setNegativeButton("Cancelar",null).setPositiveButton("Limpar",(d,w)->{historySnapshot.clear();render();}).show());
  action(p,"Compartilhar diagnóstico",this::shareDiagnostic);
 }
 void shareDiagnostic(){
  StringBuilder report=new StringBuilder("KIARA · Diagnóstico de funcionamento\n");
  try{report.append("Versão: ").append(getPackageManager().getPackageInfo(getPackageName(),0).versionName).append('\n');}catch(Exception ignored){}
  report.append("Android API: ").append(Build.VERSION.SDK_INT).append('\n');
  report.append("Conexão: ").append(connection).append('\n').append(checkedText()).append('\n');
  report.append("Modo local: ").append(LocalOperation.output(previewPaused,testMode,connected()).name()).append('\n');
  if(connected()){
   for(String key:new String[]{"feed_status","archive_status","history_scope"})report.append(key).append(": ").append(state.data.optString(key,"não informado")).append('\n');
   for(String key:new String[]{"live","history","agenda"}){JSONArray rows=list(key);report.append(key).append(": ").append(rows==null?0:rows.length()).append(" registros\n");}
   JSONObject health=state.data.optJSONObject("source_health");
   if(health!=null){Iterator<String> keys=health.keys();while(keys.hasNext()){JSONObject v=health.optJSONObject(keys.next());if(v!=null)report.append(v.optString("name")).append(" / ").append(v.optString("game")).append(": ").append(v.optString("status")).append('\n');}}
  }
  HistorySnapshot.Copy copy=historySnapshot.read(System.currentTimeMillis());
  report.append("Cópia local: ").append(copy==null?"indisponível":copy.rows.length()+" registros, "+formatSnapshotTime(copy.checked)).append('\n');
  report.append("Sem números de premiações, credenciais, identificadores pessoais ou gravações.");
  Intent share=new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_SUBJECT,"Diagnóstico Kiara").putExtra(Intent.EXTRA_TEXT,report.toString());
  startActivity(Intent.createChooser(share,"Compartilhar diagnóstico"));
 }
 void sourcesPanel(){
  if(!connected()){card("Fontes",detail);return;}
  LinearLayout p=card("Fontes e histórico",state.data.optString("feed_status","Sem informação de coleta"));
  addChecked(p);
  sub(p,"Banco de histórico · "+state.data.optString("archive_status","não informado"));
  if(state.data.has("archive_count"))sub(p,"Registros verificados no arquivo · "+state.data.optInt("archive_count",0));
  sub(p,state.data.optString("history_scope","Histórico conforme dados recebidos"));
  JSONObject h=state.data.optJSONObject("source_health");if(h!=null){Iterator<String> keys=h.keys();while(keys.hasNext()){JSONObject v=h.optJSONObject(keys.next());if(v!=null)sub(p,v.optString("name")+" / "+v.optString("game")+" • "+v.optString("status"));}}
 }
 void schedule(){
  JSONArray a=list("agenda");
  addCountdown(card("Próxima extração",next()),PINK);
  card("Programação de divulgação informada","Federal: quarta-feira, 20h; domingo, 11h (horário de Brasília). Esta referência editorial não confirma a realização de sorteios. Consulte o calendário oficial para datas e exceções.");
  if(connected())card("Horários de referência",state.data.optString("agenda_scope","Horários informados pelo servidor"));
  if(a==null||a.length()==0){card("Nenhum dado disponível",connected()?"Nenhum horário publicado pelo servidor.":detail);return;}
  for(int i=0;i<Math.min(a.length(),100);i++){JSONObject e=a.optJSONObject(i);if(e!=null)card(e.optString("label","Extração"),e.optString("date",""));}
 }
 void render(){
  if(content==null)return;
  displayedPositionChecks=false;
  updateTransitions();
  if(previewPane!=null){previewPane.removeAllViews();previewPane.addView(wrappedStage(true));}
  status.setText(connection);status.setTextColor(connected()?0xff127953:INK);
  status.setBackground(box(connected()?0xffe1f5e9:0xfff9dcf3,connected()?0xffa6c9b1:LINE,12));
  for(int i=0;i<nav.getChildCount();i++){TextView t=(TextView)nav.getChildAt(i);t.setTextColor(i==selected?Color.WHITE:INK);t.setBackground(box(i==selected?PINK:PANEL,i==selected?PINK:PANEL,10));}
  content.removeAllViews();
  if(testMode)card("Modo de teste local","Prévia e Ao vivo isoladas. Histórico e agenda continuam sendo consultas reais identificadas.");
  switch(selected){
   case 0:
    title("CENTRAL DE TRANSMISSÃO","Kiara ao vivo");
    LinearLayout preview=card("Prévia da transmissão","");preview.addView(wrappedStage(previewPane==null));
    sub(preview,"Personagem Kiara • vídeo original incorporado");
    action(preview,"Abrir prévia em tela cheia",this::fullPreview);
    presentationControls(card("Controle da prévia",""));
    LinearLayout nextCard=card("Próxima extração",next());action(nextCard,"Ver agenda",()->openTab(3));
    LinearLayout results=card("Últimos resultados",connected()?"Consulta online por modalidade":detail);
    action(results,"Abrir resultados",()->openTab(1));
    LinearLayout hist=card("Histórico de extrações","Consulte resultados publicados.");action(hist,"Abrir histórico",()->openTab(2));
    addChecked(card("Conexão",detail));break;
   case 1:title("RESULTADOS DAS LOTERIAS","Ao vivo");liveResults();break;
   case 2:title("FONTES E HISTÓRICO","Histórico");history();break;
   case 3:title("HORÁRIOS E EXTRAÇÕES","Agenda");schedule();break;
   default:title("CENTRAL KIARA","Mais");
    card("Sistema","Android independente • HTTPS • sem configuração de IP");
    action(card("Conexão",detail),"Atualizar agora",()->refresh());
    card("Visual","Identidade do painel PC. Vídeos originais incorporados; reprodução silenciosa e automática.");
    audioControls();
    transitionControls();
    presentationControls(card("Controle da prévia",""));
    card("Captura ao vivo","Consulta de resultados verificados. A interface aceita conferência por posição quando o servidor autorizado a fornece. Reconhecimento de anúncios ainda não integrado.");
    LinearLayout pc=card("Controle do PC","Conexão opcional na rede local com o PC compatível. Não usa o servidor público.");
    if(testMode)sub(pc,"Controle real bloqueado no modo de teste.");
    else action(pc,"Conectar ao PC / OBS",()->{if(active&&pcRemotePanel==null)pcRemotePanel=new PcRemotePanel(this);});
    sourcesPanel();
    recoveryPanel();
    noticePanel();
    animalLibraryControls();
    break;
  }
 }
}


/** Original assets are assembled privately; missing media never creates a fake result. */
final class KiaraLocalMedia {
 private static final String MUSIC="kiara/audio/ambiente.wav",EFFECT="kiara/audio/bingo.wav";
 private final Context context;
 private final AudioManager manager;
 private final AudioAttributes attrs=new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
 private final LruCache<String,Bitmap> artwork=new LruCache<String,Bitmap>(2*1024*1024){
  @Override protected int sizeOf(String key,Bitmap value){return value.getByteCount();}
 };
 private final Set<String> missing=new HashSet<>();
 final boolean musicAvailable,effectAvailable;
 private AudioFocusRequest focus;
 private MediaPlayer music,effect;
 private boolean musicReady;
 private int volume=25;
 KiaraLocalMedia(Context context){
  this.context=context;manager=(AudioManager)context.getSystemService(Context.AUDIO_SERVICE);
  musicAvailable=exists(MUSIC);effectAvailable=exists(EFFECT);
 }
 private boolean exists(String name){try(AssetFileDescriptor fd=context.getAssets().openFd(name)){return fd.getLength()>0;}catch(Exception e){return false;}}
 Bitmap animalArt(String number){return animalArtForGroup(PresentationRules.animalGroup(number));}
 Bitmap animalArtForGroup(int group){
  String path=PresentationRules.animalAssetForGroup(group);if(path.isEmpty()||missing.contains(path))return null;
  Bitmap b=artwork.get(path);if(b!=null)return b;
  try(InputStream in=context.getAssets().open(path)){
   BitmapFactory.Options opts=new BitmapFactory.Options();opts.inSampleSize=2;
   b=BitmapFactory.decodeStream(in,null,opts);
   if(b!=null){artwork.put(path,b);return b;}
  }catch(Exception ignored){}
  missing.add(path);return null;
 }
 private boolean acquire(boolean loop){
  if(focus!=null)return true;
  AudioFocusRequest candidate=new AudioFocusRequest.Builder(loop?AudioManager.AUDIOFOCUS_GAIN:AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
   .setAudioAttributes(attrs).setOnAudioFocusChangeListener(change->{if(change<0)stopAll();}).build();
  try{if(manager.requestAudioFocus(candidate)!=AudioManager.AUDIOFOCUS_REQUEST_GRANTED)return false;focus=candidate;return true;}
  catch(RuntimeException e){return false;}
 }
 private void abandonIfIdle(){
  if(music==null&&effect==null&&focus!=null){AudioFocusRequest old=focus;focus=null;try{manager.abandonAudioFocusRequest(old);}catch(RuntimeException ignored){}}
 }
 private static void dispose(MediaPlayer p){if(p!=null)try{p.release();}catch(RuntimeException ignored){}}
 private MediaPlayer player(String path)throws Exception{
  MediaPlayer p=new MediaPlayer();
  try(AssetFileDescriptor fd=context.getAssets().openFd(path)){
   p.setAudioAttributes(attrs);p.setDataSource(fd.getFileDescriptor(),fd.getStartOffset(),fd.getLength());return p;
  }catch(Exception e){dispose(p);throw e;}
 }
 void setMusicVolume(int value){
  volume=Math.max(0,Math.min(100,value));if(musicReady&&music!=null)try{music.setVolume(volume/100f,volume/100f);}catch(RuntimeException e){stopMusic();}
 }
 void playMusic(int value){
  setMusicVolume(value);if(!musicAvailable||music!=null)return;
  // An explicit music start takes precedence over a transient local test sound.
  stopEffect();if(!acquire(true))return;
  try{
   MediaPlayer p=player(MUSIC);music=p;musicReady=false;
   p.setOnPreparedListener(m->{if(music!=m)return;try{musicReady=true;m.setLooping(true);m.setVolume(volume/100f,volume/100f);m.start();Log.i("KIARA_AUDIO","music_started");}catch(RuntimeException e){stopMusic();}});
   p.setOnErrorListener((m,w,x)->{if(music==m)stopMusic();return true;});p.prepareAsync();
  }catch(Exception e){stopMusic();}
 }
 boolean playEffect(int value){
  if(!effectAvailable)return false;
  stopEffect();if(!acquire(music!=null))return true;
  try{
   MediaPlayer p=player(EFFECT);effect=p;float gain=Math.max(0,Math.min(100,value))/100f;
   p.setOnPreparedListener(m->{if(effect!=m)return;try{m.setVolume(gain,gain);m.start();Log.i("KIARA_AUDIO","effect_started");}catch(RuntimeException e){stopEffect();}});
   p.setOnCompletionListener(m->{if(effect==m)stopEffect();});
   p.setOnErrorListener((m,w,x)->{if(effect==m)stopEffect();return true;});p.prepareAsync();
  }catch(Exception e){stopEffect();}
  return true;
 }
 void stopMusic(){MediaPlayer p=music;music=null;musicReady=false;dispose(p);if(p!=null)Log.i("KIARA_AUDIO","music_stopped");abandonIfIdle();}
 void stopEffect(){MediaPlayer p=effect;effect=null;dispose(p);abandonIfIdle();}
 void stopAll(){stopMusic();stopEffect();}
}
