package br.com.kiara.online;

import android.app.Activity;
import android.app.Instrumentation;
import android.os.Bundle;
import org.json.JSONArray;
import org.json.JSONObject;

/** Test APK only: actual Android JSON implementation, no external input or publication. */
public final class ContractInstrumentation extends Instrumentation {
    private static final String DRAW="2026-12-02T11:20:00-03:00", CHECKED="2026-12-02T11:25:00-03:00";
    private static final long NOW=PresentationRules.timestamp(CHECKED);
    private int count;
    @Override public void onCreate(Bundle args){super.onCreate(args);start();}
    private void check(boolean condition,String name){
        if(!condition)throw new AssertionError(name);
        count++;
    }
    private JSONObject record(String state,int confirmed)throws Exception{
        JSONArray positions=new JSONArray();
        for(int i=0;i<7;i++){
            boolean yes=i<confirmed;
            JSONArray sources=yes?new JSONArray().put("Bicho Certo").put("Bicho Loterias"):new JSONArray();
            positions.put(new JSONObject().put("position",i+1)
                .put("status",yes?"confirmed":"conflict".equals(state)?(i==0?"conflict":"withheld"):"pending")
                .put("value",yes?(i==6?"062":"0123"):JSONObject.NULL).put("sources",sources));
        }
        return new JSONObject().put("game","rio").put("draw_at",DRAW).put("date","02/12/2026 11:20")
            .put("label","Ensaio sintético interno").put("position_state",state).put("confirmed_count",confirmed).put("positions",positions);
    }
    private JSONObject payload(JSONObject... records)throws Exception{
        JSONArray rows=new JSONArray();for(JSONObject row:records)rows.put(row);
        return new JSONObject().put("checked_at",CHECKED).put("position_checks",rows);
    }
    private JSONObject read(JSONObject row)throws Exception{return PositionChecks.latest(payload(row),"rio",NOW);}
    private JSONObject historical(int positions)throws Exception{
        JSONArray prizes=new JSONArray();for(int i=0;i<positions;i++)prizes.put(i==6?"062":"0123");
        return new JSONObject().put("game","rio").put("draw_at",DRAW).put("prizes",prizes)
            .put("status","Conferência de ensaio").put("sources",new JSONArray().put("Origem A").put("Origem B"));
    }
    private String snapshot(long checked,JSONObject... records)throws Exception{
        JSONArray rows=new JSONArray();for(JSONObject row:records)rows.put(row);
        return new JSONObject().put("schema",1).put("checked",checked).put("history",rows).toString();
    }
    private boolean rejected(String json){try{HistorySnapshot.parse(json,NOW);return false;}catch(Exception e){return true;}}
    @Override public void onStart(){
        Bundle out=new Bundle();
        try{
            JSONObject partial=read(record("partial",1));
            check(partial!=null,"valid single confirmed position");
            check("0123".equals(partial.getJSONArray("prizes").getString(0)),"zero preserved");
            check(partial.getJSONArray("prizes").isNull(1),"pending stays empty");
            JSONObject conflict=read(record("conflict",0));
            check(conflict!=null&&conflict.getJSONArray("prizes").isNull(0),"conflict has no value");
            JSONObject complete=read(record("complete",7));
            check(complete!=null&&"062".equals(complete.getJSONArray("prizes").getString(6)),"seventh position preserved");
            JSONObject duplicate=record("partial",1);
            duplicate.getJSONArray("positions").getJSONObject(0).put("sources",new JSONArray().put("Bicho Certo").put("Bicho Certo"));
            check(read(duplicate)==null,"duplicate source denied");
            JSONObject unknown=record("partial",1);
            unknown.getJSONArray("positions").getJSONObject(0).put("sources",new JSONArray().put("Bicho Certo").put("Unknown"));
            check(read(unknown)==null,"unknown source denied");
            JSONObject unverified=record("partial",0);
            unverified.getJSONArray("positions").getJSONObject(0).put("value","0123");
            check(read(unverified)==null,"pending value denied");
            JSONObject wrong=record("partial",1);wrong.put("confirmed_count",2);
            check(read(wrong)==null,"wrong count denied");
            JSONObject future=record("partial",1);future.put("draw_at","2026-12-02T11:26:00-03:00");
            check(read(future)==null,"future event denied");
            check(PositionChecks.latest(payload(record("partial",1)),"rio",NOW+NoticeRules.FRESH+1)==null,"stale checks denied");
            check(PositionChecks.latest(payload(record("partial",1),record("partial",1)),"rio",NOW)==null,"duplicate event denied");
            check(PositionChecks.latest(new JSONObject().put("checked_at",CHECKED),"rio",NOW)==null,"older server supported");
            check(HistorySnapshot.parse(snapshot(NOW,historical(5)),NOW).rows.length()==1,"five-position published prefix");
            check(HistorySnapshot.parse(snapshot(NOW,historical(6)),NOW).rows.length()==1,"six-position published prefix");
            check(HistorySnapshot.parse(snapshot(NOW,historical(7)),NOW).rows.length()==1,"seven-position published prefix");
            check(rejected(snapshot(NOW,historical(4))),"unpublished partial denied from copy");
            check(rejected(snapshot(NOW,historical(7),historical(7))),"duplicate archive denied");
            check(rejected(snapshot(NOW-SnapshotRules.MAX_AGE-1,historical(7))),"expired archive denied");
            check(rejected(snapshot(NOW+1,historical(7))),"future copy denied");
            JSONObject withdrawn=historical(7).put("withdrawn",true);
            check(rejected(snapshot(NOW,withdrawn)),"withdrawn archive denied");
            // Real preferences, isolated instrumentation installation. No feed requests.
            HistorySnapshot copy=new HistorySnapshot(getTargetContext());
            copy.clear();
            JSONObject validHistory=new JSONObject().put("checked_at",CHECKED).put("history",new JSONArray().put(historical(7)));
            copy.replace(validHistory,NOW);
            check(copy.read(NOW)!=null&&copy.read(NOW).rows.length()==1,"known good copy saved");
            for(String status:new String[]{"consultando","coleta indisponível","coleta desatualizada"}){
                JSONObject unavailable=new JSONObject().put("checked_at",JSONObject.NULL).put("feed_status",status).put("live",new JSONArray()).put("history",new JSONArray());
                check(HistorySnapshot.temporaryOutage(unavailable),"known temporary outage "+status);
                copy.replace(unavailable,NOW);
                check(copy.read(NOW)!=null&&copy.read(NOW).rows.length()==1,"copy retained during "+status);
                check(HistorySnapshot.currentHistory(unavailable,NOW)==null,"outage not current history");
            }
            JSONObject genuineEmpty=new JSONObject().put("checked_at",CHECKED).put("history",new JSONArray()).put("live",new JSONArray()).put("feed_status","sem resultados verificados");
            copy.replace(genuineEmpty,NOW);
            check(copy.read(NOW)!=null&&copy.read(NOW).rows.length()==0,"fresh empty response replaces old copy");
            copy.replace(validHistory,NOW);
            JSONObject contradictory=new JSONObject().put("checked_at",JSONObject.NULL).put("feed_status","coleta indisponível").put("live",new JSONArray()).put("history",new JSONArray()).put("withdrawals",new JSONArray().put(new JSONArray().put("rio").put(DRAW)));
            check(!HistorySnapshot.temporaryOutage(contradictory),"withdrawal never treated as harmless outage");
            copy.replace(contradictory,NOW);
            check(copy.read(NOW)==null,"contradictory payload clears copy");
            copy.replace(validHistory,NOW);
            check(copy.read(NOW+SnapshotRules.MAX_AGE+1)==null,"retention still bounded");
            copy.clear();
            // Recovered PC 5.1 history withdrawal gate, shared by all Android feed consumers.
            JSONObject oldResult=historical(7);
            JSONObject canceled=historical(7).put("draw_at","2026-12-02T09:20:00-03:00").put("canceled_at",CHECKED);
            JSONObject retired=historical(7).put("draw_at","2026-12-02T08:20:00-03:00").put("publication",new JSONObject().put("action","retirado"));
            JSONObject validOther=historical(7).put("game","look");
            JSONObject conflictMark=record("conflict",0);
            JSONObject combined=new JSONObject().put("checked_at",CHECKED)
                .put("live",new JSONArray().put(oldResult).put(validOther))
                .put("history",new JSONArray().put(oldResult).put(canceled).put(retired).put(validOther))
                .put("position_checks",new JSONArray().put(record("partial",1)).put(conflictMark))
                .put("withdrawals",new JSONArray().put(new JSONArray().put("rio").put("2026-12-02T14:20:00Z")));
            OnlineClient.enforceWithdrawals(combined);
            check(combined.getJSONArray("live").length()==1,"withdrawn result cannot return live");
            check("look".equals(combined.getJSONArray("live").getJSONObject(0).getString("game")),"other modality unaffected");
            check(combined.getJSONArray("history").length()==1,"withdrawn and canceled history excluded");
            check(combined.getJSONArray("position_checks").length()==1,"contradictory partial removed");
            JSONObject cleanConflict=PositionChecks.latest(combined,"rio",NOW);
            check(cleanConflict!=null&&cleanConflict.getJSONArray("prizes").isNull(0),"conflict marker remains empty");
            JSONObject malformed=new JSONObject().put("withdrawals",new JSONArray().put(new JSONArray().put("rio")));
            boolean badWithdrawal=false;
            try{OnlineClient.enforceWithdrawals(malformed);}catch(Exception e){badWithdrawal=true;}
            check(badWithdrawal,"malformed withdrawal does not silently pass");
            // The actual upstream-linked shared library must load on the x86_64 emulator.
            check(android.os.Process.is64Bit()&&NativeVoice.available(),"native library available");
            long voiceSession=NativeVoice.createSession();
            check(voiceSession>0,"native session allocated");
            try{
                boolean doubleSessionRejected=false;
                try{NativeVoice.createSession();}catch(IllegalStateException e){doubleSessionRejected=true;}
                check(doubleSessionRejected,"second session rejected");
                boolean noModelRejected=false;
                try{NativeVoice.run(voiceSession,new float[1600]);}catch(IllegalStateException e){noModelRejected=true;}
                check(noModelRejected,"inference without model rejected");
                NativeVoice.cancel(voiceSession);
                boolean canceledRejected=false;
                try{NativeVoice.loadModel(voiceSession,"/nonexistent-model.bin");}catch(IllegalStateException e){canceledRejected=true;}
                check(canceledRejected,"canceled session cannot load model");
            }finally{NativeVoice.release(voiceSession);}
            long nextVoice=NativeVoice.createSession();
            check(nextVoice>0&&nextVoice!=voiceSession,"session released and reusable");
            NativeVoice.release(nextVoice);
            out.putString("stream","KIARA_CONTRACTS_PASS "+count+"\n");
            finish(Activity.RESULT_OK,out);
        }catch(Throwable e){
            out.putString("stream","KIARA_CONTRACTS_FAIL "+e.toString()+"\n");
            finish(Activity.RESULT_CANCELED,out);
        }
    }
}
