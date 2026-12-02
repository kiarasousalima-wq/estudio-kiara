package br.com.kiara.online;

/** Native adaptation of the PC transitions.js rule set.
 * Decorative only: no publication, data mutation or external scene control.
 */
final class TransitionRules {
    enum Action { NONE, OPENING, CLOSING, CANCEL }
    enum Scene { WAITING, COUNTDOWN, ACTIVE, CONFIRMED }
    static final long TIMEOUT_MS=6500;
    private Scene previous;
    private Action active=Action.NONE;
    Action step(boolean enabled,Scene scene){
        if(!enabled||scene==null){previous=null;active=Action.NONE;return Action.CANCEL;}
        Scene before=previous;previous=scene;
        if(before==Scene.WAITING&&scene==Scene.COUNTDOWN){
            active=Action.OPENING;return active;
        }
        if(before==Scene.CONFIRMED&&scene==Scene.WAITING){
            active=Action.CLOSING;return active;
        }
        if((active==Action.OPENING&&scene!=Scene.COUNTDOWN)||(active==Action.CLOSING&&scene!=Scene.WAITING)){
            active=Action.NONE;return Action.CANCEL;
        }
        return Action.NONE;
    }
    void finished(){active=Action.NONE;}
}
