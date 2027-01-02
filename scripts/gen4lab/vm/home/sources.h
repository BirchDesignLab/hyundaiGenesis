/* Read-only climate listener and Android media integration for the E543 VM.
 * These callbacks never set HVAC or change Bluetooth pairing. */
#define MANAGER "com/hkmc/VehicleInfoManager"
#define HVAC "com/hkmc/hvac/"
#define DIPO "com.hkmc.dipo.action.ACTION_DIPO_CONNECTION_CHANGED"
#define BT_STATUS "android.bluetooth.intent.action.BLUETOOTH_A2DP_SINK_CONNECTION_STATUS"
#define BT_PLAY "android.bluetooth.intent.action.BLUETOOTH_A2DP_SINK_PLAY_STATUS_CHANGED"
#define AVRCP "com.csr.bluetooth.intent."
#define AVRCP_TIME AVRCP "action.BLUETOOTH_AVRCP_TIME_UPDATE"
#define AUX_PKG "com.hkmc.av.app.AvAux.media"
#define AVMUSIC "com.hkmc.av.app.avmusic"
#define COMMAND AVMUSIC ".musicservicecommand"
#define MODE_EVENT "com.hkmc.intent.action.MODE_CHANGED"
#define HFP_EVENT "android.bluetooth.intent.action.BLUETOOTH_HFP_AUDIO_CHANGED_NOTIFY"
#define HFP_AUDIO "android.bluetooth.intent.action.BLUETOOTH_HFP_AUDIO_STATUS"
#define USB_EJECT "com.hkmc.av.app.mediagate.ACTION_USB_EJECT"
static int demo, input, now_track, demo_usb=1, demo_ready, demo_paused;
static struct Receiver audio;
static jobject timeout;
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

#define RUNNABLE "Ljava/lang/Runnable;"
static void cancel_timeout(JNIEnv *e) {
    if(timeout && panel)
        J(CallBooleanMethod,panel,method(e,panel,"removeCallbacks","(" RUNNABLE ")Z"),timeout);
}
static void deadline(JNIEnv *e) {
    cancel_timeout(e);
    J(CallBooleanMethod,panel,method(e,panel,"postDelayed","(" RUNNABLE "J)Z"),timeout,(jlong)2700);
}
void Java_lab_Timeout_run(JNIEnv *e, jobject self) {
    if(!audio.pending || !J(IsSameObject,self,timeout)) return;
    LOG("Source timeout %d",audio.pending);
    source_timeout(&audio);
    update(e,panel);
}
static void reset_tags(void) { title_text[0]=performer[0]=0; }

static void request_source(JNIEnv *e, jobject ctx, int source) {
    if(!begin_source(&audio,source,0)) return;
    deadline(e);
    if(demo) {
        LOG("Preview source request %d",source);
        if(source==USB && !demo_usb) return;
        reset_tags();
        receiver_mode(&audio,source);
        receiver_power(&audio,1);
        audio.playing=source==USB || (source==BT && !demo_paused);
        return;
    }
    int mode=source==BT ? 256 : source==AUX ? 327 : 322;
    jobject intent;
    if(source==AUX)
        intent=intent_for(e,AUX_PKG,AUX_PKG ".AuxBroadCastReceiver","com.hkmc.intent.action.MEDIA_AUX_SHORTCUT");
    else {
        intent=intent_for(e,AVMUSIC,AVMUSIC ".utils.AvMusicReceiver",
                          "com.hkmc.av.app.mediagate.action.MEDIA_START_ACTION");
        CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("com.hkmc.av.app.mediagate.MODE_TYPE"),mode);
    }
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("android.ibox.mode.EXTRA_RUNNING_STATE"),2);
    VOID(ctx,"sendBroadcast","(" INTENT ")V",intent);
    LOG("Media request %d",mode);
}
static void link_changed(JNIEnv *e, jobject ctx, int state) {
    int had=audio.available;
    int select=stereo_link(&audio,state);
    if(had && !audio.available && audio.source==NONE) reset_tags();
    LOG("Stereo link %d recover %d at %u",state,select,uptime());
    if(select) request_source(e,ctx,BT);
}

/* The phone can finish connecting before Home registers its receiver.
 * Ask the E543 sink once, on the existing artwork worker. A device alone
 * is insufficient. Its identifier never leaves this JNI frame. */
static int already_connected(JNIEnv *e) {
    jobject sink=create(e,"android/bluetooth/BluetoothA2dpSink");
    jstring device=sink ? CALL(sink,"getCurrentA2dpSinkDevice","()" STRING) : 0;
    int linked=device && J(GetStringLength,device)>0 &&
               INT(sink,"getCurrentConnectionStatus","(" STRING ")I",device)==0;
    if((*e)->ExceptionCheck(e)) {
        (*e)->ExceptionClear(e);
        LOG("Stereo snapshot unavailable");
        return 0;
    }
    if(!linked) LOG("Stereo snapshot no link");
    return linked;
}

static jobject connected;
void Java_lab_Connected_run(JNIEnv *e, jobject self) {
    // UI thread. Discard callbacks for a destroyed or replaced activity.
    if(!panel || !J(IsSameObject,self,connected)) return;
    int select=stereo_snapshot(&audio);
    if(select<0) return;
    LOG("Stereo snapshot connected at %u",uptime());
    if(select) request_source(e,CALL(panel,"getContext","()Landroid/content/Context;"),BT);
    update(e,panel);
}

static void attention(JNIEnv *e, jobject ctx, int call, int projection) {
    int select=interrupt_audio(&audio,call,projection);
    LOG("Interruption call %d projection %d recover %d",call,projection,select);
    if(select) request_source(e,ctx,BT);
}

static int input_source(int kind) {
    return kind==AUX_AUDIO ? AUX : kind==USB_AUDIO ? USB : BT;
}
static int input_for(int source) {
    return source==USB ? USB_AUDIO : source==AUX ? AUX_AUDIO : BT_AUDIO;
}
static int media_blocked(void) {
    return audio.call || (audio.projection && input!=AUX_AUDIO);
}
static int transports(void) {
    if(suspended(&audio)) return 0;
    return (input==BT_AUDIO && audio.available && is_active(&audio,BT)) ||
           (input==USB_AUDIO && is_active(&audio,USB));
}
static void transport(JNIEnv *e, jobject ctx, int key) {
    if(!transports()) return;
    if(demo) {
        if(key==PLAY) audio.playing=!audio.playing;
        else { now_track=(now_track+(key==NEXT ? 1 : 2))%3; audio.playing=1; }
        if(input==BT_AUDIO) demo_paused=!audio.playing;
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
static int boolean_extra(JNIEnv *e, jobject msg, const char *key, int fallback) {
    return J(CallBooleanMethod,msg,method(e,msg,"getBooleanExtra","(" STRING "Z)Z"),STR(key),fallback);
}
static int audio_event(JNIEnv *e,jobject ctx,jobject msg,const char *name) {
    if(!strcmp(name,DIPO)) {
        int active=boolean_extra(e,msg,"dipo_connected",audio.projection);
        attention(e,ctx,audio.call,active && !extra_int(e,msg,"dipo_error",0));
    } else if(!strcmp(name,HFP_EVENT)) {
        attention(e,ctx,boolean_extra(e,msg,HFP_AUDIO,audio.call),audio.projection);
    } else if(!strcmp(name,MODE_EVENT)) {
        int mode=extra_int(e,msg,"android.ibox.mode.EXTRA_MODE_TYPE",-1);
        if(mode==-1) return 0;
        int old=audio.source;
        receiver_mode(&audio,mode_source(mode));
        if(old!=audio.source) {
            reset_tags();
            if(audio.source==BT || audio.source==USB || audio.source==AUX) input=input_for(audio.source);
        }
        LOG("Receiver mode %d source %d",mode,audio.source);
        // Neither dial changes between a band request and its widget reply.
        if(radio_band(audio.pending) && (page==TUNER || page==SPLIT)) return 0;
    } else if(!strcmp(name,USB_EJECT)) {
        if(audio.source==USB) reset_tags();
        clear_source(&audio,USB);
    } else if(!strcmp(name,BT_STATUS "_CHANGED")) {
        link_changed(e,ctx,extra_int(e,msg,BT_STATUS,-1));
    } else if(!strcmp(name,BT_PLAY)) {
        return accept_playback(&audio,extra_int(e,msg,"android.bluetooth.intent.BLUETOOTH_A2DP_SINK_PLAY_STATUS",0)==1);
    } else if(!strcmp(name,AVRCP_TIME) || !strcmp(name,AVRCP_TIME "_NOT_SUPPORTED")) {
        if(!audio.available || !is_active(&audio,BT)) return 0;
        char track[160]={0}, artist[160]={0};
        read_metadata(e,msg,AVRCP "BLUETOOTH_AVRCP_SONGTITLE",track);
        read_metadata(e,msg,AVRCP "BLUETOOTH_AVRCP_ARTISTNAME",artist);
        if(!track[0] && !artist[0]) return 0;
        if(!strcmp(title_text,track) && !strcmp(performer,artist)) return 0;
        snprintf(title_text,160,"%s",track);
        snprintf(performer,160,"%s",artist);
    } else if(!strcmp(name,"audio.widgetupdate")) {
        int mode=extra_int(e,msg,"play_mode",-1);
        if(mode!=4 && mode!=1) return 0;
        int next=mode==4 ? BT : USB;
        if(!source_report(&audio,next,0)) return 0;
        int state=extra_int(e,msg,"state",-1);
        if(state==0 || state==1) audio.playing=state;
        reset_tags();
        read_metadata(e,msg,"filename",title_text);
        read_metadata(e,msg,"artist_name",performer);
    } else read_clock(e);
    return 1;
}
