package br.com.kiara.online;

import java.nio.charset.StandardCharsets;

/** Existing Whisper Small family, with the 5.1/G3 bounded inference contract. */
final class NativeVoice {
    static final long MODEL_SIZE=487601967L;
    static final String MODEL_SHA256="1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b";
    private static final boolean AVAILABLE;
    static {
        boolean ok=false;
        try{if(android.os.Process.is64Bit()){System.loadLibrary("kiara_voice");ok=true;}}
        catch(UnsatisfiedLinkError|SecurityException ignored){}
        AVAILABLE=ok;
    }
    static boolean available(){return AVAILABLE;}
    static native long createSession();
    static native void loadModel(long session,String path);
    static native byte[] run(long session,float[] audio);
    static native void cancel(long session);
    static native void release(long session);
    static String decode(byte[] data){
        if(data==null||data.length>16384)throw new IllegalStateException("Transcrição indisponível");
        return new String(data,StandardCharsets.UTF_8).trim();
    }
    private NativeVoice(){}
}
