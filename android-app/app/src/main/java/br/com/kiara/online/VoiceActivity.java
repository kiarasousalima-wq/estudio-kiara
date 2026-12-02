package br.com.kiara.online;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import java.io.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.security.MessageDigest;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

/** Local transcription for explicitly selected, authorized recordings.
 * Does not parse or publish results, record the microphone, or contact an ASR service.
 * Reuses the recovered 5.1 WAV contract and G3 cancellation/deadline policy.
 */
public final class VoiceActivity extends Activity {
    private static final int MODEL=810, AUDIO=811;
    private final ExecutorService executor=Executors.newSingleThreadExecutor();
    private final AtomicBoolean canceled=new AtomicBoolean();
    private volatile long session;
    private boolean busy, destroyed;
    private TextView status, transcript;
    private Button modelButton, audioButton, stopButton;
    private CheckBox consent;
    private File model;
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        model=new File(getNoBackupFilesDir(),"whisper-small-verified.bin");
        ScrollView sc=new ScrollView(this);
        LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);
        int d=(int)(16*getResources().getDisplayMetrics().density);l.setPadding(d,d,d,d);
        sc.addView(l);setContentView(sc);
        TextView title=new TextView(this);title.setText("Transcrição local");title.setTextSize(22);l.addView(title);
        TextView info=new TextView(this);
        info.setText("Whisper Small multilíngue · português · execução local. Selecione o modelo GGML oficial (487,6 MB) e um WAV PCM16 mono de 16 kHz, com até 30 segundos. A transcrição não é confirmação de fatos e não é enviada ou publicada.");
        l.addView(info);
        status=new TextView(this);l.addView(status);
        consent=new CheckBox(this);consent.setText("Tenho autorização para usar este áudio");l.addView(consent);
        modelButton=button(l,"Importar modelo Whisper Small",v->pick(MODEL));
        audioButton=button(l,"Selecionar áudio WAV",v->{
            if(!consent.isChecked()){status.setText("Confirme a autorização do áudio.");return;}
            pick(AUDIO);
        });
        stopButton=button(l,"Interromper",v->stop("Interrompendo…"));
        transcript=new TextView(this);transcript.setTextIsSelectable(true);transcript.setSaveEnabled(false);l.addView(transcript);
        button(l,"Limpar transcrição",v->transcript.setText(""));
        button(l,"Voltar",v->finish());
        consent.setOnCheckedChangeListener((v,on)->{if(!on&&busy)stop("Autorização retirada.");refreshButtons();});
        status.setText(!NativeVoice.available()?"Motor nativo indisponível neste aparelho.":hasModel()?"Modelo importado.":"Modelo compatível ainda não importado.");
        refreshButtons();
    }
    private Button button(LinearLayout l,String title,View.OnClickListener listener){
        Button b=new Button(this);b.setText(title);b.setOnClickListener(listener);l.addView(b);return b;
    }
    private boolean hasModel(){return model.isFile()&&model.length()==NativeVoice.MODEL_SIZE;}
    private void refreshButtons(){
        boolean engine=NativeVoice.available();
        modelButton.setEnabled(engine&&!busy);
        audioButton.setEnabled(engine&&!busy&&hasModel()&&consent.isChecked());
        stopButton.setEnabled(busy&&!canceled.get());
        consent.setEnabled(!busy);
    }
    private void pick(int code){
        if(busy||!NativeVoice.available())return;
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType(code==MODEL?"application/octet-stream":"audio/*");
        // Some document providers label .bin and .wav as generic files.
        i.setType("*/*");
        try{startActivityForResult(i,code);}
        catch(RuntimeException e){status.setText("Seletor de arquivos indisponível.");}
    }
    @Override protected void onActivityResult(int code,int result,Intent data){
        super.onActivityResult(code,result,data);
        if(result!=RESULT_OK||data==null||data.getData()==null||busy||destroyed)return;
        Uri uri=data.getData();
        if(!"content".equals(uri.getScheme())){status.setText("Arquivo não autorizado pelo seletor.");return;}
        if(code==MODEL)startTask(()->importModel(uri),"Importando e verificando o modelo…");
        else if(code==AUDIO&&consent.isChecked()&&hasModel()){
            transcript.setText("");
            startTask(()->transcribe(uri),"Verificando áudio e modelo…");
        }
    }
    interface Task{String run()throws Exception;}
    private void startTask(Task task,String message){
        if(busy||destroyed)return;
        canceled.set(false);busy=true;status.setText(message);refreshButtons();
        executor.execute(()->{
            String result=null,problem=null;
            try{result=task.run();}
            catch(Exception|LinkageError e){
                problem=canceled.get()?"Operação interrompida.":e.getMessage();
                if(problem==null||problem.length()>220)problem="Não foi possível concluir a operação local.";
            }catch(OutOfMemoryError e){problem="Memória insuficiente para o modelo Small.";}
            final String output=result,error=problem;
            runOnUiThread(()->{
                if(destroyed)return;
                busy=false;
                if(canceled.get())status.setText("Operação interrompida.");
                else if(error!=null)status.setText(error);
                else if(output!=null){
                    status.setText("Transcrição local concluída. Confira o texto.");
                    transcript.setText(output.isEmpty()?"Nenhuma fala reconhecida.":output);
                }else status.setText("Modelo verificado e disponível.");
                refreshButtons();
            });
        });
    }
    private void checkCanceled()throws InterruptedIOException{
        if(canceled.get())throw new InterruptedIOException("Operação interrompida.");
    }
    private InputStream input(Uri uri)throws IOException{
        InputStream in=getContentResolver().openInputStream(uri);
        if(in==null)throw new IOException("Arquivo indisponível.");
        return in;
    }
    private static String hex(byte[] b){
        StringBuilder s=new StringBuilder();for(byte x:b)s.append(String.format(java.util.Locale.ROOT,"%02x",x&255));return s.toString();
    }
    private void verify(long size,byte[] digest)throws IOException{
        if(size!=NativeVoice.MODEL_SIZE||!NativeVoice.MODEL_SHA256.equals(hex(digest)))
            throw new IOException("Modelo incompatível. Utilize o ggml-small.bin oficial multilíngue.");
    }
    private String importModel(Uri uri)throws Exception{
        if(getNoBackupFilesDir().getUsableSpace()<NativeVoice.MODEL_SIZE+64L*1024*1024)
            throw new IOException("Espaço insuficiente para importar o modelo.");
        File tmp=File.createTempFile("voice-model-",".partial",getNoBackupFilesDir());
        try {
            MessageDigest md=MessageDigest.getInstance("SHA-256");long count=0;
            try(InputStream in=input(uri);FileOutputStream out=new FileOutputStream(tmp)){
                byte[] b=new byte[65536];int n;
                while((n=in.read(b))!=-1){
                    checkCanceled();if(n==0)continue;count+=n;
                    if(count>NativeVoice.MODEL_SIZE)throw new IOException("Modelo excede o tamanho esperado.");
                    md.update(b,0,n);out.write(b,0,n);
                }
                verify(count,md.digest());out.getFD().sync();
            }
            checkCanceled();
            Files.move(tmp.toPath(),model.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
            return null;
        }finally{if(tmp.exists())tmp.delete();}
    }
    private void verifyStoredModel()throws Exception{
        MessageDigest md=MessageDigest.getInstance("SHA-256");long total=0;
        try(InputStream in=new FileInputStream(model)){
            byte[] b=new byte[65536];int n;
            while((n=in.read(b))!=-1){checkCanceled();total+=n;if(total>NativeVoice.MODEL_SIZE)throw new IOException("Modelo alterado.");md.update(b,0,n);}
        }
        verify(total,md.digest());
    }
    private String transcribe(Uri uri)throws Exception{
        ActivityManager am=(ActivityManager)getSystemService(ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo memory=new ActivityManager.MemoryInfo();
        am.getMemoryInfo(memory);
        if(memory.lowMemory||memory.availMem<1100L*1024*1024)
            throw new IOException("Memória disponível insuficiente para o modelo Small.");
        byte[] bytes;
        try(InputStream in=input(uri);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[8192];int n;
            while((n=in.read(b))!=-1){checkCanceled();if(out.size()+n>VoiceWav.MAX_BYTES)throw new IOException("Áudio acima do limite.");out.write(b,0,n);}
            bytes=out.toByteArray();
        }
        float[] pcm=VoiceWav.read(bytes);
        verifyStoredModel();checkCanceled();
        long s=NativeVoice.createSession();
        if(s==0)throw new IOException("Motor ocupado.");
        session=s;
        try{
            checkCanceled();
            NativeVoice.loadModel(s,model.getAbsolutePath());checkCanceled();
            runOnUiThread(()->{if(!destroyed&&!canceled.get())status.setText("Reconhecendo localmente · limite de inferência de 60 s…");});
            String result=NativeVoice.decode(NativeVoice.run(s,pcm));checkCanceled();
            return result;
        }finally{NativeVoice.release(s);session=0;}
    }
    private void stop(String message){
        if(!busy)return;
        canceled.set(true);long s=session;if(s!=0)NativeVoice.cancel(s);
        status.setText(message);refreshButtons();
    }
    @Override protected void onStop(){if(busy)stop("Operação interrompida ao sair da tela.");super.onStop();}
    @Override protected void onDestroy(){destroyed=true;canceled.set(true);long s=session;if(s!=0)NativeVoice.cancel(s);executor.shutdown();super.onDestroy();}
}
