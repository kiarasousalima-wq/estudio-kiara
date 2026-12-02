package br.com.kiara.online;
public final class LocalOperationTest {
 public static void main(String[] args){
  int count=0;
  for(boolean paused:new boolean[]{false,true})for(boolean test:new boolean[]{false,true})for(boolean connected:new boolean[]{false,true}){
   LocalOperation.Output expected=paused?LocalOperation.Output.EMERGENCY:test?LocalOperation.Output.TEST:connected?LocalOperation.Output.REAL:LocalOperation.Output.OFFLINE;
   LocalOperation.Output actual=LocalOperation.output(paused,test,connected);
   if(actual!=expected)throw new AssertionError("incorrect output");
   boolean allowed=expected==LocalOperation.Output.REAL;
   if(LocalOperation.showVerified(paused,test,connected)!=allowed)throw new AssertionError("unsafe display");
   if(LocalOperation.automaticAudio(paused,test,connected)!=allowed)throw new AssertionError("unsafe audio");
   count+=3;
   System.out.println("PASS "+paused+"/"+test+"/"+connected+" "+actual);
  }
  if(LocalOperation.output(false,true,true)!=LocalOperation.Output.TEST)throw new AssertionError("resume left rehearsal");
  System.out.println("TOTAL "+(count+1)+" LOCAL OPERATION PASS");
 }
}
