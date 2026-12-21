package br.com.kiara.online;

import android.content.Context;
import android.content.SharedPreferences;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Atomic replacement of one historical snapshot, never merged into current results.
 * No new source requests. A fresh validated response, including an empty history,
 * supersedes a saved copy. An explicit temporary collection outage is not a withdrawal.
 */
final class HistorySnapshot {
    private static final String KEY="history_snapshot_v1";
    private final SharedPreferences prefs;
    HistorySnapshot(Context c){prefs=c.getSharedPreferences("kiara_history_copy",Context.MODE_PRIVATE);}
    static final class Copy {
        final long checked;
        final JSONArray rows;
        Copy(long checked,JSONArray rows){this.checked=checked;this.rows=rows;}
    }
    static Copy parse(String encoded,long now) throws Exception {
        if(encoded==null||encoded.getBytes(StandardCharsets.UTF_8).length>SnapshotRules.MAX_BYTES)throw new IllegalArgumentException("size");
        JSONObject root=new JSONObject(encoded);
        if(root.getInt("schema")!=1)throw new IllegalArgumentException("schema");
        long checked=root.getLong("checked");
        if(!SnapshotRules.validAge(now,checked))throw new IllegalArgumentException("age");
        JSONArray rows=root.getJSONArray("history");
        validate(rows,now,checked);
        return new Copy(checked,rows);
    }
    static void validate(JSONArray rows,long now,long checked)throws Exception{
        if(rows.length()>SnapshotRules.MAX_ROWS)throw new IllegalArgumentException("count");
        Set<String> keys=new HashSet<>();
        for(int i=0;i<rows.length();i++){
            JSONObject row=rows.getJSONObject(i);
            String game=row.getString("game");
            long draw=PresentationRules.timestamp(row.getString("draw_at"));
            if(!SnapshotRules.validGame(game)||!SnapshotRules.historicalDraw(now,draw,checked)||!keys.add(game+"|"+draw))
                throw new IllegalArgumentException("identity");
            JSONArray prizes=row.getJSONArray("prizes");
            if(!SnapshotRules.validPublishedCount(game,prizes.length()))throw new IllegalArgumentException("positions");
            for(int p=0;p<prizes.length();p++){
                Object value=prizes.get(p);
                if(!(value instanceof String)||!SnapshotRules.validPrize(game,p,(String)value))throw new IllegalArgumentException("prize");
            }
            JSONArray sources=row.getJSONArray("sources");
            if(sources.length()==0||sources.length()>10)throw new IllegalArgumentException("sources");
            for(int j=0;j<sources.length();j++)if(!(sources.get(j) instanceof String)||sources.getString(j).trim().isEmpty())throw new IllegalArgumentException("source");
            String status=row.getString("status");
            if(status.trim().isEmpty()||row.optBoolean("withdrawn",false))throw new IllegalArgumentException("status");
        }
    }
    static boolean temporaryOutage(JSONObject payload){
        if(payload==null||!payload.has("checked_at")||!payload.isNull("checked_at"))return false;
        String status=payload.optString("feed_status","");
        JSONArray history=payload.optJSONArray("history"),live=payload.optJSONArray("live");
        JSONArray withdrawals=payload.optJSONArray("withdrawals");
        return ("consultando".equals(status)||"coleta indisponível".equals(status)||"coleta desatualizada".equals(status))
            &&history!=null&&history.length()==0&&live!=null&&live.length()==0
            &&(!payload.has("withdrawals")||(withdrawals!=null&&withdrawals.length()==0));
    }
    static JSONArray currentHistory(JSONObject payload,long now){
        if(payload==null)return null;
        try{
            long checked=PresentationRules.timestamp(payload.optString("checked_at",""));
            if(!SnapshotRules.validAge(now,checked))return null;
            JSONArray history=payload.getJSONArray("history");
            validate(history,now,checked);
            return history;
        }catch(Exception e){return null;}
    }
    void replace(JSONObject payload,long now){
        if(temporaryOutage(payload)){read(now);return;}
        try{
            long checked=PresentationRules.timestamp(payload.optString("checked_at",""));
            JSONArray history=currentHistory(payload,now);
            if(history==null)throw new IllegalArgumentException("unavailable");
            String value=new JSONObject().put("schema",1).put("checked",checked).put("history",history).toString();
            parse(value,now);
            if(!value.equals(prefs.getString(KEY,null)))prefs.edit().putString(KEY,value).apply();
        }catch(Exception e){clear();}
    }
    Copy read(long now){
        try{return parse(prefs.getString(KEY,null),now);}
        catch(Exception e){clear();return null;}
    }
    void clear(){if(prefs.contains(KEY))prefs.edit().remove(KEY).apply();}
}
