package br.com.kiara.online;

import android.content.Context;
import android.content.res.AssetFileDescriptor;
import android.graphics.SurfaceTexture;
import android.media.MediaPlayer;
import android.util.Log;
import android.view.Gravity;
import android.view.Surface;
import android.view.TextureView;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

/** Plays only bundled originals; no network, imported files or background audio. */
final class KiaraVideo extends FrameLayout implements TextureView.SurfaceTextureListener {
    private final String file;
    private final TextureView texture;
    private final TextView message;
    private MediaPlayer player;
    private Surface surface;
    private boolean prepared;
    private int videoWidth, videoHeight;

    KiaraVideo(Context context, boolean results) {
        super(context);
        file = results ? "kiara/resultados.mp4" : "kiara/espera.mp4";
        setContentDescription(results ? "Kiara animada: resultados" : "Kiara animada: espera");
        setBackgroundColor(0xfffdf9fc);
        texture = new TextureView(context);
        addView(texture, new LayoutParams(-1, -1, Gravity.CENTER));
        texture.setSurfaceTextureListener(this);
        message = new TextView(context);
        message.setText("Kiara");
        message.setTextColor(0xff85005d);
        message.setGravity(Gravity.CENTER);
        addView(message, new LayoutParams(-1, -1, Gravity.CENTER));
    }

    private void fit() {
        if (videoWidth <= 0 || videoHeight <= 0 || getWidth() <= 0 || getHeight() <= 0) return;
        float scale = Math.min((float)getWidth()/videoWidth, (float)getHeight()/videoHeight);
        int w = Math.max(1, Math.round(videoWidth*scale));
        int h = Math.max(1, Math.round(videoHeight*scale));
        LayoutParams lp = (LayoutParams)texture.getLayoutParams();
        if (lp.width != w || lp.height != h) {
            lp.width=w; lp.height=h;
            texture.setLayoutParams(lp);
        }
    }
    @Override protected void onSizeChanged(int w,int h,int oldw,int oldh) {
        super.onSizeChanged(w,h,oldw,oldh);
        fit();
    }
    @Override public void onSurfaceTextureAvailable(SurfaceTexture st,int w,int h) {
        release();
        try (AssetFileDescriptor fd=getContext().getAssets().openFd(file)) {
            surface=new Surface(st);
            MediaPlayer p=new MediaPlayer();
            player=p;
            p.setSurface(surface);
            p.setDataSource(fd.getFileDescriptor(),fd.getStartOffset(),fd.getLength());
            p.setVolume(0f,0f);
            p.setLooping(true);
            p.setOnVideoSizeChangedListener((m,width,height)-> {
                if(player!=m)return;
                videoWidth=width;videoHeight=height;fit();
            });
            p.setOnPreparedListener(m-> {
                if(player!=m)return;
                prepared=true;
                Log.i("KIARA_MEDIA","prepared "+file+" duration="+m.getDuration()+" size="+m.getVideoWidth()+"x"+m.getVideoHeight());
                syncPlayback();
            });
            p.setOnInfoListener((m,what,extra)->{
                if (player==m && what==MediaPlayer.MEDIA_INFO_VIDEO_RENDERING_START) {
                    message.setVisibility(View.GONE);
                    Log.i("KIARA_MEDIA","rendering "+file);
                }
                return false;
            });
            p.setOnErrorListener((m,what,extra)-> {
                if(player==m) fail();
                return true;
            });
            p.prepareAsync();
        } catch(Exception e){fail();}
    }
    private void fail(){
        release();
        message.setText("Vídeo indisponível");
        message.setVisibility(View.VISIBLE);
        Log.w("KIARA_MEDIA","unavailable "+file);
    }
    private void syncPlayback(){
        if(!prepared || player==null)return;
        try {
            if(isAttachedToWindow() && getWindowVisibility()==VISIBLE && hasWindowFocus()){
                if(!player.isPlaying()) player.start();
            } else if(player.isPlaying()) player.pause();
        } catch(IllegalStateException e){fail();}
    }
    @Override protected void onWindowVisibilityChanged(int visibility){
        super.onWindowVisibilityChanged(visibility);syncPlayback();
    }
    @Override public void onWindowFocusChanged(boolean focused){
        super.onWindowFocusChanged(focused);syncPlayback();
    }
    private void release(){
        prepared=false;
        if(player!=null){player.release();player=null;}
        if(surface!=null){surface.release();surface=null;}
    }
    @Override protected void onDetachedFromWindow(){release();super.onDetachedFromWindow();}
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture st){release();return true;}
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture st,int w,int h){}
    @Override public void onSurfaceTextureUpdated(SurfaceTexture st){}
}
