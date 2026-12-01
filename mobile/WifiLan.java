package br.com.kiara.mobile;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;

final class WifiLan {
    static final class Result {
        final String base,payload;
        Result(String base,String payload){this.base=base;this.payload=payload;}
    }
    static final class Link {
        final Network network;final byte[] local;final int prefix;
        Link(Network n,byte[] b,int p){network=n;local=b;prefix=p;}
        boolean peer(byte[] other){if(!LanDiscovery.peer(local,other))return false;for(int i=0;i<prefix;i++)if(((local[i/8]^other[i/8])&(1<<(7-i%8)))!=0)return false;return true;}
    }
    static Link link(Context context)throws IOException{
        ConnectivityManager cm=(ConnectivityManager)context.getSystemService(Context.CONNECTIVITY_SERVICE);
        if(cm==null)throw new IOException("Wi-Fi indisponível");
        Link selected=null;
        for(Network n:cm.getAllNetworks()){
            NetworkCapabilities c=cm.getNetworkCapabilities(n);
            if(c==null||!c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)||c.hasTransport(NetworkCapabilities.TRANSPORT_VPN))continue;
            LinkProperties props=cm.getLinkProperties(n);if(props==null)continue;
            for(LinkAddress a:props.getLinkAddresses()){
                if(!(a.getAddress() instanceof Inet4Address)||a.getPrefixLength()<8||a.getPrefixLength()>30)continue;
                byte[] ip;try{ip=LanDiscovery.address(a.getAddress().getHostAddress());}catch(IOException e){continue;}
                if(selected!=null)throw new IOException("Mais de uma rede Wi-Fi local");
                selected=new Link(n,ip,a.getPrefixLength());
            }
        }
        if(selected==null)throw new IOException("Conecte ao Wi-Fi local");
        return selected;
    }
    static String discover(Link l)throws IOException{
        String nonce=LanDiscovery.nonce();byte[] query=LanDiscovery.query(nonce);
        byte[] broadcast=l.local.clone();for(int i=l.prefix;i<32;i++)broadcast[i/8]|=(byte)(1<<(7-i%8));
        Set<String> peers=new HashSet<>();
        try(DatagramSocket socket=new DatagramSocket(null)){
            socket.bind(new InetSocketAddress(InetAddress.getByAddress(l.local),0));
            l.network.bindSocket(socket);socket.setBroadcast(true);
            socket.send(new DatagramPacket(query,query.length,InetAddress.getByAddress(broadcast),LanDiscovery.PORT));
            long end=android.os.SystemClock.elapsedRealtime()+1200;
            while(android.os.SystemClock.elapsedRealtime()<end){
                int ms=(int)Math.max(1,end-android.os.SystemClock.elapsedRealtime());
                socket.setSoTimeout(ms);DatagramPacket p=new DatagramPacket(new byte[128],128);
                try{socket.receive(p);}catch(SocketTimeoutException e){break;}
                String base=LanDiscovery.accepted(p,l.local,nonce);
                if(base!=null&&l.peer(LanDiscovery.host(base)))peers.add(base);
                if(peers.size()>1)throw new IOException("Mais de um Kiara encontrado");
            }
        }
        if(peers.size()!=1)throw new IOException("Kiara não localizado no Wi-Fi");
        return peers.iterator().next();
    }
    static String read(Link l,String input)throws IOException{
        String base=LanDiscovery.base(input);
        if(!l.peer(LanDiscovery.host(base)))throw new IOException("Servidor fora da rede Wi-Fi");
        HttpURLConnection c=(HttpURLConnection)l.network.openConnection(new URL(base+"/api/resumo"),Proxy.NO_PROXY);
        c.setInstanceFollowRedirects(false);c.setConnectTimeout(1800);c.setReadTimeout(4000);
        c.setRequestMethod("GET");c.setUseCaches(false);c.setRequestProperty("Accept","application/json");
        try{
            int code=c.getResponseCode();if(code!=200)throw new IOException("HTTP "+code);
            String mime=c.getContentType();
            if(mime==null||!mime.split(";")[0].trim().equalsIgnoreCase("application/json"))throw new IOException("Resposta não JSON");
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(InputStream in=c.getInputStream()){
                byte[] b=new byte[1024];int n;
                while((n=in.read(b))!=-1){if(out.size()+n>16384)throw new IOException("Resposta muito grande");out.write(b,0,n);}
            }
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        }finally{c.disconnect();}
    }
    static Result query(Context context,String previous)throws IOException{
        Link l=link(context);
        String base=LanDiscovery.base(previous);
        if(l.peer(LanDiscovery.host(base))){
            try{return new Result(base,read(l,base));}
            catch(ConnectException|SocketTimeoutException|NoRouteToHostException e){/* Discover only after transport failure. */}
        }
        String next=discover(l);return new Result(next,read(l,next));
    }
}
