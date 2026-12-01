package br.com.kiara.mobile;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;

final class LanEndpoint {
    static final String BASE="http://192.168.0.3:8788";
    static String validate(String input) throws IOException {
        String s=input.trim();
        if(s.equals(BASE)||s.equals(BASE+"/")||s.equals(BASE+"/painel"))return BASE;
        throw new IOException("Endereço local diferente do autorizado");
    }
    static String read(String input) throws IOException {
        HttpURLConnection c=(HttpURLConnection)new URL(validate(input)+"/api/resumo").openConnection(Proxy.NO_PROXY);
        c.setInstanceFollowRedirects(false);
        c.setConnectTimeout(3000);c.setReadTimeout(5000);
        c.setRequestMethod("GET");c.setUseCaches(false);
        c.setRequestProperty("Accept","application/json");
        try {
            int code=c.getResponseCode();
            if(code!=200)throw new IOException("HTTP "+code);
            String mime=c.getContentType();
            if(mime==null||!mime.split(";")[0].trim().equalsIgnoreCase("application/json"))throw new IOException("Resposta não JSON");
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(InputStream in=c.getInputStream()){
                byte[] b=new byte[1024];int n;
                while((n=in.read(b))!=-1){
                    if(out.size()+n>16384)throw new IOException("Resposta muito grande");
                    out.write(b,0,n);
                }
            }
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        } finally {c.disconnect();}
    }
}
