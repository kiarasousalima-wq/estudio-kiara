package br.com.kiara.online;

import java.util.HashSet;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Optional read-only position checks. No source acquisition or audio capture.
 * Only confirmed values from two recognised independent origins may be shown.
 */
final class PositionChecks {
    private PositionChecks(){}
    private static boolean recognised(String source){return "Bicho Certo".equals(source)||"Bicho Loterias".equals(source);}
    static JSONObject latest(JSONObject payload,String game,long now){
        if(payload==null||!("rio".equals(game)||"look".equals(game)))return null;
        long checked=PresentationRules.timestamp(payload.optString("checked_at",""));
        if(!NoticeRules.fresh(now,checked))return null;
        JSONArray records=payload.optJSONArray("position_checks");
        if(records==null||records.length()>30)return null;
        JSONObject best=null;long bestTime=-1L;Set<Long> seen=new HashSet<>();
        for(int i=0;i<records.length();i++){
            JSONObject row=records.optJSONObject(i);
            if(row==null||!game.equals(row.optString("game")))continue;
            long draw=PresentationRules.timestamp(row.optString("draw_at",""));
            if(!SnapshotRules.historicalDraw(now,draw,checked)||now-draw>=90*60000L)continue;
            if(!seen.add(draw))return null;
            try{
                JSONObject display=validate(row,game);
                if(draw>bestTime){best=display;bestTime=draw;}
            }catch(Exception ignored){}
        }
        return best;
    }
    private static JSONObject validate(JSONObject row,String game)throws Exception{
        String state=row.getString("position_state");
        if(!"partial".equals(state)&&!"complete".equals(state)&&!"conflict".equals(state))throw new IllegalArgumentException("state");
        JSONArray positions=row.getJSONArray("positions");
        if(positions.length()!=7)throw new IllegalArgumentException("positions");
        JSONArray values=new JSONArray(),states=new JSONArray(),sources=new JSONArray();
        Set<String> origins=new HashSet<>();int count=0;boolean sawConflict=false;
        for(int i=0;i<7;i++){
            JSONObject p=positions.getJSONObject(i);
            if(p.getInt("position")!=i+1)throw new IllegalArgumentException("position");
            String status=p.getString("status");JSONArray from=p.getJSONArray("sources");
            if("confirmed".equals(status)){
                if("conflict".equals(state)||from.length()!=2)throw new IllegalArgumentException("confirmation");
                Object raw=p.get("value");
                if(!(raw instanceof String)||!SnapshotRules.validPrize(game,i,(String)raw))throw new IllegalArgumentException("format");
                Set<String> distinct=new HashSet<>();
                for(int j=0;j<from.length();j++){String name=from.getString(j);if(!recognised(name)||!distinct.add(name))throw new IllegalArgumentException("origin");}
                origins.addAll(distinct);values.put(raw);count++;
            }else{
                if(!"pending".equals(status)&&!"conflict".equals(status)&&!"withheld".equals(status))throw new IllegalArgumentException("state");
                if(!p.has("value")||!p.isNull("value")||from.length()!=0)throw new IllegalArgumentException("unverified value");
                if(("conflict".equals(status)||"withheld".equals(status))&&!"conflict".equals(state))throw new IllegalArgumentException("conflict state");
                sawConflict|="conflict".equals(status);values.put(JSONObject.NULL);
            }
            states.put(status);
        }
        if(count!=row.getInt("confirmed_count")||("complete".equals(state)!=(count==7))||("conflict".equals(state)&&!sawConflict))throw new IllegalArgumentException("count");
        for(String origin:new java.util.TreeSet<>(origins))sources.put(origin);
        return new JSONObject().put("game",game).put("label",row.getString("label")).put("date",row.getString("date"))
            .put("draw_at",row.getString("draw_at")).put("position_check",true).put("position_state",state)
            .put("position_statuses",states).put("confirmed_count",count).put("prizes",values).put("sources",sources)
            .put("status","conflict".equals(state)?"Fontes em conflito · quadro bloqueado":"complete".equals(state)?"Sete posições conferidas entre fontes":"Conferência por posição · parcial");
    }
}
