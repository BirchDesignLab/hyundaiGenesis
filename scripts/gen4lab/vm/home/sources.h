/* Read-only climate listener and Android media integration for the E543 VM.
 * These callbacks never set HVAC or change Bluetooth pairing. */
#define MANAGER "com/hkmc/VehicleInfoManager"
#define HVAC "com/hkmc/hvac/"
#define DIPO "com.hkmc.dipo.action.ACTION_DIPO_CONNECTION_CHANGED"
#define BT_STATUS "android.bluetooth.intent.action.BLUETOOTH_A2DP_SINK_CONNECTION_STATUS"
#define BT_PLAY "android.bluetooth.intent.action.BLUETOOTH_A2DP_SINK_PLAY_STATUS_CHANGED"
#define AVRCP "com.csr.bluetooth.intent."
#define AVRCP_TIME AVRCP "action.BLUETOOTH_AVRCP_TIME_UPDATE"
#define AVMUSIC "com.hkmc.av.app.avmusic"
#define COMMAND AVMUSIC ".musicservicecommand"
static int demo, input, now_track, demo_playing=1, requested;
static struct AudioLink audio_link;
static struct CabinStatus climate;
static jobject manager, listener;
static char title_text[160], performer[160];

static void listen_climate(JNIEnv *e, jobject activity) {
    if(demo || listener) return;
    jclass service=CLASS(MANAGER);
    jobject car=J(CallStaticObjectMethod,service,
        J(GetStaticMethodID,service,"getInstance","(Landroid/content/Context;)L" MANAGER ";"),activity);
    if(car) {
        jstring name=J(GetStaticObjectField,service,J(GetStaticFieldID,service,"HVAC_SERVICE",STRING));
        jobject hvac=CALL(car,"getService","(" STRING ")Ljava/lang/Object;",name);
        if(hvac) {
            jobject observer=create(e,"lab/Cabin");
            if(observer) {
                VOID(hvac,"addHVACListener","(L" HVAC "HVACListener;)V",observer);
                if(!(*e)->ExceptionCheck(e)) {
                    manager=J(NewGlobalRef,hvac);
                    listener=J(NewGlobalRef,observer);
                }
            }
        }
    }
    if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
    LOG("Climate listener %d",listener!=0);
}

static void stop_climate(JNIEnv *e) {
    if(!manager) return;
    VOID(manager,"removeHVACListener","(L" HVAC "HVACListener;)V",listener);
    if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
    J(DeleteGlobalRef,manager);
    J(DeleteGlobalRef,listener);
    manager=listener=0;
    climate=(struct CabinStatus){0};
}

void Java_lab_Cabin_onDatcStatus(JNIEnv *e, jobject self, jobject status) {
    (void)self;
    if(!status || demo) return;
    float dr=J(CallFloatMethod,status,method(e,status,"getDrTempF","()F"));
    float ps=J(CallFloatMethod,status,method(e,status,"getPsTempF","()F"));
    struct CabinStatus next=temperatures(dr,ps,INT(status,"getMainBlowerLevel","()I"),
                                        INT(status,"getAirconOnOff","()I"),INT(status,"getAuto","()I"));
    pthread_mutex_lock(&mutex);
    climate=next;
    jobject view=panel ? J(NewLocalRef,panel) : 0;
    pthread_mutex_unlock(&mutex);
    if(view) VOID(view,"postInvalidate","()V");
}

static void request_source(JNIEnv *e, jobject ctx, int kind) {
    if(kind==BT_AUDIO && (!audio_link.available || demo)) return;
    jobject intent=intent_for(e,AVMUSIC,AVMUSIC ".utils.AvMusicReceiver",
                              "com.hkmc.av.app.mediagate.action.MEDIA_START_ACTION");
    int mode=kind==BT_AUDIO ? 256 : 322;
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("com.hkmc.av.app.mediagate.MODE_TYPE"),mode);
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("android.ibox.mode.EXTRA_RUNNING_STATE"),2);
    VOID(ctx,"sendBroadcast","(" INTENT ")V",intent);
    requested=kind+1;
    LOG("Media request %d",mode);
}

static int transports(void) {
    if(input==BT_AUDIO && demo) return 1;
    return enabled && ((input==BT_AUDIO && audio_link.available && source==BT) ||
                       (input==USB_AUDIO && source==USB));
}
static void transport(JNIEnv *e, jobject ctx, int key) {
    if(!transports()) return;
    if(demo && input==BT_AUDIO) {
        if(key==PLAY) demo_playing=!demo_playing;
        else { now_track=(now_track+(key==NEXT ? 1 : 2))%3; demo_playing=1; }
        return;
    }
    jobject command=intent_for(e,0,0,key==PLAY ? COMMAND ".togglepause" :
                                    key==NEXT ? COMMAND ".next" : COMMAND ".previous");
    CALL(command,"setPackage","(" STRING ")" INTENT,STR(AVMUSIC));
    VOID(ctx,"sendBroadcast","(" INTENT ")V",command);
}

static void read_metadata(JNIEnv *e, jobject intent, const char *key, char *dst) {
    jstring s=CALL(intent,"getStringExtra","(" STRING ")" STRING,STR(key));
    if(!s) return;
    // Keep modified UTF-8 sequences intact, including surrogate pairs.
    if(J(GetStringUTFLength,s)>=160) {
        jint length=J(GetStringLength,s);
        if(length>50) length=50;
        const jchar *chars=J(GetStringChars,s,0);
        if(!chars) return;
        if(length && chars[length-1]>=0xd800 && chars[length-1]<=0xdbff) --length;
        jstring shorter=J(NewString,chars,length);
        J(ReleaseStringChars,s,chars);
        s=shorter;
    }
    const char *value=J(GetStringUTFChars,s,0);
    if(!value) return;
    snprintf(dst,160,"%s",value);
    J(ReleaseStringUTFChars,s,value);
}

static int extra_int(JNIEnv *e,jobject msg,const char *key,int fallback) {
    return INT(msg,"getIntExtra","(" STRING "I)I",STR(key),fallback);
}
static void audio_event(JNIEnv *e,jobject ctx,jobject msg,const char *name) {
    if(!strcmp(name,DIPO)) {
        // The shared projection button also signals Android Auto.
        // Only the Apple service's own connection event qualifies here.
        if(J(CallBooleanMethod,msg,method(e,msg,"hasExtra","(" STRING ")Z"),STR("dipo_connected")))
            projection=J(CallBooleanMethod,msg,method(e,msg,"getBooleanExtra","(" STRING "Z)Z"),
                         STR("dipo_connected"),0) && !extra_int(e,msg,"dipo_error",0);
        if(extra_int(e,msg,"dipo_error",0)) projection=0;
        LOG("CarPlay link %d",projection);
    } else if(!strcmp(name,BT_STATUS "_CHANGED")) {
        int state=extra_int(e,msg,BT_STATUS,-1);
        // This generation's sink reports 0 connected, 1 connecting,
        // 2 disconnected, 3 disconnecting. HFP alone is not media.
        if(state!=0 && state!=2 && state!=3) return;
        if(connect_audio(&audio_link,state==0,enabled || projection || demo))
            request_source(e,ctx,BT_AUDIO);
        if(!audio_link.available && source==BT) {
            title_text[0]=performer[0]=0;
            source=NONE;
        }
        if(!audio_link.available && requested==BT_AUDIO+1) requested=0;
    } else if(!strcmp(name,BT_PLAY)) {
        audio_link.playing=audio_link.available &&
            extra_int(e,msg,"android.bluetooth.intent.BLUETOOTH_A2DP_SINK_PLAY_STATUS",0)==1;
        if(audio_link.playing) {
            if(source!=BT) title_text[0]=performer[0]=0;
            source=BT;
            requested=0;
        }
    } else if(!strcmp(name,AVRCP_TIME) || !strcmp(name,AVRCP_TIME "_NOT_SUPPORTED")) {
        if(!audio_link.available || source!=BT) return;
        read_metadata(e,msg,AVRCP "BLUETOOTH_AVRCP_SONGTITLE",title_text);
        read_metadata(e,msg,AVRCP "BLUETOOTH_AVRCP_ARTISTNAME",performer);
    } else if(!strcmp(name,"audio.widgetupdate")) {
        int mode=extra_int(e,msg,"play_mode",-1);
        if(mode==4 && !audio_link.available) return;
        if(mode!=4 && mode!=1) return;
        int next=mode==4 ? BT : USB;
        if(next!=source) title_text[0]=performer[0]=0;
        source=next;
        requested=0;
        read_metadata(e,msg,"filename",title_text);
        read_metadata(e,msg,"artist_name",performer);
    } else read_clock(e);
}
