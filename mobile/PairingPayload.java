package br.com.kiara.mobile;
/** Single trusted out-of-band pairing payload, compatible with QR encoding. */
final class PairingPayload {
    static final int PORT=18795;
    final String host,pin,code;
    private PairingPayload(String h,String p,String c){host=h;pin=p;code=c;}
    static String privateHost(String h){
        if(h==null||!h.matches("(?:0|[1-9][0-9]{0,2})(?:\\.(?:0|[1-9][0-9]{0,2})){3}"))throw new IllegalArgumentException("IPv4");
        String[] p=h.split("\\.");int[] a=new int[4];for(int i=0;i<4;i++){a[i]=Integer.parseInt(p[i]);if(a[i]>255)throw new IllegalArgumentException("IPv4");}
        if(!(a[0]==10||a[0]==172&&a[1]>=16&&a[1]<=31||a[0]==192&&a[1]==168)||a[3]==0||a[3]==255)throw new IllegalArgumentException("rede privada");
        return h;
    }
    static PairingPayload parse(String s){
        if(s==null||s.length()>150)throw new IllegalArgumentException("pareamento");
        String[] p=s.trim().split("\\|",-1);
        if(p.length!=5||!p[0].equals("KIARA1")||!p[2].equals("18795")||!p[3].matches("[0-9a-f]{64}")||!p[4].matches("[A-Za-z0-9_-]{43}"))throw new IllegalArgumentException("pareamento");
        return new PairingPayload(privateHost(p[1]),p[3],p[4]);
    }
}
