package br.com.kiara.online;

/** Background notices report changes in the existing verified, read-only feed.
 * They are not predictions, wagering prompts or evidence of announcement time.
 */
final class NoticeRules {
    static final long INTERVAL=15*60000L,FRESH=5*60000L,MAX_GAP=90*60000L;
    private NoticeRules(){}
    static boolean fresh(long now,long checked){return checked>=0&&checked<=now&&now-checked<=FRESH;}
    static boolean baseline(boolean ready,long previous,long checked){
        return ready&&previous>=0&&checked>previous&&checked-previous<=MAX_GAP;
    }
    static boolean changed(long now,long checked,long draw,long previousDraw,String value,String previousValue){
        return fresh(now,checked)&&draw>=0&&draw<=checked&&now-draw<=MAX_GAP&&value!=null&&!value.isEmpty()&&
          (draw>previousDraw||(draw==previousDraw&&!value.equals(previousValue)));
    }
    static boolean allowed(boolean enabled,boolean permission,boolean foreground,boolean paused,boolean test){
        return enabled&&permission&&!foreground&&!paused&&!test;
    }
}
