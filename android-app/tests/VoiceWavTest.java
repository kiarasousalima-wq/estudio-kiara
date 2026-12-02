package br.com.kiara.online;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

public final class VoiceWavTest {
    private static int count;
    static byte[] wav(int samples){
        ByteBuffer b=ByteBuffer.allocate(44+samples*2).order(ByteOrder.LITTLE_ENDIAN);
        b.put("RIFF".getBytes(StandardCharsets.US_ASCII)).putInt(36+samples*2);
        b.put("WAVEfmt ".getBytes(StandardCharsets.US_ASCII)).putInt(16);
        b.putShort((short)1).putShort((short)1).putInt(16000).putInt(32000).putShort((short)2).putShort((short)16);
        b.put("data".getBytes(StandardCharsets.US_ASCII)).putInt(samples*2);
        for(int i=0;i<samples;i++)b.putShort((short)(i==0?-32768:i==1?32767:0));
        return b.array();
    }
    static void check(boolean ok,String label){
        if(!ok)throw new AssertionError(label);count++;System.out.println("PASS "+label);
    }
    static boolean rejected(byte[] b){try{VoiceWav.read(b);return false;}catch(java.io.IOException e){return true;}}
    static byte[] intAt(byte[] a,int i,int x){ByteBuffer.wrap(a).order(ByteOrder.LITTLE_ENDIAN).putInt(i,x);return a;}
    public static void main(String[] args)throws Exception{
        float[] p=VoiceWav.read(wav(96000));
        check(p.length==96000&&p[0]==-1f&&p[1]==32767/32768f,"six-second original PCM contract");
        check(VoiceWav.read(wav(480000)).length==480000,"30-second limit");
        check(rejected(wav(480001)),"over-duration");
        check(rejected(wav(1599)),"truncated duration");
        check(rejected(intAt(wav(96000),24,48000)),"wrong sample rate");
        check(rejected(intAt(wav(96000),40,-1)),"overflow chunk");
        check(rejected(java.util.Arrays.copyOf(wav(96000),100)),"truncated RIFF");
        byte[] stereo=wav(96000);ByteBuffer.wrap(stereo).order(ByteOrder.LITTLE_ENDIAN).putShort(22,(short)2);
        check(rejected(stereo),"stereo not original PCM contract");
        byte[] bad=wav(96000);bad[0]='R';bad[1]='X';check(rejected(bad),"invalid magic");
        check(rejected(intAt(wav(96000),4,1)),"invalid RIFF size");
        System.out.println("TOTAL "+count+" VOICE WAV PASS");
    }
}
