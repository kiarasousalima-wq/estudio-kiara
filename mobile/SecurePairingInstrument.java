package br.com.kiara.mobile;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import java.security.KeyStore;

/** Exercises real AndroidKeyStore, using only synthetic credentials. */
public final class SecurePairingInstrument extends Instrumentation {
    private Bundle args;
    private int count;
    @Override public void onCreate(Bundle a){super.onCreate(a);args=a;start();}
    private void check(boolean value){if(!value)throw new AssertionError("case "+count);count++;}
    private interface Job{void run()throws Exception;}
    private void rejects(Job job)throws Exception{boolean blocked=false;try{job.run();}catch(Exception e){blocked=true;}check(blocked);}
    private static final String PIN="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";
    private static final String TOKEN="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopq";
    @Override public void onStart(){
        Bundle result=new Bundle();
        try{
            Context c=getTargetContext();
            SecurePairingStore s=new SecurePairingStore(c);
            SharedPreferences p=c.getSharedPreferences(SecurePairingStore.PREFS,Context.MODE_PRIVATE);
            String phase=args.getString("phase","");
            if(phase.equals("save")){
                s.forgetLocal();check(!s.hasRecord());check(s.load()==null);
                rejects(()->new SecurePairingStore.Identity(999,PIN,TOKEN));
                rejects(()->new SecurePairingStore.Identity(18795,"x",TOKEN));
                rejects(()->new SecurePairingStore.Identity(18795,PIN,"x"));
                SecurePairingStore.Identity id=new SecurePairingStore.Identity(18795,PIN,TOKEN);
                s.saveNew(id);check(s.hasRecord());
                String r=p.getString(SecurePairingStore.RECORD,"");check(!r.contains(TOKEN)&&!r.contains(PIN));
                KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
                check(ks.containsAlias(SecurePairingStore.ALIAS));check(ks.getKey(SecurePairingStore.ALIAS,null).getEncoded()==null);
                rejects(()->s.saveNew(id));
                check(new SecurePairingStore(c).load().token.equals(TOKEN));
            }else if(phase.equals("restore")){
                SecurePairingStore.Identity id=s.load();check(id!=null);check(id.port==18795&&id.pin.equals(PIN)&&id.token.equals(TOKEN));
                String r=p.getString(SecurePairingStore.RECORD,"");
                String[] fields=r.split(":");byte[] bytes=android.util.Base64.decode(fields[1],android.util.Base64.NO_WRAP);bytes[0]^=1;
                check(p.edit().putString(SecurePairingStore.RECORD,fields[0]+":"+android.util.Base64.encodeToString(bytes,android.util.Base64.NO_WRAP)).commit());
                rejects(()->s.load());
                check(p.edit().putString(SecurePairingStore.RECORD,r).commit());check(s.load().token.equals(TOKEN));
                KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);ks.deleteEntry(SecurePairingStore.ALIAS);
                rejects(()->s.load());rejects(()->s.saveNew(id));check(!ks.containsAlias(SecurePairingStore.ALIAS));
                s.forgetLocal();check(s.load()==null);check(!s.hasRecord());
                s.saveNew(id);check(s.load().token.equals(TOKEN));s.forgetLocal();
                check(!s.hasRecord());
            }else if(phase.equals("forgotten")){
                check(!s.hasRecord());check(s.load()==null);
                KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);check(!ks.containsAlias(SecurePairingStore.ALIAS));
            }else if(phase.equals("pair")){
                NativePairingSession session=new NativePairingSession(c);
                check(!session.paired());
                int port=Integer.parseInt(args.getString("port"));
                String pin=args.getString("pin"),code=args.getString("paircode");
                String wrong=(pin.startsWith("0")?"1":"0")+pin.substring(1);
                rejects(()->session.pair(port,wrong,code));check(!session.paired());
                session.pair(port,pin,code);check(session.paired());check(!session.state());
                rejects(()->session.pair(port,pin,code));
            }else if(phase.equals("reconnect")){
                NativePairingSession session=new NativePairingSession(c);
                check(session.paired());check(!session.state());
            }else if(phase.equals("revoked")){
                NativePairingSession session=new NativePairingSession(c);
                check(session.paired());rejects(()->session.state());
                session.forgetLocal();check(!session.paired());
            }else throw new AssertionError("phase");
            result.putString("stream","PASS_SECURE_STORE "+phase+" "+count+"\n");finish(Activity.RESULT_OK,result);
        }catch(Throwable failure){result.putString("stream","FAIL_SECURE_STORE "+failure.getClass().getSimpleName()+" at "+count+"\n");finish(Activity.RESULT_CANCELED,result);}
    }
}
