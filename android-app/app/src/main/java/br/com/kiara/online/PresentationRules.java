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
    static String animalLabel(String number) {
        if(number==null||!number.matches("[0-9]{3,4}"))return "";
        int end=Integer.parseInt(number.substring(number.length()-2));
        int group=end==0?25:(end-1)/4+1;
        return String.format(Locale.ROOT,"%02d · %s",group,ANIMALS[group-1]);
    }
    static boolean recentResult(long now,long draw) {
        return draw>=0 && draw<=now && now-draw<=90*MINUTE;
    }
}
