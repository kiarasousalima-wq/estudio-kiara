from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/'app/src/main/java/br/com/kiara/mobile/MainActivity.java'
s=p.read_text(encoding='utf-8')
def replace(old,new):
    global s
    if s.count(old)!=1: raise RuntimeError('Patch incompatível: '+old[:90])
    s=s.replace(old,new,1)
replace('private LinearLayout body, settings;', '''private LinearLayout body, settings, mediaPanel;
    private VideoView kiaraVideo;
    private TextView mediaHint;
    private String currentClip="";
    private int videoGeneration;
    private boolean importing;
    private static final int IMPORT_WAIT=401, IMPORT_LIVE=402;
    private static final String WAIT_SHA="b8634829788c23a68c2277728bd99c7729653d9605e905ffee63aa4406a72e22";
    private static final String LIVE_SHA="052026c1474204715add85e7e1f65404102a0fac505d1e1583ff5f109f9b61e2";''')
replace('MOBILE 0.3  •  PAINEL DE CONSULTA','MOBILE 0.4  •  PERSONAGEM ORIGINAL')
replace('LinearLayout nav=new LinearLayout(this);nav.setPadding', '''Button waitMedia=button("Importar Kiara • espera");settings.addView(waitMedia);waitMedia.setOnClickListener(v->chooseClip(IMPORT_WAIT));
        Button liveMedia=button("Importar Kiara • resultados");settings.addView(liveMedia);liveMedia.setOnClickListener(v->chooseClip(IMPORT_LIVE));
        LinearLayout nav=new LinearLayout(this);nav.setPadding''')
replace('sc=new ScrollView(this);body=stack();','''mediaPanel=stack();mediaPanel.setBackground(panel(0xff391b3d,0xff24142e,0xff75406b));
        mediaHint=label("Kiara original",12,gold,true);mediaHint.setGravity(android.view.Gravity.CENTER);
        mediaPanel.addView(mediaHint);kiaraVideo=new VideoView(this);
        android.widget.FrameLayout vf=new android.widget.FrameLayout(this);
        android.widget.FrameLayout.LayoutParams vp=new android.widget.FrameLayout.LayoutParams(-1,-1,android.view.Gravity.CENTER);
        vf.addView(kiaraVideo,vp);mediaPanel.addView(vf,new LinearLayout.LayoutParams(-1,dp(140)));
        root.addView(mediaPanel);mediaPanel.setVisibility(View.GONE);
        sc=new ScrollView(this);body=stack();''')
replace('private void render(){\n        body.removeAllViews();','private void render(){\n        updateCharacter();\n        body.removeAllViews();')
replace('@Override protected void onStop(){active=false;generation++;handler.removeCallbacks(tick);super.onStop();}','@Override protected void onStop(){active=false;generation++;handler.removeCallbacks(tick);latest=null;stopCharacter();super.onStop();}')
replace('@Override protected void onDestroy(){worker.shutdownNow();super.onDestroy();}','@Override protected void onDestroy(){stopCharacter();worker.shutdownNow();super.onDestroy();}')
replace('@Override protected void onStart(){super.onStart();active=true;handler.removeCallbacks(tick);handler.post(tick);}', '@Override protected void onStart(){super.onStart();active=true;render();handler.removeCallbacks(tick);handler.post(tick);}')
idx=s.index('    private String eventName(')
s=s[:idx]+'''    private void chooseClip(int request){
        if(importing){Toast.makeText(this,"Importação em andamento",Toast.LENGTH_SHORT).show();return;}
        android.content.Intent i=new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(android.content.Intent.CATEGORY_OPENABLE);i.setType("video/mp4");
        try{startActivityForResult(i,request);}catch(android.content.ActivityNotFoundException e){Toast.makeText(this,"Seletor de arquivos indisponível",Toast.LENGTH_LONG).show();}
    }
    private java.io.File clip(boolean live){return new java.io.File(getFilesDir(),live?"kiara_resultados.mp4":"kiara_espera.mp4");}
    @Override protected void onActivityResult(int req,int result,android.content.Intent data){
        super.onActivityResult(req,result,data);
        if((req!=IMPORT_WAIT&&req!=IMPORT_LIVE)||result!=RESULT_OK||data==null||data.getData()==null||importing)return;
        final android.net.Uri uri=data.getData();final boolean live=req==IMPORT_LIVE;
        importing=true;
        worker.submit(()->{
            String msg="Vídeo original importado";
            java.io.File target=clip(live), temp=new java.io.File(getFilesDir(),target.getName()+".tmp");
            try{
                java.security.MessageDigest digest=java.security.MessageDigest.getInstance("SHA-256");
                long expected=live?533666L:1852552L,total=0;
                try(java.io.InputStream in=getContentResolver().openInputStream(uri);java.io.FileOutputStream out=new java.io.FileOutputStream(temp)){
                    if(in==null)throw new java.io.IOException();
                    byte[] buf=new byte[8192];int n;
                    while((n=in.read(buf))!=-1){total+=n;if(total>expected)throw new java.io.IOException();digest.update(buf,0,n);out.write(buf,0,n);}
                    out.getFD().sync();
                }
                StringBuilder hex=new StringBuilder();for(byte b:digest.digest())hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
                if(total!=expected||!hex.toString().equals(live?LIVE_SHA:WAIT_SHA))throw new java.io.IOException();
                android.system.Os.rename(temp.getAbsolutePath(),target.getAbsolutePath());
            }catch(Exception e){temp.delete();msg="Arquivo não corresponde ao vídeo original selecionado. Nenhuma mídia anterior foi substituída.";}
            final String feedback=msg;
            handler.post(()->{importing=false;if(isDestroyed())return;stopCharacter();updateCharacter();Toast.makeText(this,feedback,Toast.LENGTH_LONG).show();});
        });
    }
    private void stopCharacter(){
        videoGeneration++;currentClip="";
        if(kiaraVideo!=null){kiaraVideo.stopPlayback();kiaraVideo.setVisibility(View.GONE);}
        if(mediaPanel!=null)mediaPanel.setVisibility(View.GONE);
    }
    private void updateCharacter(){
        if(mediaPanel==null)return;
        JSONObject presentation=latest==null?null:latest.optJSONObject("presentation");
        String phase=str(presentation,"phase");
        if(!active||tab!=0||latest==null||latest.optBoolean("hold",false)||!("espera".equals(phase)||"resultados".equals(phase))){
            if(!currentClip.isEmpty())stopCharacter();return;
        }
        boolean live="resultados".equals(phase);
        java.io.File f=clip(live);
        if(!f.isFile()){if(!currentClip.isEmpty())stopCharacter();return;}
        String path=f.getAbsolutePath();
        if(path.equals(currentClip))return;
        stopCharacter();currentClip=path;
        final int token=++videoGeneration;
        mediaPanel.setVisibility(View.VISIBLE);kiaraVideo.setVisibility(View.VISIBLE);
        mediaHint.setText(live?"Kiara • resultados":"Kiara • aguardando");
        kiaraVideo.setOnPreparedListener(mp->{if(token!=videoGeneration||!active)return;mp.setVolume(0f,0f);mp.setLooping(true);kiaraVideo.start();});
        kiaraVideo.setOnErrorListener((mp,w,e)->{if(token==videoGeneration){kiaraVideo.setVisibility(View.GONE);mediaHint.setText("Animação indisponível • painel continua ativo");}return true;});
        try{kiaraVideo.setVideoPath(path);}catch(Exception e){kiaraVideo.setVisibility(View.GONE);mediaHint.setText("Animação indisponível • painel continua ativo");}
    }
'''+s[idx:]
p.write_text(s,encoding='utf-8')
p=root/'app/build.gradle'
s=p.read_text()
assert "applicationId 'br.com.kiara.mobile.preview'" in s and 'versionCode 3' in s
s=s.replace("applicationId 'br.com.kiara.mobile.preview'","applicationId 'br.com.kiara.mobile.character'").replace('versionCode 3','versionCode 4').replace("versionName '0.3-visual'","versionName '0.4-personagem'")
p.write_text(s)
p=root/'app/src/main/AndroidManifest.xml'
s=p.read_text().replace('Kiara Mobile 0.3','Kiara Mobile 0.4')
p.write_text(s,encoding='utf-8')
