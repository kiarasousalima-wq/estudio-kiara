package br.com.kiara.online;

import java.time.Instant;
import java.time.ZoneId;

/** A last-known historical copy is never an input to the live display. */
final class SnapshotRules {
    static final int MAX_BYTES=262144,MAX_ROWS=60;
    static final long MAX_AGE=24*60*60000L;
    static final ZoneId FORTALEZA=ZoneId.of("America/Fortaleza");
    private SnapshotRules(){}
    static boolean validAge(long now,long checked){
        return checked>=0&&checked<=now&&now-checked<=MAX_AGE;
    }
    static boolean validGame(String game){return "rio".equals(game)||"look".equals(game)||"federal".equals(game);}
    static int positions(String game){return "federal".equals(game)?5:7;}
    // Existing PC normalize_prizes accepts an explicitly verified prefix of five to seven.
    static boolean validPublishedCount(String game,int count){
        return validGame(game)&&count>=5&&count<=positions(game);
    }
    static boolean validPrize(String game,int index,String value){
        if(!validGame(game)||index<0||index>=positions(game)||value==null)return false;
        return value.matches("federal".equals(game)?"[0-9]{5,6}":index==6?"[0-9]{3,4}":"[0-9]{4}");
    }
    static boolean historicalDraw(long now,long draw,long checked){
        return draw>=0&&draw<=checked&&checked<=now;
    }
    static String day(long time){return Instant.ofEpochMilli(time).atZone(FORTALEZA).toLocalDate().toString();}
    static String dayOffset(long now,int offset){return Instant.ofEpochMilli(now).atZone(FORTALEZA).toLocalDate().plusDays(offset).toString();}
}
