package br.com.kiara.online;

import android.app.*;
import android.text.InputType;
import android.view.WindowManager;
import android.widget.*;
import java.util.concurrent.*;

/** Operator-initiated, separate from automatic preview and online feed. */
final class PcRemotePanel {
 final MainActivity a;final Dialog d;final PcPairingVault vault;
 final ExecutorService worker=Executors.newSingleThreadExecutor();
 final TextView status;final EditText code;final Button pair,read,openObs,connectObs,emergency,auto,forget,exit;
 volatile boolean closed;boolean busy;volatile PcRemoteClient client;volatile PcRemoteClient.Status observed;
 interface Job{String run()throws Exception;}
 PcRemotePanel(MainActivity activity){
  a=activity;vault=new PcPairingVault(a);d=new Dialog(a);d.setTitle("Controle do PC • rede local");
  LinearLayout layout=a.column();layout.setPadding(a.dp(16),a.dp(12),a.dp(16),a.dp(16));
  layout.addView(a.text("Conexão privada com o computador",18,a.INK,true));
  layout.addView(a.text("Inicie a conexão Mobile no painel do PC compatível 4.2.1. Cole o código KIARA2 emitido no próprio PC. Não é a senha do OBS.",13,a.MUTED,false));
  status=a.text("Verificando pareamento salvo…",14,a.INK,true);layout.addView(status);
  code=new EditText(a);code.setSingleLine(true);code.setHint("Código de pareamento KIARA2");code.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);code.setSaveEnabled(false);layout.addView(code);
  pair=button(layout,"Parear",this::pair);
  read=button(layout,"Consultar estado real",this::read);
  openObs=button(layout,"Abrir OBS Studio no PC",()->ask(PcRemoteClient.OPEN_OBS));
  connectObs=button(layout,"Conectar Kiara ao OBS",()->ask(PcRemoteClient.CONNECT_OBS));
  emergency=button(layout,"Ativar emergência no PC",()->ask(PcRemoteClient.EMERGENCY));
  auto=button(layout,"Retomar OBS automático",()->ask(PcRemoteClient.AUTO));
  forget=button(layout,"Esquecer pareamento neste aparelho",this::forget);
  exit=button(layout,"Fechar",this::close);
  ScrollView sc=new ScrollView(a);sc.addView(layout);d.setContentView(sc);
  d.setOnDismissListener(v->{closed=true;worker.shutdownNow();code.setText("");if(a.pcRemotePanel==this)a.pcRemotePanel=null;});
  d.show();if(d.getWindow()!=null){d.getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);d.getWindow().setLayout(-1,-2);}
  run(()->{client=vault.load();return client==null?"Sem pareamento. Use o código do PC.":"Pareamento salvo. Consulte o estado real antes de operar.";},"Não foi possível ler a identidade local. Esqueça o pareamento somente após revogar no PC.");
 }
 private Button button(LinearLayout l,String label,Runnable action){Button b=new Button(a);b.setText(label);l.addView(b);b.setOnClickListener(v->action.run());return b;}
 private void controls(){
  boolean ready=!busy&&!closed&&a.active&&!a.testMode,paired=client!=null;
  code.setEnabled(ready&&!paired);pair.setEnabled(ready&&!paired);read.setEnabled(ready&&paired);
  openObs.setEnabled(ready&&paired&&observed!=null&&observed.canOpenObs);
  connectObs.setEnabled(ready&&paired&&observed!=null&&observed.canConnectObs);
  emergency.setEnabled(ready&&paired&&observed!=null&&!observed.hold);
  auto.setEnabled(ready&&paired&&observed!=null&&"manual".equals(observed.obs));
  forget.setEnabled(ready);exit.setEnabled(!busy);d.setCancelable(!busy);
 }
 private void run(Job job,String failure){
  if(busy||closed)return;busy=true;controls();
  worker.submit(()->{
   String message;try{message=job.run();}catch(Exception ex){observed=null;
    String reason=ex.getMessage();
    message="OBS Studio não encontrado na instalação do PC.".equals(reason)||"O PC não conseguiu confirmar a abertura do OBS Studio.".equals(reason)||"A senha WebSocket do OBS precisa ser informada uma vez no painel do PC.".equals(reason)||"Ative o servidor WebSocket do OBS no PC e confira a porta 4455.".equals(reason)||"O PC não conseguiu conectar o Kiara ao OBS.".equals(reason)?reason:failure;
   }
   final String text=message;
   a.ui.post(()->{if(closed)return;busy=false;status.setText(text);controls();});
  });
 }
 private void pair(){
  final String value=code.getText().toString();code.setText("");
  run(()->{
   PcRemoteClient next=PcRemoteClient.pair(new PcRemoteClient.Pairing(value));
   vault.save(next);client=next;observed=null;return "Pareamento salvo. Consulte o estado real do computador.";
  },"Pareamento não confirmado ou não salvo. Confira o código, rede e identidade. Se o PC indicar pareado, revogue nele antes de tentar novamente.");
 }
 private void read(){
  observed=null;run(()->{
   observed=client.status();return "PC autenticado • Emergência: "+(observed.hold?"ativa":"não ativa")+" • OBS: "+observed.obs
      +(observed.canOpenObs?" • Abrir OBS disponível":" • Atualize o módulo PC para abrir OBS pelo celular")
      +(observed.canConnectObs?" • Conectar Kiara ao OBS disponível":"");
  },"Estado não confirmado. Confira o painel do PC, rede e pareamento. Nenhum comando enviado.");
 }
 private void ask(String action){
  if(busy||closed||observed==null||a.testMode||!a.active)return;
  boolean hold=PcRemoteClient.EMERGENCY.equals(action),launch=PcRemoteClient.OPEN_OBS.equals(action),connect=PcRemoteClient.CONNECT_OBS.equals(action);
  new AlertDialog.Builder(a).setTitle(launch?"Abrir OBS Studio no PC?":connect?"Conectar Kiara ao OBS?":hold?"Ativar emergência real?":"Retomar OBS automático?")
   .setMessage(launch?"O PC abrirá o OBS Studio, sem iniciar transmissão ou gravação.":connect?"O PC conectará o Kiara ao servidor WebSocket do OBS. Isso não inicia transmissão ou gravação.":hold?"A transmissão real pode ser interrompida. A retomada da emergência será feita no PC.":"O PC retomará o controle automático das cenas. Confira o estado da transmissão.")
   .setNegativeButton("Cancelar",null).setPositiveButton("Confirmar operação real",(x,y)->{
    if(closed||busy||!a.active||a.testMode)return;
    observed=null;run(()->{
     PcRemoteClient current=client;PcRemoteClient.Ticket ticket=current.prepare(action);
     if(closed||Thread.currentThread().isInterrupted())return "Confirmação cancelada; nenhum comando final enviado.";
     String effect=current.confirm(ticket);
     if(launch)return "ja_aberto".equals(effect)?"OBS Studio já estava aberto no PC.":"OBS Studio iniciado no PC. Confira a janela do OBS.";
     if(connect)return "Kiara conectado ao OBS no PC. Consulte o estado real para conferir o modo das cenas.";
     return "Operação verificada pelo PC. Consulte novamente o estado real.";
    },launch?"O PC não confirmou a abertura do OBS. Confira a instalação do OBS no PC e atualize o estado antes de tentar novamente.":connect?"A conexão Kiara → OBS não foi confirmada. Confira a mensagem e o painel do PC antes de tentar novamente.":"Operação não confirmada. Não repita automaticamente: confira o OBS e o painel do PC antes de outra operação.");
   }).show();
 }
 private void forget(){
  new AlertDialog.Builder(a).setTitle("Esquecer identidade local?")
   .setMessage("Isso não revoga o acesso no computador. Revogue o pareamento no PC antes de criar outro.")
   .setNegativeButton("Cancelar",null).setPositiveButton("Esquecer",(x,y)->run(()->{vault.clear();client=null;observed=null;return "Identidade local apagada. Revogue também no PC.";},
    "Não foi possível apagar a identidade local. Revogue o acesso no PC.")).show();
 }
 void close(){closed=true;d.dismiss();}
}
