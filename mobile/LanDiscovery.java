package br.com.kiara.mobile;

import java.io.IOException;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Locale;

final class LanDiscovery {
    static final int PORT=8788;
    static final String DEFAULT="http://192.168.0.3:8788";
    static byte[] address(String text) throws IOException {
        if(text==null||!text.matches("(?:0|[1-9][0-9]{0,2})(?:\\.(?:0|[1-9][0-9]{0,2})){3}"))throw new IOException("IPv4 inválido");
        String[] p=text.split("\\.");byte[] b=new byte[4];
        for(int i=0;i<4;i++){int v=Integer.parseInt(p[i]);if(v>255)throw new IOException("IPv4 inválido");b[i]=(byte)v;}
        int a=b[0]&255,c=b[1]&255,d=b[3]&255;
        if(!(a==10||(a==172&&c>=16&&c<=31)||(a==192&&c==168))||d==0||d==255)throw new IOException("IPv4 fora da rede local");
        return b;
    }
    static String base(String text) throws IOException {
        if(text==null)throw new IOException("Endereço inválido");
        String s=text.trim();
        if(!s.matches("http://[0-9.]+:8788(?:/|/painel)?"))throw new IOException("Endereço inválido");
        String ip=s.substring(7,s.indexOf(':',7));
        address(ip);
        return "http://"+ip+":8788";
    }
    static byte[] host(String s)throws IOException{return address(base(s).substring(7).split(":")[0]);}
    static boolean peer(byte[] local,byte[] other){
        if(local.length!=4||other.length!=4||Arrays.equals(local,other))return false;
        try {address(InetAddress.getByAddress(local).getHostAddress());address(InetAddress.getByAddress(other).getHostAddress());}catch(IOException e){return false;}
        return local[0]==other[0]&&local[1]==other[1]&&local[2]==other[2];
    }
    static String nonce(){
        byte[] b=new byte[16];new SecureRandom().nextBytes(b);StringBuilder s=new StringBuilder();
        for(byte x:b)s.append(String.format(Locale.ROOT,"%02x",x&255));return s.toString();
    }
    static byte[] query(String nonce){if(!nonce.matches("[0-9a-f]{32}"))throw new IllegalArgumentException();return ("KIARA-DISCOVER-1 "+nonce).getBytes(StandardCharsets.US_ASCII);}
    static String accepted(DatagramPacket p,byte[] local,String nonce)throws IOException{
        if(p.getPort()!=PORT||!peer(local,p.getAddress().getAddress()))return null;
        byte[] expected=("KIARA-HERE-1 "+nonce).getBytes(StandardCharsets.US_ASCII);
        if(p.getLength()!=expected.length)return null;
        for(int i=0;i<expected.length;i++)if(p.getData()[p.getOffset()+i]!=expected[i])return null;
        return base("http://"+p.getAddress().getHostAddress()+":8788");
    }
}
