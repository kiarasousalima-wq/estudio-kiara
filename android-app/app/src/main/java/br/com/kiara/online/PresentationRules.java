package br.com.kiara.online;

import java.time.OffsetDateTime;
import java.util.Locale;

/** Pure client-side rules adapted from the PC clock and automatic focus.
 * Does not infer results, announce prizes, or query any external source.
 */
final class PresentationRules {
    static final long MINUTE=60000L;
    private PresentationRules(){}
    static long timestamp(String iso) {
        try {return OffsetDateTime.parse(iso).toInstant().toEpochMilli();}
        catch(Exception ignored){return -1L;}
    }
    static String countdown(long now,long target) {
        if(target<0)return "Horário não informado";
        if(target<=now)return "Aguardando atualização da agenda";
        long s=(target-now+999L)/1000L;
        return String.format(Locale.ROOT,"%02d:%02d:%02d",s/3600,(s/60)%60,s%60);
    }
    static long pollDelay(long now,long next,long recent) {
        boolean near=next>=0 && next-now<=10*MINUTE && now-next<=20*MINUTE;
        boolean after=recent>=0 && recent<=now && now-recent<=20*MINUTE;
        return near||after?10000L:30000L;
    }
    static int automaticGame(long now,long[] upcoming,long[] verified,int fallback) {
        int[] choices=new int[3];int n=0;
        long earliest=Long.MAX_VALUE;
        for(int i=0;i<3;i++)if(upcoming[i]>=now && upcoming[i]-now<=10*MINUTE)
            earliest=Math.min(earliest,upcoming[i]);
        if(earliest!=Long.MAX_VALUE){
            for(int i=0;i<3;i++)if(upcoming[i]==earliest)choices[n++]=i;
        }
        if(n==0)for(int i=0;i<3;i++)if(verified[i]>=0 && verified[i]<=now && now-verified[i]<=90*MINUTE)choices[n++]=i;
        if(n==0)for(int i=0;i<3;i++)if(verified[i]>=0 && verified[i]<=now)choices[n++]=i;
        if(n==0){
            earliest=Long.MAX_VALUE;
            for(int i=0;i<3;i++)if(upcoming[i]>=now && upcoming[i]<earliest){earliest=upcoming[i];fallback=i;}
            return fallback;
        }
        return choices[(int)Math.floorMod(now/MINUTE,(long)n)];
    }
    private static final String[] ANIMALS={"Avestruz","Águia","Burro","Borboleta","Cachorro","Cabra","Carneiro","Camelo","Cobra","Coelho","Cavalo","Elefante","Galo","Gato","Jacaré","Leão","Macaco","Porco","Pavão","Peru","Touro","Tigre","Urso","Veado","Vaca"};
    // Same mapping as desktop core.py animal(); applied only to displayed verified results.
    private static final String[] ANIMAL_FILES={"avestruz","aguia","burro","borboleta","cachorro","cabra","carneiro","camelo","cobra","coelho","cavalo","elefante","galo","gato","jacare","leao","macaco","porco","pavao","peru","touro","tigre","urso","veado","vaca"};
    static int animalGroup(String number) {
        if(number==null||!number.matches("[0-9]{3,4}"))return 0;
        int end=Integer.parseInt(number.substring(number.length()-2));
        return end==0?25:(end-1)/4+1;
    }
    static String animalLabel(String number) {return animalLabelForGroup(animalGroup(number));}
    static String animalLabelForGroup(int group){
        return group<1||group>25?"":String.format(Locale.ROOT,"%02d · %s",group,ANIMALS[group-1]);
    }
    static String animalAsset(String number) {return animalAssetForGroup(animalGroup(number));}
    static String animalAssetForGroup(int group){
        return group<1||group>25?"":"kiara/animals/"+ANIMAL_FILES[group-1]+".png";
    }
    // Adapted from the verified desktop presentation() window.
    // receivedAt is an observation on this device, never a claimed source publication time.
    enum Phase { WAITING, PENDING, DELAYED, RESULT }
    static Phase phase(long now,long scheduled,long verifiedDraw,long receivedAt) {
        boolean valid=verifiedDraw>=0 && verifiedDraw<=now;
        if(!valid)verifiedDraw=-1L;
        long observation=valid&&receivedAt>=verifiedDraw&&receivedAt<=now?receivedAt:verifiedDraw;
        long end=valid?observation+20*MINUTE:-1L;
        if(scheduled>=0 && scheduled>verifiedDraw && scheduled-10*MINUTE<=now && now<scheduled+90*MINUTE)
            return now>=scheduled+30*MINUTE?Phase.DELAYED:Phase.PENDING;
        if(valid && now<end)return Phase.RESULT;
        return Phase.WAITING;
    }
    static int scheduledGame(long now,long[] scheduled,long[] verified,long[] received,int fallback) {
        int[] active=new int[3];int n=0;
        for(int i=0;i<3;i++)if(phase(now,scheduled[i],verified[i],received[i])!=Phase.WAITING)active[n++]=i;
        if(n>0)return active[(int)Math.floorMod(now/MINUTE,(long)n)];
        long earliest=Long.MAX_VALUE;
        for(int i=0;i<3;i++)if(scheduled[i]>=now && scheduled[i]<earliest){earliest=scheduled[i];fallback=i;}
        return fallback;
    }
    // Editorial disclosure windows, separate from the server's actual draw calendar.
    // Preserve the existing 10 min preview and 90 min delayed-event limit.
    static boolean federalEditorialWindow(long now) {
        java.time.ZonedDateTime local=java.time.Instant.ofEpochMilli(now).atZone(java.time.ZoneId.of("America/Fortaleza"));
        int due;
        switch(local.getDayOfWeek()){
            case WEDNESDAY: due=20*60; break;
            case SUNDAY: due=11*60; break;
            default: return false;
        }
        int minute=local.getHour()*60+local.getMinute();
        return minute>=due-10 && minute<due+90;
    }
    // Federal results identify a date at midnight, not a source publication time.
    // Only a matching explicit official calendar slot may drive automatic presentation.
    static long federalPresentationTime(long resultDate,long calendarSlot) {
        if(resultDate<0||calendarSlot<0)return -1L;
        java.time.ZoneId zone=java.time.ZoneId.of("America/Fortaleza");
        java.time.ZonedDateTime result=java.time.Instant.ofEpochMilli(resultDate).atZone(zone);
        java.time.ZonedDateTime slot=java.time.Instant.ofEpochMilli(calendarSlot).atZone(zone);
        if(!result.toLocalDate().equals(slot.toLocalDate())||!result.toLocalTime().equals(java.time.LocalTime.MIDNIGHT))return -1L;
        boolean due=(slot.getDayOfWeek()==java.time.DayOfWeek.WEDNESDAY&&slot.toLocalTime().equals(java.time.LocalTime.of(20,0)))||
                    (slot.getDayOfWeek()==java.time.DayOfWeek.SUNDAY&&slot.toLocalTime().equals(java.time.LocalTime.of(11,0)));
        return due?calendarSlot:-1L;
    }
    static int editorialGame(long now,long[] scheduled,long[] verified,long[] received,int fallback) {
        int safeFallback=fallback==2?0:fallback;
        if(federalEditorialWindow(now))return scheduledGame(now,scheduled,verified,received,safeFallback);
        long[] s=scheduled.clone(),v=verified.clone(),r=received.clone();
        s[2]=v[2]=r[2]=-1L;
        return scheduledGame(now,s,v,r,safeFallback);
    }
    static boolean recentResult(long now,long draw) {
        return draw>=0 && draw<=now && now-draw<=90*MINUTE;
    }
}
