package br.com.kiara.online;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONArray;
import org.json.JSONObject;

/** An opt-in, OS-scheduled check of the existing read-only HTTPS service. */
public final class BackgroundNoticeJob extends JobService {
    private static final String CHANNEL="kiara_verified_updates";
    static final int ID=41501,PERMISSION_REQUEST=415;
    private static volatile boolean foreground;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private Future<?> running;
    private int generation;
    static void setForeground(boolean value){foreground=value;}
    static SharedPreferences settings(Context c){return c.getSharedPreferences("kiara_local",Context.MODE_PRIVATE);}
    private static SharedPreferences baselinePrefs(Context c){return c.getSharedPreferences("kiara_notice_state",Context.MODE_PRIVATE);}
    static boolean enabled(Context c){return settings(c).getBoolean("background_notices",false);}
    static boolean permitted(Context c){
        NotificationManager m=c.getSystemService(NotificationManager.class);
        if(m==null||!m.areNotificationsEnabled())return false;
        if(Build.VERSION.SDK_INT>=33&&c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=PackageManager.PERMISSION_GRANTED)return false;
        NotificationChannel channel=m.getNotificationChannel(CHANNEL);
        return channel==null||channel.getImportance()!=NotificationManager.IMPORTANCE_NONE;
    }
    static boolean enable(Context c){
        if(!permitted(c))return false;
        NotificationManager m=c.getSystemService(NotificationManager.class);
        m.createNotificationChannel(new NotificationChannel(CHANNEL,"Atualizações verificadas da Kiara",NotificationManager.IMPORTANCE_DEFAULT));
        if(!permitted(c))return false;
        JobScheduler scheduler=c.getSystemService(JobScheduler.class);
        if(scheduler==null)return false;
        try{
            JobInfo job=new JobInfo.Builder(ID,new ComponentName(c,BackgroundNoticeJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setRequiresBatteryNotLow(true)
                .setPeriodic(NoticeRules.INTERVAL)
                .setPersisted(true).build();
            if(scheduler.schedule(job)!=JobScheduler.RESULT_SUCCESS)return false;
            baselinePrefs(c).edit().clear().apply();
            settings(c).edit().putBoolean("background_notices",true).apply();
            return true;
        }catch(RuntimeException e){return false;}
    }
    static void disable(Context c){
        settings(c).edit().putBoolean("background_notices",false).apply();
        JobScheduler scheduler=c.getSystemService(JobScheduler.class);
        if(scheduler!=null)scheduler.cancel(ID);
        NotificationManager m=c.getSystemService(NotificationManager.class);
        if(m!=null)m.cancel(ID);
        baselinePrefs(c).edit().clear().apply();
    }
    static void resetBaseline(Context c){if(enabled(c))baselinePrefs(c).edit().putBoolean("ready",false).apply();}
    private static String digest(JSONArray prizes)throws Exception{
        byte[] b=MessageDigest.getInstance("SHA-256").digest(prizes.toString().getBytes(StandardCharsets.UTF_8));
        StringBuilder out=new StringBuilder();for(byte v:b)out.append(String.format(Locale.ROOT,"%02x",v&255));return out.toString();
    }
    /** Called on the main thread from foreground sync or the completed scheduled check. */
    static boolean accept(Context c,JSONObject data,long now,boolean notify){
        if(!enabled(c))return false;
        SharedPreferences prefs=baselinePrefs(c);
        long checked=PresentationRules.timestamp(data.optString("checked_at",""));
        if(!NoticeRules.fresh(now,checked)){resetBaseline(c);return false;}
        long previous=prefs.getLong("checked",-1L);
        if(checked<previous)return false;
        if(checked==previous&&prefs.getBoolean("ready",false))return false;
        try{
            JSONArray rows=data.getJSONArray("live");
            HistorySnapshot.validate(rows,now,checked);
            boolean hadBaseline=NoticeRules.baseline(prefs.getBoolean("ready",false),previous,checked);
            boolean changed=false;
            SharedPreferences.Editor edit=prefs.edit().putLong("checked",checked).putBoolean("ready",true);
            for(int i=0;i<rows.length();i++){
                JSONObject row=rows.getJSONObject(i);if(row.optBoolean("archived",false))continue;
                String game=row.getString("game");long draw=PresentationRules.timestamp(row.getString("draw_at"));
                long oldDraw=prefs.getLong(game+"_draw",-1L);
                if(draw<oldDraw)continue;
                String value=digest(row.getJSONArray("prizes"));
                if(hadBaseline&&NoticeRules.changed(now,checked,draw,oldDraw,value,prefs.getString(game+"_hash","")))changed=true;
                edit.putLong(game+"_draw",draw).putString(game+"_hash",value);
            }
            edit.apply();
            SharedPreferences s=settings(c);
            boolean allowed=NoticeRules.allowed(enabled(c),permitted(c),foreground,s.getBoolean("preview_paused",false),s.getBoolean("local_test_mode",false));
            if(notify&&changed&&allowed){
                show(c);
                return true;
            }
        }catch(Exception e){resetBaseline(c);}
        return false;
    }
    private static void show(Context c){
        Intent open=new Intent(c,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent content=PendingIntent.getActivity(c,ID,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        Notification notice=new Notification.Builder(c,CHANNEL)
            .setSmallIcon(android.R.drawable.stat_notify_sync)
            .setContentTitle("Kiara · atualização disponível")
            .setContentText("O serviço recebeu registros verificados novos ou corrigidos.")
            .setVisibility(Notification.VISIBILITY_PRIVATE)
            .setContentIntent(content).setAutoCancel(true).build();
        try{c.getSystemService(NotificationManager.class).notify(ID,notice);}catch(RuntimeException ignored){}
    }
    @Override public boolean onStartJob(JobParameters params){
        if(foreground||!enabled(this)||!permitted(this))return false;
        final int token=++generation;
        running=worker.submit(()->{
            OnlineClient.State result=null;
            try{result=OnlineClient.load();}catch(Exception ignored){}
            final OnlineClient.State received=result;
            main.post(()->{
                if(token!=generation)return;
                if(!foreground&&enabled(this)){
                    if(received!=null){new HistorySnapshot(this).replace(received.data,System.currentTimeMillis());accept(this,received.data,System.currentTimeMillis(),true);}
                    else resetBaseline(this);
                }
                running=null;
                jobFinished(params,false);
            });
        });
        return true;
    }
    @Override public boolean onStopJob(JobParameters params){
        generation++;
        if(running!=null){running.cancel(true);running=null;}
        return false;
    }
    @Override public void onDestroy(){
        generation++;
        worker.shutdownNow();
        super.onDestroy();
    }
}
