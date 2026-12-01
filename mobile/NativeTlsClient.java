package br.com.kiara.mobile;

import javax.net.ssl.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.X509Certificate;
import java.security.cert.CertificateException;
import java.util.*;

/** Native Java TLS client proof, loopback only. No Android UI or production commands. */
public final class NativeTlsClient {
    private final int port;
    private final byte[] pin;
    public NativeTlsClient(int port,String fingerprint){
        if(port<1||port>65535||fingerprint==null||!fingerprint.matches("[0-9a-f]{64}"))throw new IllegalArgumentException("invalid identity");
        this.port=port;pin=new byte[32];for(int i=0;i<32;i++)pin[i]=(byte)Integer.parseInt(fingerprint.substring(i*2,i*2+2),16);
    }
    private SSLContext context()throws GeneralSecurityException{
        X509TrustManager trust=new X509TrustManager(){
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
            public void checkClientTrusted(X509Certificate[] chain,String auth)throws CertificateException{throw new CertificateException("client cert unsupported");}
            public void checkServerTrusted(X509Certificate[] chain,String auth)throws CertificateException{
                if(chain==null||chain.length!=1)throw new CertificateException("unexpected certificate chain");
                chain[0].checkValidity();
                try{if(!MessageDigest.isEqual(pin,MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded())))throw new CertificateException("paired identity differs");}
                catch(NoSuchAlgorithmException e){throw new CertificateException(e);}
            }
        };
        SSLContext ctx=SSLContext.getInstance("TLS");ctx.init(null,new TrustManager[]{trust},new SecureRandom());return ctx;
    }
    public static final class Reply{public final int status;public final String body;Reply(int status,String body){this.status=status;this.body=body;}}
    private static String credential(String s){if(s==null||!s.matches("[A-Za-z0-9_-]{43}"))throw new IllegalArgumentException("invalid credential");return s;}
    public Reply pair(String code)throws Exception{return request("/ensaio/parear",null,"{\"pairing\":\""+credential(code)+"\"}");}
    public Reply state(String token)throws Exception{return request("/ensaio/estado",credential(token),null);}
    public Reply prepare(String token)throws Exception{return request("/api/controle/preparar",credential(token),"{\"action\":\"ativar_emergencia\"}");}
    public Reply confirm(String token,String ticket)throws Exception{
        if(ticket==null||!ticket.matches("[A-Za-z0-9_-]{32}"))throw new IllegalArgumentException("invalid ticket");
        return request("/api/controle/confirmar",credential(token),"{\"action\":\"ativar_emergencia\",\"confirmation\":\""+ticket+"\"}");
    }
    private static String line(InputStream in)throws IOException{
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        for(int i=0;i<2048;i++){int v=in.read();if(v<0)throw new EOFException();if(v==13){if(in.read()!=10)throw new IOException("bad line");return b.toString("US-ASCII");}if(v<32||v>126)throw new IOException("bad header");b.write(v);}
        throw new IOException("header too long");
    }
    private Reply request(String path,String token,String body)throws Exception{
        byte[] raw=body==null?new byte[0]:body.getBytes(StandardCharsets.UTF_8);
        // Exactly one TCP/TLS connection and one request. No redirects or retry.
        try(Socket socket=new Socket()){
            socket.connect(new InetSocketAddress("127.0.0.1",port),3000);socket.setSoTimeout(5000);
            try(SSLSocket tls=(SSLSocket)context().getSocketFactory().createSocket(socket,"127.0.0.1",port,true)){
                List<String> allowed=new ArrayList<>();for(String p:tls.getSupportedProtocols())if(p.equals("TLSv1.2")||p.equals("TLSv1.3"))allowed.add(p);
                tls.setEnabledProtocols(allowed.toArray(new String[0]));tls.setSoTimeout(5000);
                tls.startHandshake();
                String header=(body==null?"GET":"POST")+" "+path+" HTTP/1.1\r\nHost: 127.0.0.1:"+port+"\r\nConnection: close\r\nAccept: application/json\r\n";
                if(token!=null)header+="Authorization: Bearer "+token+"\r\n";
                if(body!=null)header+="Content-Type: application/json\r\nContent-Length: "+raw.length+"\r\n";
                OutputStream out=tls.getOutputStream();out.write((header+"\r\n").getBytes(StandardCharsets.US_ASCII));out.write(raw);out.flush();
                InputStream in=new BufferedInputStream(tls.getInputStream());String status=line(in);
                if(!status.matches("HTTP/1\\.[01] [1-5][0-9]{2} .+"))throw new IOException("bad status");
                int code=Integer.parseInt(status.substring(9,12));if(code<200||code>=300&&code<400)throw new IOException("unexpected status");
                Map<String,String> h=new HashMap<>();boolean ended=false;
                for(int i=0;i<40;i++){String l=line(in);if(l.isEmpty()){ended=true;break;}int j=l.indexOf(':');if(j<1)throw new IOException("bad header");String k=l.substring(0,j).toLowerCase(Locale.ROOT),v=l.substring(j+1).trim();if(h.put(k,v)!=null)throw new IOException("duplicate header");}
                if(!ended||h.containsKey("transfer-encoding")||!"application/json".equals(h.get("content-type")))throw new IOException("invalid response");
                String length=h.get("content-length");if(length==null||!length.matches("[0-9]{1,4}"))throw new IOException("length");int n=Integer.parseInt(length);if(n>8192)throw new IOException("response too large");
                byte[] data=new byte[n];new DataInputStream(in).readFully(data);return new Reply(code,new String(data,StandardCharsets.UTF_8));
            }
        }
    }
}
