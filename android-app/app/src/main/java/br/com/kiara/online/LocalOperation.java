package br.com.kiara.online;

/** Local equivalent of the PC output gate and supervised safe scene.
 * The read-only server/history is never modified by this gate.
 */
final class LocalOperation {
    enum Output { REAL, TEST, EMERGENCY, OFFLINE }
    private LocalOperation(){}
    static Output output(boolean paused,boolean test,boolean connected) {
        if(paused)return Output.EMERGENCY;
        if(test)return Output.TEST;
        return connected?Output.REAL:Output.OFFLINE;
    }
    static boolean showVerified(boolean paused,boolean test,boolean connected){
        return output(paused,test,connected)==Output.REAL;
    }
    static boolean automaticAudio(boolean paused,boolean test,boolean connected){
        return showVerified(paused,test,connected);
    }
}
