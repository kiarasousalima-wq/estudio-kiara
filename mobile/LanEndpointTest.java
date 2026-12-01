package br.com.kiara.mobile;
public class LanEndpointTest {
    public static void main(String[] args) throws Exception {
        int total=0;
        for(String input:new String[]{LanEndpoint.BASE,LanEndpoint.BASE+"/",LanEndpoint.BASE+"/painel"}){
            if(!LanEndpoint.BASE.equals(LanEndpoint.validate(input)))throw new AssertionError(input);
            total++;
        }
        for(String input:new String[]{"http://127.0.0.1:8790","http://192.168.0.4:8788","https://192.168.0.3:8788","http://192.168.0.3:8790","http://192.168.0.3:8788/api/state","http://192.168.0.3:8788?x=1","http://192.168.0.3:8788#x","http://192.168.0.3:8788@evil.example","http://evil.example","file:///tmp/test","http://192.168.0.3:8788//painel","http://192.168.0.3:8788/../painel"}){
            try{LanEndpoint.validate(input);throw new AssertionError("Unexpected acceptance: "+input);}
            catch(java.io.IOException expected){total++;}
        }
        System.out.println("PASS: "+total+" endpoint cases");
    }
}
