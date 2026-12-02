package br.com.kiara.online;
public final class NoticeRulesTest {
    static int checks;
    static void eq(boolean actual,boolean expected,String name){
        if(actual!=expected)throw new AssertionError(name);
        checks++;System.out.println("PASS "+name);
    }
    public static void main(String[] args){
        long m=60000L,n=PresentationRules.timestamp("2026-12-02T10:00:00-03:00");
        eq(NoticeRules.fresh(n,n-5*m),true,"fresh feed boundary");
        eq(NoticeRules.fresh(n,n-5*m-1),false,"stale feed");
        eq(NoticeRules.fresh(n,n+1),false,"future feed");
        eq(NoticeRules.fresh(n,-1),false,"missing feed time");
        eq(NoticeRules.baseline(false,n-m,n),false,"no notice first connection");
        eq(NoticeRules.baseline(true,n,n),false,"identical feed cycle");
        eq(NoticeRules.baseline(true,n+1,n),false,"out of order feed");
        eq(NoticeRules.baseline(true,n-91*m,n),false,"reconnect after long gap");
        eq(NoticeRules.baseline(true,n-15*m,n),true,"known prior cycle");
        eq(NoticeRules.changed(n,n,n-m,-1,"a",""),true,"new verified row");
        eq(NoticeRules.changed(n,n,n-m,n-m,"a","a"),false,"duplicate suppressed");
        eq(NoticeRules.changed(n,n,n-m,n-m,"b","a"),true,"verified correction");
        eq(NoticeRules.changed(n,n,n-2*m,n-m,"b","a"),false,"older result not replayed");
        eq(NoticeRules.changed(n,n,n+1,-1,"a",""),false,"future draw");
        eq(NoticeRules.changed(n,n-m,n,-1,"a",""),false,"draw after consultation");
        eq(NoticeRules.changed(n,n,n-91*m,-1,"a",""),false,"archive not announced");
        eq(NoticeRules.changed(n,n,n-m,-1,"",""),false,"no fingerprint");
        eq(NoticeRules.changed(n,n-6*m,n-7*m,-1,"a",""),false,"stale response not announced");
        for(boolean enabled:new boolean[]{false,true})for(boolean permission:new boolean[]{false,true})
            for(boolean foreground:new boolean[]{false,true})for(boolean paused:new boolean[]{false,true})for(boolean test:new boolean[]{false,true})
                eq(NoticeRules.allowed(enabled,permission,foreground,paused,test),enabled&&permission&&!foreground&&!paused&&!test,"notification permission and local mode gate");
        System.out.println("TOTAL "+checks+" NOTICE PASS");
    }
}
