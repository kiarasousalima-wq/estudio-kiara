package br.com.kiara.mobile;

import java.net.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

public class LanDiscoveryTest {
    static int count;
    static void check(boolean value){if(!value)throw new AssertionError("case "+count);count++;}
    static DatagramPacket response(String address,int port,String payload)throws Exception{
        byte[] raw=payload.getBytes(StandardCharsets.US_ASCII);
        return new DatagramPacket(raw,raw.length,InetAddress.getByAddress(LanDiscovery.address(address)),port);
    }
    public static void main(String[] args)throws Exception{
        String nonce="0123456789abcdef0123456789abcdef",good="KIARA-HERE-1 "+nonce;
        byte[] local=LanDiscovery.address("192.168.0.4");
        check(new String(LanDiscovery.query(nonce),StandardCharsets.US_ASCII).equals("KIARA-DISCOVER-1 "+nonce));
        check(LanDiscovery.nonce().matches("[0-9a-f]{32}"));
        for(int i=10;i<30;i++){
            String ip="192.168.0."+i;
            check(("http://"+ip+":8788").equals(LanDiscovery.accepted(response(ip,8788,good),local,nonce)));
        }
        for(String ip:new String[]{"192.168.1.5","10.0.0.3","172.16.0.9","192.168.0.4"})
            check(LanDiscovery.accepted(response(ip,8788,good),local,nonce)==null);
        check(LanDiscovery.accepted(response("192.168.0.3",8789,good),local,nonce)==null);
        for(String body:new String[]{good+" ",good+"\n",good.substring(1),good.replace('a','b'),"KIARA-HERE-1 "+LanDiscovery.nonce()})
            check(LanDiscovery.accepted(response("192.168.0.3",8788,body),local,nonce)==null);
        for(String input:new String[]{"http://192.168.0.3:8788","http://10.3.4.5:8788/painel","http://172.31.2.3:8788/"})
            check(LanDiscovery.base(input).endsWith(":8788"));
        for(String input:new String[]{"http://8.8.8.8:8788","http://192.168.0.3:8790","http://127.0.0.1:8788","http://192.168.0.255:8788","http://192.168.0.0:8788","http://192.168.00.3:8788","http://192.168.0.256:8788","http://192.168.0.3:8788/../painel","http://192.168.0.3:8788?x=1","http://192.168.0.3:8788@evil.example","https://192.168.0.3:8788","http://evil.example:8788","http://100.64.0.1:8788"}){
            try{LanDiscovery.base(input);throw new AssertionError(input);}catch(IOException expected){count++;}
        }
        System.out.println("PASS: "+count+" discovery cases");
    }
}
