package br.com.kiara.mobile;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.text.InputType;
import android.view.WindowManager;
import android.widget.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Internal lab screen. Only connects to loopback/ADB, not to the real broadcast. */
public final class PairingLabActivity extends Activity {
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private EditText port,pin,code;
    private TextView status;
    private Button pair,read,forget;
    private NativePairingSession session;
    private boolean busy,active;
    private int epoch;
    private TextView label(String text){TextView t=new TextView(this);t.setText(text);t.setTextColor(0xffffe7fa);t.setTextSize(16);return t;}
    private EditText field(LinearLayout box,String hint,int type){
        EditText e=new EditText(this);e.setHint(hint);e.setSingleLine(true);e.setInputType(type);e.setTextColor(Color.WHITE);e.setHintTextColor(0xffd7b1d1);e.setSaveEnabled(false);e.setFreezesText(false);box.addView(e);return e;
    }
    private Button button(LinearLayout box,String title){Button b=new Button(this);b.setText(title);b.setAllCaps(false);box.addView(b);return b;}
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        session=new NativePairingSession(getApplicationContext());
        ScrollView scroll=new ScrollView(this);LinearLayout box=new LinearLayout(this);box.setPadding(24,24,24,24);box.setBackgroundColor(0xff24142e);box.setOrientation(LinearLayout.VERTICAL);scroll.addView(box);setContentView(scroll);
        box.addView(label("PAREAMENTO SEGURO • ENSAIO"));
        box.addView(label("Somente laboratório local. Nenhum comando na transmissão."));
        port=field(box,"Porta do ensaio",InputType.TYPE_CLASS_NUMBER);
        pin=field(box,"Identidade do certificado",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        code=field(box,"Código de pareamento",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pair=button(box,"Parear uma vez");read=button(box,"Consultar ensaio");forget=button(box,"Remover autorização local");
        status=label("");box.addView(status);button(box,"Voltar").setOnClickListener(v->finish());
        pair.setOnClickListener(v->{
            try{
                final int p=Integer.parseInt(port.getText().toString().trim());
                final String f=pin.getText().toString().trim(),c=code.getText().toString().trim();
                code.setText("");pin.setText("");port.setText("");
                run(()->{session.pair(p,f,c);return "Pareamento salvo. Consulte o ensaio.";});
            }catch(Exception e){status.setText("Preencha os dados válidos do laboratório.");}
        });
        read.setOnClickListener(v->run(()->session.state()?"Ensaio conectado • emergência simulada ativa":"Ensaio conectado • emergência simulada inativa"));
        forget.setOnClickListener(v->new android.app.AlertDialog.Builder(this).setMessage("Remover somente a credencial do celular? Revogue também no computador antes de parear novamente.").setNegativeButton("Cancelar",null).setPositiveButton("Remover",(d,w)->run(()->{session.forgetLocal();return "Credencial local removida. Revogue no computador.";})).show());
        buttons();
    }
    private void buttons(){boolean paired=session.paired();pair.setEnabled(!busy&&!paired);read.setEnabled(!busy&&paired);forget.setEnabled(!busy&&paired);port.setEnabled(!busy&&!paired);pin.setEnabled(!busy&&!paired);code.setEnabled(!busy&&!paired);}
    interface Job{String execute()throws Exception;}
    private void run(Job job){
        if(busy||!active)return;
        busy=true;buttons();status.setText("Verificando…");final int e=++epoch;
        io.submit(()->{String msg;try{msg=job.execute();}catch(javax.net.ssl.SSLException ex){msg="Identidade TLS recusada.";}catch(Exception ex){msg="Ensaio não confirmado. Verifique o serviço e a autorização.";}
            final String result=msg;runOnUiThread(()->{busy=false;if(active&&!isFinishing()){status.setText(e==epoch?result:session.paired()?"Autorização local salva.":"Aguardando pareamento.");buttons();}});
        });
    }
    @Override protected void onStart(){super.onStart();active=true;buttons();status.setText(session.paired()?"Autorização local salva.":"Aguardando pareamento.");}
    @Override protected void onStop(){active=false;epoch++;code.setText("");pin.setText("");port.setText("");super.onStop();}
    @Override protected void onDestroy(){io.shutdown();super.onDestroy();}
}
