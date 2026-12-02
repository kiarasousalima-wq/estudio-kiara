package br.com.kiara.online;
public final class PresentationRulesTest {
    static int checks;
    static void eq(Object actual,Object expected,String name){
        if(!actual.equals(expected))throw new AssertionError(name+": "+actual+" != "+expected);
        checks++;
        System.out.println("PASS "+name);
    }
    public static void main(String[] args){
        long n=PresentationRules.timestamp("2026-12-02T10:00:00-03:00"),m=60000L;
        eq(PresentationRules.timestamp("2026-12-02T13:00:00Z"),n,"timezone");
        eq(PresentationRules.timestamp("invalid"),-1L,"invalid timestamp");
        eq(PresentationRules.countdown(n,n+3661000),"01:01:01","countdown");
        eq(PresentationRules.countdown(n,n+1),"00:00:01","ceil second");
        eq(PresentationRules.countdown(n,-1),"Horário não informado","missing schedule");
        eq(PresentationRules.countdown(n,n),"Aguardando atualização da agenda","no negative countdown");
        eq(PresentationRules.pollDelay(n,n+10*m,-1),10000L,"near schedule");
        eq(PresentationRules.pollDelay(n,n+11*m,-1),30000L,"normal interval");
        eq(PresentationRules.pollDelay(n,n-20*m,-1),10000L,"recent due");
        eq(PresentationRules.pollDelay(n,n-21*m,-1),30000L,"expired due");
        eq(PresentationRules.pollDelay(n,-1,n-2*m),10000L,"recent verified draw");
        eq(PresentationRules.pollDelay(n,-1,-1),30000L,"no schedule");
        eq(PresentationRules.automaticGame(n,new long[]{n+2*m,n+3*m,-1},new long[]{-1,-1,n-5*m},2),0,"priority upcoming");
        eq(PresentationRules.automaticGame(n,new long[]{-1,-1,-1},new long[]{-1,-1,n-5*m},0),2,"verified fallback");
        eq(PresentationRules.automaticGame(n,new long[]{n+90*m,n+30*m,-1},new long[]{-1,-1,-1},0),1,"next available schedule");
        eq(PresentationRules.automaticGame(n,new long[]{-1,-1,-1},new long[]{-1,-1,-1},2),2,"manual fallback");
        int a=PresentationRules.automaticGame(n,new long[]{-1,-1,-1},new long[]{n-2*m,n-2*m,-1},2);
        int b=PresentationRules.automaticGame(n+m,new long[]{-1,-1,-1},new long[]{n-2*m,n-2*m,-1},2);
        eq(a!=b,true,"minute alternation");
        eq(PresentationRules.recentResult(n,n+1),false,"no future results");
        eq(PresentationRules.recentResult(n,n-91*m),false,"no late alert");
        eq(PresentationRules.recentResult(n,n-2*m),true,"recent result");
        eq(PresentationRules.animalLabel("0000"),"25 · Vaca","zero preserved");
        eq(PresentationRules.animalLabel("0001"),"01 · Avestruz","first group");
        eq(PresentationRules.animalLabel("062"),"16 · Leão","centena");
        eq(PresentationRules.animalLabel(""),"","no fabricated label");
        PresentationRules.Phase waiting=PresentationRules.Phase.WAITING,pending=PresentationRules.Phase.PENDING,
            delayed=PresentationRules.Phase.DELAYED,result=PresentationRules.Phase.RESULT;
        eq(PresentationRules.phase(n,n+11*m,-1,-1),waiting,"desktop wait 11 minutes");
        eq(PresentationRules.phase(n,n+10*m,-1,-1),pending,"desktop results window starts 10 minutes before");
        eq(PresentationRules.phase(n,n,-1,-1),pending,"due but not confirmed");
        eq(PresentationRules.phase(n,n-29*m,-1,-1),pending,"pending before late threshold");
        eq(PresentationRules.phase(n,n-30*m,-1,-1),delayed,"late threshold");
        eq(PresentationRules.phase(n,n-90*m,-1,-1),waiting,"expired pending event");
        eq(PresentationRules.phase(n,n-12*m,n-12*m,n-3*m),result,"verified result retained");
        eq(PresentationRules.phase(n,n-31*m,n-31*m,n-19*m),result,"20 minutes from observation");
        eq(PresentationRules.phase(n,n-40*m,n-40*m,n-20*m),waiting,"return to waiting at expiry");
        eq(PresentationRules.phase(n,-1,n-24*m,-1),waiting,"startup cannot revive previous draw");
        eq(PresentationRules.phase(n,n+6*m,n-5*m,n-1*m),pending,"new window cannot display previous draw");
        eq(PresentationRules.phase(n,-1,n+1,n),waiting,"future result not shown");
        eq(PresentationRules.phase(n,-1,n-24*m,n+1),waiting,"future observation cannot revive result");
        eq(PresentationRules.scheduledGame(n,new long[]{n+8*m,-1,-1},new long[]{-1,-1,n-25*m},new long[]{-1,-1,n-25*m},2),0,"choose active window");
        eq(PresentationRules.scheduledGame(n,new long[]{n+60*m,n+90*m,-1},new long[]{-1,-1,-1},new long[]{-1,-1,-1},2),0,"next schedule outside windows");
        int c=PresentationRules.scheduledGame(n,new long[]{n+2*m,n+2*m,-1},new long[]{-1,-1,-1},new long[]{-1,-1,-1},2);
        int d=PresentationRules.scheduledGame(n+m,new long[]{n+2*m,n+2*m,-1},new long[]{-1,-1,-1},new long[]{-1,-1,-1},2);
        eq(c!=d,true,"active modalities alternate by minute");
        long wed=PresentationRules.timestamp("2026-12-02T20:00:00-03:00"),sun=PresentationRules.timestamp("2026-12-06T11:00:00-03:00");
        eq(PresentationRules.federalEditorialWindow(wed-11*m),false,"Wednesday outside advance");
        eq(PresentationRules.federalEditorialWindow(wed-10*m),true,"Wednesday advance");
        eq(PresentationRules.federalEditorialWindow(wed+89*m),true,"Wednesday inside window");
        eq(PresentationRules.federalEditorialWindow(wed+90*m),false,"Wednesday expiry");
        eq(PresentationRules.federalEditorialWindow(sun-10*m),true,"Sunday advance");
        eq(PresentationRules.federalEditorialWindow(sun+90*m),false,"Sunday expiry");
        eq(PresentationRules.federalEditorialWindow(wed+24*60*m),false,"Thursday no editorial window");
        eq(PresentationRules.federalEditorialWindow(PresentationRules.timestamp("2026-12-02T23:00:00Z")),true,"editorial timezone independent of device");
        long[] s={-1,-1,n+2*m},v={-1,-1,-1},r={-1,-1,-1};
        eq(PresentationRules.editorialGame(n,s,v,r,2),0,"Federal cannot be automatic fallback outside window");
        eq(s[2],n+2*m,"server schedule unchanged");
        eq(PresentationRules.editorialGame(wed,new long[]{-1,-1,wed},v,r,0),2,"Federal actual event allowed in window");
        eq(PresentationRules.editorialGame(wed,new long[]{-1,-1,-1},v,r,2),0,"no invented Federal event");
        eq(PresentationRules.editorialGame(n,new long[]{-1,n+2*m,n+2*m},v,r,2),1,"Rio Look automatic focus preserved");
        long midnight=PresentationRules.timestamp("2026-12-02T00:00:00-03:00");
        eq(PresentationRules.federalPresentationTime(midnight,wed),wed,"date-only Federal uses official slot for presentation");
        eq(PresentationRules.federalPresentationTime(midnight,-1L),-1L,"no Federal presentation without explicit slot");
        eq(PresentationRules.federalPresentationTime(midnight,sun),-1L,"old Federal date cannot use another day slot");
        eq(PresentationRules.federalPresentationTime(midnight,wed-m),-1L,"wrong Federal slot time rejected");
        eq(PresentationRules.federalPresentationTime(wed,wed),-1L,"no rewrite of non-midnight identity");
        eq(PresentationRules.phase(wed+m,wed,PresentationRules.federalPresentationTime(midnight,wed),wed),result,"same-day verified Federal enters result phase");
        java.util.Set<String> files=new java.util.HashSet<>();
        for(int i=0;i<100;i++){
            String value=String.format(java.util.Locale.ROOT,"%04d",i);
            int expected=i==0?25:(i-1)/4+1;
            if(PresentationRules.animalGroup(value)!=expected)throw new AssertionError("animal group "+i);
            String asset=PresentationRules.animalAsset(value);
            if(!asset.matches("kiara/animals/[a-z]+\\.png"))throw new AssertionError("asset "+i);
            files.add(asset);
        }
        eq(files.size(),25,"all one hundred endings and 25 distinct original paths");
        eq(PresentationRules.animalAsset("0000"),"kiara/animals/vaca.png","zero uses original Vaca");
        eq(PresentationRules.animalAsset("0001"),"kiara/animals/avestruz.png","first group art");
        eq(PresentationRules.animalAsset("062"),"kiara/animals/leao.png","centena art");
        eq(PresentationRules.animalAsset(""),"","missing value no art");
        System.out.println("TOTAL "+checks+" PASS");
    }
}
