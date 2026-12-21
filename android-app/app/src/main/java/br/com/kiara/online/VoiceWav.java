package br.com.kiara.online;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Reads the PCM16/mono/16 kHz WAV produced by the recovered 5.1 capture pipeline.
 * Deliberately rejects unknown codecs and unbounded input; no native parser for user audio.
 */
final class VoiceWav {
    static final int RATE=16000, MAX_BYTES=RATE*30*2+65536;
    private VoiceWav(){}
    private static boolean tag(byte[] b,int at,String tag){
        if(at<0||at+4>b.length)return false;
        for(int i=0;i<4;i++)if(b[at+i]!=(byte)tag.charAt(i))return false;
        return true;
    }
    static float[] read(byte[] b)throws IOException{
        if(b==null||b.length<44||b.length>MAX_BYTES||!tag(b,0,"RIFF")||!tag(b,8,"WAVE"))throw new IOException("WAV inválido");
        ByteBuffer d=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
        if(Integer.toUnsignedLong(d.getInt(4))+8L!=b.length)throw new IOException("Comprimento RIFF inválido");
        boolean format=false;int dataAt=-1,n=0;
        for(int i=12;i<b.length;){
            if(b.length-i<8)throw new IOException("Cabeçalho truncado");
            long size=Integer.toUnsignedLong(d.getInt(i+4));long end=i+8L+size, next=end+(size&1);
            if(next>b.length)throw new IOException("Bloco truncado");
            if(tag(b,i,"fmt ")){
                if(format||size<16||d.getShort(i+8)!=1||d.getShort(i+10)!=1||d.getInt(i+12)!=RATE||d.getInt(i+16)!=RATE*2||d.getShort(i+20)!=2||d.getShort(i+22)!=16)
                    throw new IOException("Use WAV PCM16 mono de 16 kHz");
                format=true;
            }else if(tag(b,i,"data")){
                if(!format||dataAt>=0||size%2!=0||size<3200||size>RATE*30*2L)throw new IOException("Duração ou dados de áudio inválidos");
                dataAt=i+8;n=(int)size/2;
            }
            i=(int)next;
        }
        if(!format||dataAt<0)throw new IOException("Áudio ausente");
        float[] out=new float[n];
        for(int i=0;i<n;i++)out[i]=d.getShort(dataAt+2*i)/32768f;
        return out;
    }
}
