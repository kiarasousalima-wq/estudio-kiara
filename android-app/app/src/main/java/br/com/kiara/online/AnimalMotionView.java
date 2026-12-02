package br.com.kiara.online;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.view.animation.AccelerateDecelerateInterpolator;
import android.widget.ImageView;

/** Keeps the original illustration still when hidden, detached or reduced motion is requested. */
final class AnimalMotionView extends ImageView {
    private final float[] motion;
    private final int duration;
    private final boolean enabled;
    private ValueAnimator animator;
    private float amount;
    AnimalMotionView(Context context,int group,boolean enabled){
        super(context);
        this.motion=AnimalMotion.midpoint(group);
        this.duration=AnimalMotion.duration(group);
        this.enabled=enabled;
    }
    private void sync(){
        boolean run=enabled&&duration>0&&isAttachedToWindow()&&isShown()&&getWindowVisibility()==VISIBLE&&hasWindowFocus()&&ValueAnimator.areAnimatorsEnabled();
        if(!run){stop();return;}
        if(animator!=null)return;
        animator=ValueAnimator.ofFloat(0f,1f,0f);
        animator.setDuration(duration);
        animator.setRepeatCount(ValueAnimator.INFINITE);
        animator.setInterpolator(new AccelerateDecelerateInterpolator());
        animator.addUpdateListener(a->{amount=(float)a.getAnimatedValue();invalidate();});
        animator.start();
    }
    private void stop(){
        if(animator!=null){animator.cancel();animator=null;}
        amount=0f;invalidate();
    }
    @Override protected void onAttachedToWindow(){super.onAttachedToWindow();sync();}
    @Override protected void onDetachedFromWindow(){stop();super.onDetachedFromWindow();}
    @Override public void onWindowFocusChanged(boolean focused){super.onWindowFocusChanged(focused);sync();}
    @Override protected void onWindowVisibilityChanged(int visibility){super.onWindowVisibilityChanged(visibility);sync();}
    @Override public void onVisibilityAggregated(boolean visible){super.onVisibilityAggregated(visible);if(visible)sync();else stop();}
    @Override protected void onDraw(Canvas canvas){
        if(amount==0f||!ValueAnimator.areAnimatorsEnabled()){super.onDraw(canvas);return;}
        float factor=Math.min(getWidth(),getHeight())/86f;
        float x=getWidth()*.5f,y=getHeight()*.65f;
        int saved=canvas.save();
        canvas.translate(motion[0]*amount*factor,motion[1]*amount*factor);
        canvas.translate(x,y);
        canvas.rotate(motion[2]*amount);
        canvas.skew((float)Math.tan(Math.toRadians(motion[5]*amount)),0);
        canvas.scale(1f+(motion[3]-1f)*amount,1f+(motion[4]-1f)*amount);
        canvas.translate(-x,-y);
        super.onDraw(canvas);
        canvas.restoreToCount(saved);
    }
}
