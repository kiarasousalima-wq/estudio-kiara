// Thin JNI adapter for upstream whisper.cpp v1.7.6 (MIT).
// No recording, publication, portal access or network requests in this layer.
#include <jni.h>
#include <whisper.h>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
struct Session {
    std::atomic<bool> canceled{false};
    std::mutex operation;
    whisper_context *context = nullptr;
    ~Session(){ if(context) whisper_free(context); }
};
std::mutex sessions_mutex;
std::unordered_map<jlong, std::shared_ptr<Session>> sessions;
jlong next_id=1;
std::shared_ptr<Session> get(jlong id){
    std::lock_guard<std::mutex> lock(sessions_mutex);
    auto it=sessions.find(id);
    return it==sessions.end()?nullptr:it->second;
}
void fail(JNIEnv* env,const char* message){
    jclass type=env->FindClass("java/lang/IllegalStateException");
    if(type) env->ThrowNew(type,message);
}
struct Deadline {
    Session* session;
    std::chrono::steady_clock::time_point end;
};
bool abort_inference(void* p){
    auto* d=static_cast<Deadline*>(p);
    return d->session->canceled.load() || std::chrono::steady_clock::now()>=d->end;
}
void silent_log(ggml_log_level,const char*,void*){}
}

extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*,void*){
    // Never print decoded speech, file paths or model diagnostics to logcat.
    whisper_log_set(silent_log,nullptr);
    return JNI_VERSION_1_6;
}
extern "C" JNIEXPORT jlong JNICALL Java_br_com_kiara_online_NativeVoice_createSession(JNIEnv* env,jclass){
    try {
        std::lock_guard<std::mutex> lock(sessions_mutex);
        if(!sessions.empty()){fail(env,"Motor ocupado");return 0;}
        auto id=next_id++;
        sessions.emplace(id,std::make_shared<Session>());
        return id;
    } catch (...) {fail(env,"Motor indisponivel");return 0;}
}
extern "C" JNIEXPORT void JNICALL Java_br_com_kiara_online_NativeVoice_loadModel(JNIEnv* env,jclass,jlong id,jstring path){
    auto s=get(id);
    if(!s||!path){fail(env,"Sessao invalida");return;}
    std::unique_lock<std::mutex> lock(s->operation,std::try_to_lock);
    if(!lock.owns_lock()||s->canceled.load()||s->context){fail(env,"Sessao indisponivel");return;}
    const char* file=env->GetStringUTFChars(path,nullptr);
    if(!file)return;
    try {
        auto params=whisper_context_default_params();
        params.use_gpu=false;
        s->context=whisper_init_from_file_with_params(file,params);
    } catch (...) {
        env->ReleaseStringUTFChars(path,file);
        fail(env,"Falha de memoria ou modelo");return;
    }
    env->ReleaseStringUTFChars(path,file);
    if(!s->context||!whisper_is_multilingual(s->context)||s->canceled.load())
        fail(env,"Modelo multilingue indisponivel ou sessao cancelada");
}
extern "C" JNIEXPORT jbyteArray JNICALL Java_br_com_kiara_online_NativeVoice_run(JNIEnv* env,jclass,jlong id,jfloatArray pcm){
    auto s=get(id);
    if(!s||!pcm){fail(env,"Sessao invalida");return nullptr;}
    std::unique_lock<std::mutex> lock(s->operation,std::try_to_lock);
    if(!lock.owns_lock()||!s->context||s->canceled.load()){fail(env,"Motor indisponivel");return nullptr;}
    const jsize n=env->GetArrayLength(pcm);
    if(n<1600||n>16000*30){fail(env,"Duracao invalida");return nullptr;}
    try {
        std::vector<float> samples(n);
        env->GetFloatArrayRegion(pcm,0,n,samples.data());
        if(env->ExceptionCheck())return nullptr;
        for(float x:samples)if(!std::isfinite(x)||x < -1.f||x>1.f){fail(env,"Audio invalido");return nullptr;}
        auto p=whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
        p.language="pt";
        p.translate=false;
        p.n_threads=2;
        p.greedy.best_of=1;
        p.no_context=true;
        p.no_timestamps=true;
        p.print_realtime=false;
        p.print_progress=false;
        p.print_special=false;
        p.print_timestamps=false;
        p.temperature=0.0f;
        p.temperature_inc=0.0f;
        Deadline deadline{s.get(),std::chrono::steady_clock::now()+std::chrono::seconds(60)};
        p.abort_callback=abort_inference;
        p.abort_callback_user_data=&deadline;
        int rc=whisper_full(s->context,p,samples.data(),n);
        if(rc!=0||abort_inference(&deadline)){fail(env,"Transcricao interrompida ou falhou");return nullptr;}
        std::string result;
        for(int i=0;i<whisper_full_n_segments(s->context);++i){
            const char* part=whisper_full_get_segment_text(s->context,i);
            if(part) result+=part;
            if(result.size()>16384){fail(env,"Texto excessivo");return nullptr;}
        }
        jbyteArray out=env->NewByteArray(static_cast<jsize>(result.size()));
        if(out&&!result.empty())env->SetByteArrayRegion(out,0,static_cast<jsize>(result.size()),reinterpret_cast<const jbyte*>(result.data()));
        return out;
    } catch (...) {fail(env,"Falha de transcricao");return nullptr;}
}
extern "C" JNIEXPORT void JNICALL Java_br_com_kiara_online_NativeVoice_cancel(JNIEnv*,jclass,jlong id){
    if(auto s=get(id))s->canceled.store(true);
}
extern "C" JNIEXPORT void JNICALL Java_br_com_kiara_online_NativeVoice_release(JNIEnv*,jclass,jlong id){
    std::shared_ptr<Session> s;
    {
        std::lock_guard<std::mutex> lock(sessions_mutex);
        auto it=sessions.find(id);
        if(it==sessions.end())return;
        s=it->second;
        s->canceled.store(true);
        sessions.erase(it);
    }
    // The working thread keeps a shared owner until whisper_full returns.
}
