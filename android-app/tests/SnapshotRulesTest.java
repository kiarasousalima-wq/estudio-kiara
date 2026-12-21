package br.com.kiara.online;
public final class SnapshotRulesTest {
    static int checks;
    static void eq(Object actual,Object expected,String name){
        if(!actual.equals(expected))throw new AssertionError(name+": "+actual+" != "+expected);
        checks++;System.out.println("PASS "+name);
    }
    public static void main(String[] args){
        long n=PresentationRules.timestamp("2026-12-02T00:01:00-03:00");
        eq(SnapshotRules.validAge(n,n),true,"current copy");
        eq(SnapshotRules.validAge(n,n-SnapshotRules.MAX_AGE),true,"24h boundary");
        eq(SnapshotRules.validAge(n,n-SnapshotRules.MAX_AGE-1),false,"expired copy");
        eq(SnapshotRules.validAge(n,n+1),false,"future copy");
        eq(SnapshotRules.validAge(n,-1),false,"missing timestamp");
        eq(SnapshotRules.historicalDraw(n,n-1,n),true,"historical row");
        eq(SnapshotRules.historicalDraw(n,n,n-1),false,"row later than consultation");
        eq(SnapshotRules.historicalDraw(n,n,n+1),false,"future consultation");
        eq(SnapshotRules.historicalDraw(n,-1,n),false,"unknown row timestamp");
        eq(SnapshotRules.day(n),"2026-12-02","Fortaleza day");
        eq(SnapshotRules.day(n-120000),"2026-12-01","local midnight");
        eq(SnapshotRules.dayOffset(n,-1),"2026-12-01","yesterday");
        eq(SnapshotRules.validGame("rio"),true,"Rio supported");
        eq(SnapshotRules.validGame("look"),true,"Look supported");
        eq(SnapshotRules.validGame("federal"),true,"Federal supported");
        eq(SnapshotRules.validGame("unknown"),false,"unknown game");
        eq(SnapshotRules.positions("rio"),7,"seven positions");
        eq(SnapshotRules.positions("federal"),5,"five positions");
        eq(SnapshotRules.validPrize("rio",0,"0000"),true,"zero preserved");
        eq(SnapshotRules.validPrize("look",6,"062"),true,"centena preserved");
        eq(SnapshotRules.validPrize("look",6,"0062"),true,"four-digit seventh preserved");
        eq(SnapshotRules.validPrize("look",0,"062"),false,"no inferred leading zero");
        eq(SnapshotRules.validPrize("federal",0,"00001"),true,"five digit ticket");
        eq(SnapshotRules.validPrize("federal",0,"000001"),true,"six digit ticket");
        eq(SnapshotRules.validPrize("federal",5,"000001"),false,"no sixth ticket");
        eq(SnapshotRules.validPrize("rio",7,"0000"),false,"no eighth position");
        eq(SnapshotRules.validPrize("rio",0,null),false,"no null");
        eq(SnapshotRules.validPrize("rio",0,"12 3"),false,"no implicit correction");
        eq(SnapshotRules.validPublishedCount("rio",5),true,"preserve verified five-position prefix");
        eq(SnapshotRules.validPublishedCount("look",6),true,"preserve verified six-position prefix");
        eq(SnapshotRules.validPublishedCount("rio",7),true,"preserve all seven");
        eq(SnapshotRules.validPublishedCount("rio",4),false,"unpublished observations not archived");
        eq(SnapshotRules.validPublishedCount("look",8),false,"out of range");
        eq(SnapshotRules.validPublishedCount("federal",5),true,"federal five");
        eq(SnapshotRules.validPublishedCount("federal",6),false,"federal rejects extra position");
        System.out.println("TOTAL "+checks+" SNAPSHOT PASS");
    }
}
