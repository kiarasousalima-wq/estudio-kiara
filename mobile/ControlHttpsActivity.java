package br.com.kiara.mobile;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.WindowManager;
import android.widget.*;
import android.text.InputType;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import org.json.*;

public final class ControlHttpsActivity extends Activity {
    // Separate HTTPS lab. No production port, redirects or HTTP fallback.
    private static String validateBase(String input) {
        String v=input.trim().toLowerCase(java.util.Locale.ROOT);
        if(v.startsWith("https://"))v=v.substring(8);
        if(v.endsWith("/"))v=v.substring(0,v.length()-1);
        if(v.endsWith(":8444"))v=v.substring(0,v.length()-5);
        if(v.length()>253||!v.matches("(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.){2,}ts\\.net"))return "";
        return "https://"+v+":8444";
    }
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private final Handler main=new Handler(Looper.getMainLooper());
    private EditText key, endpoint;
    private TextView state, feedback;
    private Button refresh, hold, obs;
    private boolean busy, enabled, uncertain, foreground;
    private int epoch;
    private AlertDialog dialog;
    private String auth="", authBase="";
    private final int gold=0xffffd377, white=0xfffff4fb;
    private TextView text(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,10,0,10);return t;}
    private Button btn(LinearLayout p,String title){Button b=new Button(this);b.setText(title);b.setAllCaps(false);p.addView(b);return b;}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        ScrollView scroll=new ScrollView(this);LinearLayout p=new LinearLayout(this);p.setOrientation(LinearLayout.VERTICAL);p.setPadding(24,24,24,24);p.setBackgroundColor(0xff24142e);scroll.addView(p);setContentView(scroll);
        TextView title=text("CENTRAL KIARA • ENSAIO",24,gold);title.setTypeface(null,Typeface.BOLD);p.addView(title);
        p.addView(text("SIMULAÇÃO ISOLADA HTTPS. Nenhum comando é enviado ao OBS ou à transmissão real.",15,white));
        endpoint=new EditText(this);endpoint.setHint("Endereço privado mostrado no computador");endpoint.setTextColor(white);endpoint.setHintTextColor(0xffcdaed0);endpoint.setSingleLine(true);endpoint.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);endpoint.setSaveEnabled(false);p.addView(endpoint);
        key=new EditText(this);key.setHint("Chave temporária do laboratório");key.setTextColor(white);key.setHintTextColor(0xffcdaed0);key.setSingleLine(true);key.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);key.setSaveEnabled(false);p.addView(key);
        refresh=btn(p,"Consultar estado do ensaio");state=text("Estado não consultado",17,gold);p.addView(state);
        hold=btn(p,"Simular ativação de emergência");obs=btn(p,"Simular OBS automático");feedback=text("Comandos bloqueados até consultar o laboratório.",15,white);p.addView(feedback);
        btn(p,"Fechar ensaio").setOnClickListener(v->finish());
        refresh.setOnClickListener(v->readState());hold.setOnClickListener(v->prepare("ativar_emergencia","ativação de emergência"));obs.setOnClickListener(v->prepare("obs_automatico","retorno do OBS ao automático"));
        buttons();
    }
    private void buttons(){refresh.setEnabled(!busy);key.setEnabled(!busy);endpoint.setEnabled(!busy);hold.setEnabled(!busy&&enabled&&!uncertain);obs.setEnabled(!busy&&enabled&&!uncertain);}
    private void start(){busy=true;buttons();}
    private void stop(){busy=false;buttons();}
    private boolean current(int e){return foreground&&!isFinishing()&&e==epoch;}
    @Override protected void onStart(){super.onStart();foreground=true;}
    @Override protected void onStop(){foreground=false;epoch++;if(dialog!=null){dialog.dismiss();dialog=null;}auth="";authBase="";key.setText("");endpoint.setText("");busy=false;enabled=false;uncertain=false;state.setText("Estado não consultado");feedback.setText("Consulte novamente antes de simular.");buttons();super.onStop();}
    @Override protected void onDestroy(){io.shutdownNow();super.onDestroy();}
    private static final class Reply{final int code;final JSONObject json;Reply(int c,JSONObject j){code=c;json=j;}}
    private static Reply request(String base,String path,JSONObject payload,String secret)throws Exception{
        if(base.isEmpty()||!base.equals(validateBase(base)))throw new IOException("endereco");
        if(!path.equals("/ensaio/estado")&&!path.equals("/ensaio/preparar")&&!path.equals("/ensaio/confirmar"))throw new IOException("rota");
        javax.net.ssl.HttpsURLConnection c=(javax.net.ssl.HttpsURLConnection)new URL(base+path).openConnection(Proxy.NO_PROXY);
        c.setInstanceFollowRedirects(false);c.setConnectTimeout(4500);c.setReadTimeout(10000);c.setUseCaches(false);c.setRequestProperty("Authorization","Bearer "+secret);
        try{
            if(payload!=null){byte[] b=payload.toString().getBytes(StandardCharsets.UTF_8);c.setRequestMethod("POST");c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");c.setFixedLengthStreamingMode(b.length);try(OutputStream out=c.getOutputStream()){out.write(b);}}
            int code=c.getResponseCode();InputStream in=code>=400?c.getErrorStream():c.getInputStream();if(in==null)throw new IOException("resposta");
            ByteArrayOutputStream out=new ByteArrayOutputStream();try(InputStream body=in){byte[] buf=new byte[1024];int n;while((n=body.read(buf))!=-1){if(out.size()+n>8192)throw new IOException("limite");out.write(buf,0,n);}}
            return new Reply(code,new JSONObject(out.toString("UTF-8")));
        }finally{c.disconnect();}
    }
    private boolean showState(JSONObject j){
        if(!j.optBoolean("simulation",false))return false;
        JSONObject s=j.optJSONObject("state");if(s==null||!"4.2.1".equals(s.optString("version"))||!s.has("revision")||!s.has("hold")||!s.has("obs"))return false;
        state.setText("Revisão: "+s.optLong("revision",-1)+"\nEmergência: "+(s.optBoolean("hold")?"ativa":"inativa")+"\nOBS simulado: "+s.optString("obs"));return true;
    }
    private void readState(){
        String secret=key.getText().toString().trim();String base=validateBase(endpoint.getText().toString());enabled=false;auth="";authBase="";uncertain=false;
        if(base.isEmpty()){feedback.setText("Informe o endereço privado HTTPS na porta 8444.");buttons();return;}
        if(!secret.matches("[A-Za-z0-9_-]{32,128}")){feedback.setText("Informe a chave temporária válida.");buttons();return;}
        start();int e=++epoch;io.submit(()->{Reply r=null;try{r=request(base,"/ensaio/estado",null,secret);}catch(Exception ignored){}final Reply result=r;main.post(()->{if(!current(e))return;boolean ok=result!=null&&result.code==200&&showState(result.json);enabled=ok&&result.json.optBoolean("enabled",false);auth=enabled?secret:"";authBase=enabled?base:"";feedback.setText(enabled?"Laboratório autorizado. Comandos somente simulados.":ok?"Controle desabilitado no laboratório.":"Laboratório indisponível ou acesso negado.");stop();});});
    }
    private void prepare(String action,String title){
        if(!enabled||busy||uncertain||!auth.equals(key.getText().toString().trim())||!authBase.equals(validateBase(endpoint.getText().toString()))){enabled=false;feedback.setText("Consulte o estado novamente.");buttons();return;}
        final String secret=auth, base=authBase;start();final int e=++epoch;final long started=SystemClock.elapsedRealtime();
        io.submit(()->{Reply r=null;try{r=request(base,"/ensaio/preparar",new JSONObject().put("action",action),secret);}catch(Exception ignored){}final Reply result=r;main.post(()->{if(!current(e))return;
            if(result==null||result.code!=200||!showState(result.json)||!result.json.optString("confirmation").matches("[A-Za-z0-9_-]{24,128}")){enabled=false;feedback.setText("Preparação rejeitada. Consulte novamente.");stop();return;}
            final String ticket=result.json.optString("confirmation");final long expiry=started+Math.min(30,Math.max(0,result.json.optInt("expires_in",0)))*1000L;
            dialog=new AlertDialog.Builder(this).setTitle("Confirmar simulação").setMessage("Executar "+title+" APENAS no laboratório? A confirmação expira em até 30 segundos.").setNegativeButton("Cancelar",(d,w)->{feedback.setText("Simulação cancelada.");stop();}).setPositiveButton("Confirmar simulação",(d,w)->{if(!current(e))return;if(SystemClock.elapsedRealtime()>=expiry){enabled=false;feedback.setText("Confirmação vencida. Consulte novamente.");stop();return;}confirm(e,action,ticket,secret,base);}).setOnCancelListener(d->{feedback.setText("Simulação cancelada.");stop();}).create();
            dialog.show();
        });});
    }
    private void confirm(int e,String action,String ticket,String secret,String base){
        // One send only, no application retries. Unknown outcomes require a fresh state read.
        feedback.setText("Verificando resposta do laboratório…");
        io.submit(()->{Reply r=null;try{r=request(base,"/ensaio/confirmar",new JSONObject().put("action",action).put("confirmation",ticket),secret);}catch(Exception ignored){}final Reply result=r;main.post(()->{if(!current(e))return;
            boolean ok=result!=null&&result.code==200&&"verificado".equals(result.json.optString("status"))&&showState(result.json);
            enabled=false;uncertain=!ok;auth="";authBase="";
            feedback.setText(ok?"Simulação verificada. Consulte o estado antes de outra ação.":"Resultado não confirmado. Não será repetido automaticamente. Consulte o estado.");
            stop();
        });});
    }
}
