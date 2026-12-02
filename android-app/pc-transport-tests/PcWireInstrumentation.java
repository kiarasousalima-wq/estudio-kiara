package br.com.kiara.online;
import android.app.Activity;
import android.app.Instrumentation;
import android.os.Bundle;

/** Internal emulator only, speaks HTTPS to the exact PC HTTP handler with synthetic state. */
public final class PcWireInstrumentation extends Instrumentation {
 private String pin,code;private int count;
 interface Job {void run() throws Exception;}
 @Override public void onCreate(Bundle args){super.onCreate(args);pin=args.getString("pin");code=args.getString("pairing");start();}
 private void check(boolean condition,String name){if(!condition)throw new AssertionError(name);count++;}
 private void denied(Job job,String name)throws Exception{boolean blocked=false;try{job.run();}catch(java.io.IOException|java.security.GeneralSecurityException e){blocked=true;}check(blocked,name);}
 private PcRemoteClient.Pairing payload(String fp,String secret)throws Exception{return new PcRemoteClient.Pairing("KIARA2|10.0.2.2|18796|"+fp+"|"+secret);}
 @Override public void onStart(){
  Bundle result=new Bundle();
  try{
   check(pin!=null&&pin.matches("[0-9a-f]{64}")&&PcRemoteClient.secret(code),"fixture credentials");
   String wrong=(pin.charAt(0)=='0'?"1":"0")+pin.substring(1);
   denied(()->PcRemoteClient.pair(payload(wrong,code)),"wrong TLS pin fails before pairing");
   String bad=(code.charAt(0)=='A'?"B":"A")+code.substring(1);
   denied(()->PcRemoteClient.pair(payload(pin,bad)),"bad pairing code rejected");
   PcRemoteClient client=PcRemoteClient.pair(payload(pin,code));
   check(PcRemoteClient.secret(client.credential()),"real HTTPS pairing");
   denied(()->PcRemoteClient.pair(payload(pin,code)),"pairing cannot replay");
   PcRemoteClient.Status initial=client.status();
   check(!initial.hold&&"manual".equals(initial.obs),"authenticated real HTTP state");
   String token=client.credential(),badToken=(token.charAt(0)=='A'?"B":"A")+token.substring(1);
   PcRemoteClient rejected=new PcRemoteClient(client.address,badToken);
   denied(()->rejected.status(),"bad bearer rejected");
   PcRemoteClient.Ticket stale=client.prepare(PcRemoteClient.EMERGENCY);
   PcRemoteClient.Ticket automatic=client.prepare(PcRemoteClient.AUTO);
   denied(()->client.confirm(stale),"server invalidates previous ticket");
   client.confirm(automatic);check("automatico".equals(client.status().obs),"automatic action applied");
   denied(()->client.confirm(automatic),"client blocks ticket replay");
   client.confirm(client.prepare(PcRemoteClient.EMERGENCY));
   PcRemoteClient.Status finalState=client.status();
   check(finalState.hold&&"automatico".equals(finalState.obs),"emergency action applied");
   result.putString("stream","KIARA_PC_WIRE_PASS "+count+"\n");finish(Activity.RESULT_OK,result);
  }catch(Throwable e){result.putString("stream","KIARA_PC_WIRE_FAIL "+e.getClass().getSimpleName()+"\n");finish(Activity.RESULT_CANCELED,result);}
 }
}
