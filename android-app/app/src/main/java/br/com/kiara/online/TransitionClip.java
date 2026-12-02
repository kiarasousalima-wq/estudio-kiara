package br.com.kiara.online;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.media.MediaPlayer;
import android.os.Handler;
import android.os.Looper;
import android.view.Surface;
import android.view.TextureView;
import android.graphics.SurfaceTexture;
import android.graphics.Matrix;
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
    private int videoWidth,videoHeight;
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
            p.setOnVideoSizeChangedListener((m,w,h)->{if(player==m){videoWidth=w;videoHeight=h;fit();}});
            p.setOnPreparedListener(m->{if(player!=m||ended)return;try{videoWidth=m.getVideoWidth();videoHeight=m.getVideoHeight();fit();m.start();}catch(RuntimeException e){finish();}});
            p.setOnInfoListener((m,what,extra)->{if(player==m&&!ended&&what==MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START){texture.setAlpha(1f);Log.i("KIARA_TRANSITION","clip_started");}return false;});
            p.setOnCompletionListener(m->{if(player==m)finish();});
            p.setOnErrorListener((m,w,e)->{finish();return true;});p.prepareAsync();
        }catch(Exception e){finish();}
    }
    private void fit(){
        int w=texture.getWidth(),h=texture.getHeight();
        if(w<=0||h<=0||videoWidth<=0||videoHeight<=0)return;
        float scale=Math.min((float)w/videoWidth,(float)h/videoHeight);
        Matrix matrix=new Matrix();matrix.setScale(videoWidth*scale/w,videoHeight*scale/h,w/2f,h/2f);
        texture.setTransform(matrix);
    }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h){fit();}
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
