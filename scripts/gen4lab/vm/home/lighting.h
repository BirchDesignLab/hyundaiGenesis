/* Read the E543 display settings through the same two callbacks as G45.
 * No brightness, illumination or display-mode commands leave Birch. */
#define VIDEO "com/hkmc/setup/VideoSetup"
#define LIGHT_LISTENER "(L" VIDEO "Listener;)V"
static jobject video, observer;
static struct Illumination lighting;

static void light_event(JNIEnv *e,jobject self,int mode,int lamps) {
    pthread_mutex_lock(&mutex);
    jobject view=0;
    struct Illumination old=lighting;
    if(observer && J(IsSameObject,self,observer)) {
        if(mode>=AUTOMATIC && mode<=NIGHT) lighting.mode=mode;
        if(lamps>=0) lighting.lamps=lamps;
        if(panel && (dark(old)!=dark(lighting) || old.mode!=lighting.mode))
            view=J(NewLocalRef,panel);
    }
    struct Illumination next=lighting;
    pthread_mutex_unlock(&mutex);
    if(view) {
        LOG("Light mode %d lamps %d night %d",next.mode,next.lamps,dark(next));
        VOID(view,"postInvalidate","()V");
    }
}
void Java_lab_Light_onDimChanged(JNIEnv *e,jobject self,jint mode) {
    light_event(e,self,mode,-1);
}
void Java_lab_Light_onIlluminateStatusChanged(JNIEnv *e,jobject self,jboolean lamps) {
    light_event(e,self,-1,lamps!=0);
}

static void stop_light(JNIEnv *e) {
    pthread_mutex_lock(&mutex);
    jobject old=observer;
    observer=0;
    lighting=(struct Illumination){0};
    pthread_mutex_unlock(&mutex);
    if(video && old) VOID(video,"removeListener",LIGHT_LISTENER,old);
    if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
    if(old) J(DeleteGlobalRef,old);
    if(video) J(DeleteGlobalRef,video);
    video=0;
}
static void listen_light(JNIEnv *e,jobject activity) {
    jclass type=CLASS(VIDEO "Manager");
    jmethodID init=type ? J(GetMethodID,type,"<init>","(Landroid/content/Context;)V") : 0;
    jobject service=init ? J(NewObject,type,init,activity) : 0;
    jobject callback=service ? create(e,"lab/Light") : 0;
    if(callback) {
        video=J(NewGlobalRef,service);
        pthread_mutex_lock(&mutex);
        observer=J(NewGlobalRef,callback);
        pthread_mutex_unlock(&mutex);
        VOID(service,"addListener",LIGHT_LISTENER,callback);
    }
    if((*e)->ExceptionCheck(e)) {
        (*e)->ExceptionClear(e);
        stop_light(e);
    }
    LOG("Light listener %d",observer!=0);
}
