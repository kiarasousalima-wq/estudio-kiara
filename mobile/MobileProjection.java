package br.com.kiara.mobile;

import org.json.*;
import java.util.Locale;

/** Validate only the explicitly projected mobile fields, no command support. */
final class MobileProjection {
    static String text(JSONObject e,String key){Object v=e.opt(key);return v instanceof String?(String)v:"";}
    static boolean date(String value){return value.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[+-][0-9]{2}:[0-9]{2}");}
    static boolean prize(String game,int position,Object value){
        if(!(value instanceof String))return false;
        return ((String)value).matches(game.equals("federal")?"[0-9]{6}":position==7?"[0-9]{3,4}":"[0-9]{4}");
    }
    static JSONObject event(JSONObject e,boolean show,boolean historical,boolean nextOnly)throws JSONException{
        if(e==null)return null;
        String game=text(e,"game"),label=text(e,"label"),draw=text(e,"draw_at");
        if(!game.matches("rio|look|federal")||label.isEmpty()||label.length()>80||!date(draw))return null;
        for(int i=0;i<label.length();i++)if(Character.isISOControl(label.charAt(i)))return null;
        int count=game.equals("federal")?5:7;
        String mode=nextOnly?"aguardando":text(e,"display");
        if(!mode.matches("resultado|provisorio|conflito|cancelado|aguardando|atrasado|publicacao_desligada"))return null;
        if(historical&&(!show||!mode.equals("resultado")))return null;
        if(!show&&(mode.equals("resultado")||mode.equals("provisorio")))mode="publicacao_desligada";
        JSONObject out=new JSONObject().put("game",game).put("label",label).put("draw_at",draw).put("display",mode);
        if(!nextOnly&&show&&mode.equals("resultado")){
            JSONObject verification=e.optJSONObject("verification");
            JSONArray a=verification==null?null:verification.optJSONArray("prizes");
            boolean valid=a!=null&&a.length()>=5&&a.length()<=count;
            if(valid)for(int i=0;i<a.length();i++)if(!prize(game,i+1,a.opt(i))){valid=false;break;}
            if(!valid){if(historical)return null;out.put("display","conflito");}
            else{JSONArray copy=new JSONArray();for(int i=0;i<a.length();i++)copy.put(a.getString(i));out.put("verification",new JSONObject().put("prizes",copy));}
        }else if(!nextOnly&&show&&mode.equals("provisorio")){
            JSONArray a=e.optJSONArray("provisional"),copy=new JSONArray();
            if(a!=null)for(int i=0;i<Math.min(count,a.length());i++){
                JSONObject p=a.optJSONObject(i);Object value=p==null?null:p.opt("value");
                copy.put(prize(game,i+1,value)?new JSONObject().put("value",value):JSONObject.NULL);
            }
            out.put("provisional",copy);
        }
        return out;
    }
}
