package br.com.kiara.online;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.media.MediaPlayer;
import android.os.Handler;
import android.os.Looper;
import android.view.Surface;
import android.view.TextureView;
import android.graphics.SurfaceTexture;
import android.widget.FrameLayout;
import android.view.Gravity;
import android.util.Log;

/** Silent, bounded, foreground-only decorative clip. Underlying content stays intact. */
final class TransitionClip extends FrameLayout implements TextureView.SurfaceTextureListener {
    private final String path;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final TextureView texture;
    private MediaPlayer player;
    private Surface surface;
    private boolean ended;
    private final Runnable timeout=this::finish;
    TransitionClip(Context context,String path){
        super(context);this.path=path;
        texture=new TextureView(context);texture.setAlpha(0f);
        texture.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        addView(texture,new LayoutParams(LayoutParams.MATCH_PARENT,LayoutParams.MATCH_PARENT,Gravity.CENTER));
        texture.setSurfaceTextureListener(this);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        setClickable(false);
    }
    @Override protected void onAttachedToWindow(){super.onAttachedToWindow();handler.postDelayed(timeout,TransitionRules.TIMEOUT_MS);}
    @Override public void onSurfaceTextureAvailable(SurfaceTexture t,int width,int height){
        if(ended)return;
        try(AssetFileDescriptor fd=getContext().getAssets().openFd(path)){
            surface=new Surface(t);MediaPlayer p=new MediaPlayer();player=p;
            p.setDataSource(fd.getFileDescriptor(),fd.getStartOffset(),fd.getLength());p.setSurface(surface);p.setVolume(0f,0f);
            p.setOnPreparedListener(m->{if(player!=m||ended)return;try{m.start();}catch(RuntimeException e){finish();}});
            p.setOnInfoListener((m,what,extra)->{if(player==m&&!ended&&what==MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START){texture.setAlpha(1f);Log.i("KIARA_TRANSITION","clip_started");}return false;});
            p.setOnCompletionListener(m->{if(player==m)finish();});
            p.setOnErrorListener((m,w,e)->{finish();return true;});p.prepareAsync();
        }catch(Exception e){finish();}
    }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h){}
    @Override public void onSurfaceTextureUpdated(SurfaceTexture t){}
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture t){finish();return true;}
    void finish(){
        if(ended)return;ended=true;handler.removeCallbacks(timeout);setVisibility(GONE);
        MediaPlayer p=player;player=null;if(p!=null)try{p.release();}catch(RuntimeException ignored){}
        Surface s=surface;surface=null;if(s!=null)s.release();
        Log.i("KIARA_TRANSITION","clip_finished");
    }
    @Override protected void onDetachedFromWindow(){finish();super.onDetachedFromWindow();}
}
