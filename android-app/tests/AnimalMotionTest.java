package br.com.kiara.online;
public final class AnimalMotionTest {
 public static void main(String[] args){
  String[] expected="stride soar nod flutter bounce nod breathe sway coil hop stride breathe peck prowl coil prowl bounce nod fan peck breathe prowl breathe stride nod".split(" ");
  java.util.Set<String> unique=new java.util.HashSet<>();
  for(int g=1;g<=25;g++){
   if(!expected[g-1].equals(AnimalMotion.profile(g)))throw new AssertionError("profile "+g);
   if(AnimalMotion.duration(g)!=2500+((g-1)%7)*230)throw new AssertionError("duration "+g);
   if(PresentationRules.animalLabelForGroup(g).isEmpty()||!unique.add(PresentationRules.animalAssetForGroup(g)))throw new AssertionError("asset "+g);
   float[] m=AnimalMotion.midpoint(g);
   if(m.length!=6||m[3]<=0||m[4]<=0)throw new AssertionError("transform "+g);
   System.out.println("PASS original catalog group "+g);
  }
  if(AnimalMotion.duration(0)!=0||AnimalMotion.duration(26)!=0||!PresentationRules.animalAssetForGroup(0).isEmpty())throw new AssertionError("invalid group");
  System.out.println("TOTAL 26 ANIMAL MOTION PASS");
 }
}
