package br.com.kiara.online;
public final class TransitionRulesTest {
 static int checks;
 static void check(TransitionRules.Action actual,TransitionRules.Action expected,String name){
  if(actual!=expected)throw new AssertionError(name+": "+actual+" != "+expected);
  checks++;System.out.println("PASS "+name);
 }
 public static void main(String[] args){
  TransitionRules t=new TransitionRules();
  TransitionRules.Scene w=TransitionRules.Scene.WAITING,c=TransitionRules.Scene.COUNTDOWN,a=TransitionRules.Scene.ACTIVE,r=TransitionRules.Scene.CONFIRMED;
  TransitionRules.Action n=TransitionRules.Action.NONE,o=TransitionRules.Action.OPENING,l=TransitionRules.Action.CLOSING,x=TransitionRules.Action.CANCEL;
  check(t.step(true,c),n,"startup never plays");
  check(t.step(true,w),n,"waiting baseline");
  check(t.step(true,c),o,"fresh countdown opening");
  check(t.step(true,c),n,"opening not repeated");
  check(t.step(true,a),x,"new active data cancels opening");
  check(t.step(true,w),n,"unconfirmed expiry no closing");
  check(t.step(true,c),o,"next distinct window");
  t.finished();
  check(t.step(true,r),n,"confirmed scene after clip");
  check(t.step(true,a),n,"other session still active");
  check(t.step(true,r),n,"all active confirmed");
  check(t.step(true,w),l,"closing after confirmed");
  check(t.step(true,c),o,"new window replaces closing");
  check(t.step(false,w),x,"manual or emergency cancels");
  check(t.step(true,c),n,"reconnect cannot replay");
  check(t.step(true,null),x,"missing state cancels");
  check(t.step(true,w),n,"reconnect baseline");
  check(t.step(true,a),n,"never opens over active data");
  System.out.println("TOTAL "+checks+" TRANSITION PASS");
 }
}
