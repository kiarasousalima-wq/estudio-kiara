from pathlib import Path
import sys

root=Path(sys.argv[1])
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if s.count(old)!=1:
        raise RuntimeError('Patch incompatível: '+old[:100])
    s=s.replace(old,new,1)

replace('private LinearLayout body;', 'private LinearLayout body, settings;\n    private Button settingsButton;\n    private ScrollView sc;')
replace('private final int gold=Color.rgb(244,200,108), white=Color.rgb(255,241,251), muted=Color.rgb(205,175,209);',
'private final int gold=Color.rgb(255,211,119), white=Color.rgb(255,244,251), muted=Color.rgb(220,185,213), pink=Color.rgb(238,104,177);')
replace('private Button button(String s){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(gold);return b;}',
'''private GradientDrawable panel(int a,int b,int edge){GradientDrawable bg=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{a,b});bg.setCornerRadius(dp(14));bg.setStroke(dp(1),edge);return bg;}
    private Button button(String s){Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextColor(white);b.setTextSize(13);b.setMinHeight(dp(48));b.setBackground(panel(0xff8a245e,0xff50163f,0xffb74b84));return b;}
    private LinearLayout newCard(String title){LinearLayout c=stack();c.setBackground(panel(0xff391b3d,0xff24142e,0xff75406b));c.setPadding(dp(16),dp(12),dp(16),dp(12));LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,0,0,dp(12));body.addView(c,p);c.addView(label(title,17,gold,true));return c;}
    private String friendly(String mode){switch(mode){case "espera":return "Aguardando extração";case "resultados":return "Extração em andamento";case "emergencia":return "Modo de emergência";case "resultado":return "Confirmado";case "provisorio":return "Provisório";case "publicacao_desligada":return "Publicação desligada";case "conflito":return "Em conferência";case "cancelado":return "Cancelado";case "atrasado":return "Atrasado";case "aguardando":return "Aguardando";default:return mode.replace('_',' ');}}
    private long timestamp(String s){try{java.text.SimpleDateFormat f=new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ssXXX",java.util.Locale.ROOT);f.setLenient(false);java.util.Date d=f.parse(s);return d==null?0:d.getTime();}catch(Exception e){return 0;}}
    private String date(String s){return s.length()>=16?s.substring(8,10)+"/"+s.substring(5,7)+"/"+s.substring(0,4)+" • "+s.substring(11,16):s;}
    private String countdown(JSONObject e){long a=timestamp(str(e,"draw_at")),b=timestamp(str(latest,"now"));if(a==0||b==0)return "Horário não disponível";long n=(a-b)/1000;if(n<=0)return "Horário previsto alcançado";return String.format(java.util.Locale.ROOT,"%02d:%02d:%02d",n/3600,n/60%60,n%60);}
    private String animal(JSONObject e,String value){String g=str(e,"game");if(!("rio".equals(g)||"look".equals(g)||"federal".equals(g))||!value.matches("[0-9]{4}"))return "";int d=Integer.parseInt(value.substring(2));int group=d==0?25:(d+3)/4;String[] names={"Avestruz","Águia","Burro","Borboleta","Cachorro","Cabra","Carneiro","Camelo","Cobra","Coelho","Cavalo","Elefante","Galo","Gato","Jacaré","Leão","Macaco","Porco","Pavão","Peru","Touro","Tigre","Urso","Veado","Vaca"};return names[group-1]+" • Grupo "+group;}
''')
start=s.index('    private void card(')
end=s.index('    static String validate',start)
s=s[:start]+'''    private void card(String title,String detail){LinearLayout c=newCard(title);if(!detail.isEmpty())c.addView(label(detail,15,white,false));}
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        endpoint=getPreferences(0).getString("endpoint",endpoint);
        LinearLayout root=stack();root.setPadding(dp(16),dp(12),dp(16),dp(8));root.setBackground(panel(0xff221021,0xff160e22,0xff221021));setContentView(root);
        root.addView(label("ESTÚDIO KIARA",27,gold,true));
        root.addView(label("MOBILE 0.3  •  PAINEL DE CONSULTA",11,pink,true));
        status=label("Aguardando conexão",14,muted,true);root.addView(status);
        settingsButton=button("Configurar conexão");root.addView(settingsButton);
        settings=stack();root.addView(settings);settings.setVisibility(getPreferences(0).contains("endpoint")?View.GONE:View.VISIBLE);
        settingsButton.setOnClickListener(v->settings.setVisibility(settings.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));
        address=new EditText(this);address.setSingleLine(true);address.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_VARIATION_URI);address.setTextColor(white);address.setText(endpoint);address.setHint("Endereço HTTPS do servidor");settings.addView(address);
        Button connect=button("Salvar e conectar");settings.addView(connect);
        connect.setOnClickListener(v->{try{endpoint=validate(address.getText().toString());getPreferences(0).edit().putString("endpoint",endpoint).apply();generation++;latest=null;lastOk=0;render();status.setText("Conectando…");settings.setVisibility(View.GONE);refresh();}catch(Exception e){status.setText("Endereço inválido: use HTTPS ou USB local.");}});
        LinearLayout nav=new LinearLayout(this);nav.setPadding(0,dp(10),0,dp(10));
        String[] tabs={"Ao vivo","Histórico","Sistema"};
        for(int i=0;i<tabs.length;i++){final int j=i;Button a=button(tabs[i]);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);lp.setMargins(dp(2),0,dp(2),0);nav.addView(a,lp);a.setOnClickListener(v->{tab=j;sc.scrollTo(0,0);render();});}root.addView(nav);
        sc=new ScrollView(this);body=stack();sc.addView(body);root.addView(sc,new LinearLayout.LayoutParams(-1,0,1));render();
    }
'''+s[end:]
replace('JSONObject data=null;try{data=getState(base);}catch(Exception ignored){}final JSONObject result=data;',
'''JSONObject data=null;String problem="";try{data=getState(base);}catch(javax.net.ssl.SSLException e){problem="Certificado HTTPS inválido ou indisponível";}catch(java.net.UnknownHostException e){problem="Endereço não encontrado: verifique Tailscale";}catch(java.net.SocketTimeoutException e){problem="Servidor não respondeu a tempo";}catch(Exception e){problem=e.getMessage()!=null&&e.getMessage().matches("HTTP (403|503|404)")?e.getMessage():"Verifique a ponte e o Tailscale";}final String error=problem;final JSONObject result=data;''')
replace('status.setText(lastOk==0?"Sem conexão  •  nenhum dado recebido":"Desconectado  •  dados anteriores, não atualizados");render();',
'latest=null;status.setText("Desconectado • "+error);render();')
replace('if(c.getResponseCode()!=200)throw new IOException();','int code=c.getResponseCode();if(code!=200)throw new IOException("HTTP "+code);')
start=s.index('    private String eventName(')
s=s[:start]+'''    private String eventName(JSONObject e){return str(e,"game").toUpperCase(java.util.Locale.ROOT)+" • "+str(e,"label");}
    private void event(JSONObject e,boolean historical){
        String mode=historical?"resultado":str(e,"display");
        LinearLayout c=newCard(eventName(e));
        c.addView(label(date(str(e,"draw_at"))+" • "+friendly(mode),13,muted,true));
        JSONObject v=e.optJSONObject("verification");JSONArray confirmed=v==null?null:v.optJSONArray("prizes"),provisional=e.optJSONArray("provisional");
        int n=Math.min(20,Math.max(confirmed==null?0:confirmed.length(),provisional==null?0:provisional.length()));
        boolean found=false;
        if(mode.equals("resultado")||mode.equals("provisorio")){
            for(int i=0;i<n;i++){
                String val=mode.equals("resultado")?prize(confirmed,i):"";String type="Confirmado";
                if(val.isEmpty()&&mode.equals("provisorio")&&provisional!=null){String x=str(provisional.optJSONObject(i),"value");if(x.matches("[0-9]{3,6}")){val=x;type="Provisório";}}
                if(val.isEmpty())continue;found=true;
                LinearLayout row=new LinearLayout(this);row.setGravity(android.view.Gravity.CENTER_VERTICAL);row.setPadding(dp(9),dp(8),dp(9),dp(8));row.setBackground(panel(0xff55213f,0xff361b37,0xff84506b));
                LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(-1,-2);rp.setMargins(0,dp(6),0,0);c.addView(row,rp);
                row.addView(label((i+1)+"º",18,gold,true),new LinearLayout.LayoutParams(dp(40),-2));
                LinearLayout valueBox=stack();row.addView(valueBox,new LinearLayout.LayoutParams(0,-2,1));
                valueBox.addView(label(val,32,gold,true));String name=animal(e,val);if(!name.isEmpty())valueBox.addView(label(name,14,white,true));
                row.addView(label(type,12,muted,true));
            }
        }
        if(!found)c.addView(label("Nenhum prêmio disponível neste estado.",14,muted,false));
    }
    private void render(){
        body.removeAllViews();
        if(latest==null){card("Conexão indisponível","Verifique o Estúdio Kiara, a ponte e o Tailscale. Nenhum dado antigo ou de demonstração será mostrado.");return;}
        JSONObject p=latest.optJSONObject("presentation");
        if(tab==0){
            card("Situação da transmissão",friendly(str(p,"phase"))+"\\nServidor • "+date(str(latest,"now")));
            if(latest.optBoolean("hold",false)){card("Modo de emergência","Apuração pública em espera.");return;}
            JSONObject next=p.optJSONObject("next");
            if(next!=null){LinearLayout c=newCard("PRÓXIMA EXTRAÇÃO");c.addView(label(eventName(next),21,white,true));c.addView(label(countdown(next),37,gold,true));c.addView(label(date(str(next,"draw_at")),14,muted,false));}
            else card("Próxima extração","Sem horário informado pelo servidor.");
            JSONArray a=p.optJSONArray("events");if(a!=null)for(int i=0;i<a.length();i++){JSONObject e=a.optJSONObject(i);if(e!=null)event(e,false);}
        }else if(tab==1){
            JSONArray a=latest.optJSONArray("historical_results");if(a==null||a.length()==0)card("Histórico","Nenhum resultado confirmado informado.");else for(int i=0;i<Math.min(a.length(),60);i++){JSONObject e=a.optJSONObject(i);if(e!=null)event(e,true);}
        }else{
            card("Servidor","Estúdio Kiara "+str(latest,"version")+"\\n"+date(str(latest,"now")));
            for(String key:new String[]{"coordinator","backup","obs_sync","sources"}){Object v=latest.opt(key);String line=v instanceof JSONObject?str((JSONObject)v,"status"):"";if(key.equals("sources")&&v instanceof JSONArray)line=((JSONArray)v).length()+" fontes informadas";card(key.equals("coordinator")?"Coordenação":key.equals("backup")?"Backup":key.equals("obs_sync")?"Sincronização OBS":"Fontes",line.isEmpty()?"Estado não informado":line);}
        }
    }
}
'''
p.write_text(s,encoding='utf-8')
p=root/'app/build.gradle'
s=p.read_text().replace("applicationId 'br.com.kiara.mobile'","applicationId 'br.com.kiara.mobile.preview'").replace('versionCode 2','versionCode 3').replace("versionName '0.2-ensaio'","versionName '0.3-visual'")
p.write_text(s)
p=root/'app/src/main/AndroidManifest.xml'
s=p.read_text().replace('android:label="Estúdio Kiara"','android:label="Kiara Mobile 0.3"').replace('android:name=".MainActivity"','android:name="br.com.kiara.mobile.MainActivity"')
p.write_text(s,encoding='utf-8')
