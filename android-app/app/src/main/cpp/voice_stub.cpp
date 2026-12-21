#include <jni.h>
// Keep the existing non-voice application installable on 32-bit Android.
// NativeVoice checks the process ABI before loading the transcriber.
extern "C" JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM*,void*){return JNI_VERSION_1_6;}
