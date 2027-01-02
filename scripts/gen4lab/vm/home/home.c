/* Birch Home. This is a normal Android activity and a bound preview service
 * compiled for the private ARM board. No display overlays or host drawing. */
#include <jni.h>
#include "controls.h"
#include "driver.h"
#include "signals.h"
#include "interaction.h"
extern int __android_log_print(int, const char *, const char *, ...);
extern int access(const char *, int);
extern int open(const char *, int, ...);
extern int close(int);
extern int read(int, void *, unsigned);
extern int write(int, const void *, unsigned);
extern int strcmp(const char *, const char *);
extern int snprintf(char *, unsigned, const char *, ...);
extern int pthread_mutex_lock(volatile int *);
extern int pthread_mutex_unlock(volatile int *);
#define LOG(...) __android_log_print(4, "Birch", __VA_ARGS__)
#define J(call, ...) (*e)->call(e, __VA_ARGS__)
#define STR(s) J(NewStringUTF, (s))
#define CLASS(s) J(FindClass, (s))
#define ACT(method) Java_com_android_launcher2_Launcher_##method
#define INTENT "Landroid/content/Intent;"
#define STRING "Ljava/lang/String;"
#define NAV "com.mnsoft.navi"
#define RADIO "com.hkmc.av.app.radiona"
#define CLIMATE "com.hkmc.telematics.service.apps.climate"

static JavaVM *runtime;
struct BootTime { long seconds, nanos; };
extern int clock_gettime(int,struct BootTime *);
static unsigned uptime(void) {
    struct BootTime t={0};
    clock_gettime(1,&t);
    return (unsigned)t.seconds*1000u+(unsigned)t.nanos/1000000u;
}
jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    runtime=vm; (void)reserved;
    if (access("/init.virt.rc", 4) || access("/labhw/gralloc.virt.so", 4)) return JNI_ERR;
    return JNI_VERSION_1_4;
}

static jmethodID method(JNIEnv *e, jobject obj, const char *name, const char *signature) {
    jclass type = J(GetObjectClass, obj);
    jmethodID id = J(GetMethodID, type, name, signature);
    J(DeleteLocalRef, type);
    return id;
}
#define CALL(obj, name, sig, ...) J(CallObjectMethod, obj, method(e, obj, name, sig), ##__VA_ARGS__)
#define VOID(obj, name, sig, ...) J(CallVoidMethod, obj, method(e, obj, name, sig), ##__VA_ARGS__)
#define INT(obj, name, sig, ...) J(CallIntMethod, obj, method(e, obj, name, sig), ##__VA_ARGS__)

static jobject create(JNIEnv *e, const char *name) {
    jclass type = CLASS(name);
    if(!type) return 0;
    jmethodID constructor=J(GetMethodID,type,"<init>","()V");
    return constructor ? J(NewObject,type,constructor) : 0;
}

/* Only snapshot references cross Binder and the UI thread. No drawing or
 * callbacks under the lock. The VM collects superseded bitmaps after use. */
static volatile int mutex;
static jobject preview, panel;
static int navigation_uid = -1;
static int map_visible, preview_logged;
static enum { MAP_IDLE, MAP_QUEUED, MAP_OPENING } opening_map;
static jobject swap_global(JNIEnv *e, jobject *slot, jobject value, jobject *read) {
    pthread_mutex_lock(&mutex);
    if (slot) {
        if (*slot) J(DeleteGlobalRef, *slot);
        *slot = value ? J(NewGlobalRef, value) : 0;
    }
    jobject result = read && *read ? J(NewLocalRef, *read) : 0;
    pthread_mutex_unlock(&mutex);
    return result;
}

jobject Java_com_android_launcher2_service_MyService_onBind(JNIEnv *e, jobject service, jobject intent) {
    (void)intent;
    jobject pm = CALL(service, "getPackageManager", "()Landroid/content/pm/PackageManager;");
    jobject info = CALL(pm, "getApplicationInfo", "(" STRING "I)Landroid/content/pm/ApplicationInfo;", STR(NAV), 0);
    if (!info) return 0;
    jint uid = J(GetIntField, info, J(GetFieldID, J(GetObjectClass, info), "uid", "I"));
    pthread_mutex_lock(&mutex);
    navigation_uid = uid;
    pthread_mutex_unlock(&mutex);
    LOG("Preview bound");
    return create(e, "lab/Preview");
}

jboolean Java_lab_Preview_onTransact(JNIEnv *e, jobject self, jint code, jobject data,
                                    jobject reply, jint flags) {
    (void)self; (void)flags;
    const char *descriptor = "com.android.launcher2.service.IMyService";
    if (!reply) return JNI_FALSE;
    if (code == 0x5f4e5446) { /* IBinder.INTERFACE_TRANSACTION */
        VOID(reply, "writeString", "(" STRING ")V", STR(descriptor));
        return JNI_TRUE;
    }
    if (code < 1 || code > 4) return JNI_FALSE;
    jclass binder = CLASS("android/os/Binder");
    jint uid = J(CallStaticIntMethod, binder, J(GetStaticMethodID, binder, "getCallingUid", "()I"));
    pthread_mutex_lock(&mutex);
    int authorized = navigation_uid >= 0 && uid == navigation_uid;
    pthread_mutex_unlock(&mutex);
    if (!authorized) return JNI_FALSE;
    VOID(data, "enforceInterface", "(" STRING ")V", STR(descriptor));
    if ((*e)->ExceptionCheck(e)) return JNI_FALSE;
    int present = INT(data, "readInt", "()I");
    if (code == 1) {
        jobject map = 0;
        if (present) {
            jclass type = CLASS("android/graphics/Bitmap");
            jobject reader = J(GetStaticObjectField, type, J(GetStaticFieldID, type, "CREATOR",
                                                                   "Landroid/os/Parcelable$Creator;"));
            map = CALL(reader, "createFromParcel", "(Landroid/os/Parcel;)Ljava/lang/Object;", data);
            if (!map || (*e)->ExceptionCheck(e)) return JNI_FALSE;
        }
        if (map && (INT(map,"getWidth","()I")!=MAP_WIDTH || INT(map,"getHeight","()I")!=DOCK))
            return JNI_FALSE;
        pthread_mutex_lock(&mutex);
        int first = map && !preview_logged;
        if (first) preview_logged = 1;
        if (preview) J(DeleteGlobalRef,preview);
        preview = map ? J(NewGlobalRef,map) : 0;
        jobject view = map_visible && panel ? J(NewLocalRef,panel) : 0;
        pthread_mutex_unlock(&mutex);
        if (first) LOG("Preview received 396x395");
        if (view) VOID(view, "postInvalidate", "(IIII)V",0,0,MAP_WIDTH,DOCK);
    }
    /* State, boot and motion notifications have no bitmap payload. */
    VOID(reply, "writeNoException", "()V");
    return JNI_TRUE;
}

static jobject intent_for(JNIEnv *e, const char *pkg, const char *cls, const char *action) {
    jobject intent = create(e, "android/content/Intent");
    if (action) CALL(intent, "setAction", "(" STRING ")" INTENT, STR(action));
    if (cls) CALL(intent, "setClassName", "(" STRING STRING ")" INTENT, STR(pkg), STR(cls));
    return intent;
}

static void service(JNIEnv *e, jobject ctx, const char *pkg, const char *cls, const char *action) {
    jobject intent = intent_for(e, pkg, cls, action);
    CALL(ctx, "startService", "(" INTENT ")Landroid/content/ComponentName;", intent);
}

static void broadcast(JNIEnv *e, jobject ctx, const char *action) {
    VOID(ctx, "sendBroadcast", "(" INTENT ")V", intent_for(e, 0, 0, action));
}

static jobject events, paint;
static int page, pressed;
static int hours, minutes;
static char date[40], clock_text[12], digits[8];
static void detach_keys(void);
static void init_panel(JNIEnv *e);
static void release_panel(JNIEnv *e);
static void read_clock(JNIEnv *e) {
    /* Android's own local time, including G45's zone selection. */
    jclass type = CLASS("java/util/Calendar");
    jobject cal = J(CallStaticObjectMethod, type, J(GetStaticMethodID, type, "getInstance",
                                                                      "()Ljava/util/Calendar;"));
    int month = INT(cal, "get", "(I)I", 2), day = INT(cal, "get", "(I)I", 5);
    int weekday = INT(cal, "get", "(I)I", 7), hour = INT(cal, "get", "(I)I", 11);
    int minute = INT(cal, "get", "(I)I", 12);
    const char *months[] = {"January","February","March","April","May","June",
                            "July","August","September","October","November","December"};
    const char *days[] = {"Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"};
    if (month >= 0 && month < 12 && weekday >= 1 && weekday <= 7)
        snprintf(date, sizeof(date), "%s, %s %d", days[weekday - 1], months[month], day);
    hours = hour;
    minutes = minute;
    snprintf(digits, sizeof(digits), "%d:%02d", (hour+11)%12+1, minute);
    snprintf(clock_text, sizeof(clock_text), "%d:%02d %s", (hour+11)%12+1, minute, hour < 12 ? "AM" : "PM");
}

static void update(JNIEnv *e, jobject view) {
    if (view) VOID(view, "invalidate", "()V");
}

static void update_radio(JNIEnv *e, jobject view) {
    if(view && !opening_map && (page==SPLIT || page==TUNER) && INT(view,"getHeight","()I")==480)
        VOID(view,"invalidate","(IIII)V",page==SPLIT ? MAP_WIDTH+1 : 0,0,800,DOCK);
    else update(e,view);
}

#include "sources.h"
#include "lighting.h"

void Java_lab_Events_onReceive(JNIEnv *e, jobject receiver, jobject ctx, jobject intent) {
    (void)receiver;
    jstring action = CALL(intent, "getAction", "()" STRING);
    if (!action) return;
    const char *name = J(GetStringUTFChars, action, 0);
    int refresh=1, station=!strcmp(name,"radio.widgetupdate");
    if (station) {
        int source=NONE, frequency=0;
        jstring mode = CALL(intent, "getStringExtra", "(" STRING ")" STRING, STR("radio_mode"));
        if (mode) {
            const char *band = J(GetStringUTFChars, mode, 0);
            source = !strcmp(band, "FM") ? FM : !strcmp(band, "AM") ? AM : NONE;
            J(ReleaseStringUTFChars, mode, band);
        }
        /* The North American widget sends a formatted string for FM. AM
         * may be an integer. Normalize only plausible frequencies. */
        jobject extras = CALL(intent, "getExtras", "()Landroid/os/Bundle;");
        jobject value = extras ? CALL(extras, "get", "(" STRING ")Ljava/lang/Object;", STR("frq_total")) : 0;
        if (value) {
            jstring string = CALL(value, "toString", "()" STRING);
            const char *frq = J(GetStringUTFChars, string, 0);
            int number = 0;
            for (const char *p = frq; *p && number < 1000000; p++) {
                if (*p >= '0' && *p <= '9') number = number*10 + *p-'0';
                else if (*p != '.') { number = 0; break; }
            }
            J(ReleaseStringUTFChars, string, frq);
            int maximum = source == FM ? 1079 : 1710;
            while (number > maximum && !(number % 10)) number /= 10;
            if (number >= (source == FM ? 875 : 530) && number <= maximum) frequency = number;
        }
        // The widget can send a second identical report for the same
        // station. Still process the first reply to a new request.
        int repeat=is_active(&audio,source) && audio.frequency==frequency && !audio.failed;
        refresh=source_report(&audio,source,frequency) && !repeat;
        if(refresh) {
            reset_tags();
            LOG("Station %s %d active %d", source == FM ? "FM" : "AM", frequency, audio.enabled);
        }
    } else if (!strcmp(name, "aux.widgetupdate")) {
        refresh=source_report(&audio,AUX,0);
        if(refresh) { reset_tags(); LOG("Auxiliary input"); }
    } else if (!strcmp(name, "com.hkmc.intent.action.AV_ENABLED")) {
        receiver_power(&audio,1);
        LOG("AV enabled");
    } else if (!strcmp(name, "com.hkmc.intent.action.AV_DISABLED")) {
        receiver_power(&audio,0);
        reset_tags();
        LOG("AV disabled");
    } else refresh=audio_event(e,ctx,intent,name);
    J(ReleaseStringUTFChars, action, name);
    if(refresh && station) update_radio(e,panel);
    else if(refresh) update(e, panel);
}

void ACT(onCreate)(JNIEnv *e, jobject activity, jobject state) {
    jclass base = CLASS("android/app/Activity");
    J(CallNonvirtualVoidMethod, activity, base, J(GetMethodID, base, "onCreate",
                                                              "(Landroid/os/Bundle;)V"), state);
    J(CallBooleanMethod, activity, method(e, activity, "requestWindowFeature", "(I)Z"), 1);
    jobject window = CALL(activity, "getWindow", "()Landroid/view/Window;");
    VOID(window, "setFlags", "(II)V", 0x400, 0x400);
    jclass type = CLASS("lab/Panel");
    jobject view = J(NewObject, type, J(GetMethodID, type, "<init>", "(Landroid/content/Context;)V"), activity);
    swap_global(e, &panel, view, 0);
    paint = J(NewGlobalRef, create(e, "android/graphics/Paint"));
    VOID(paint, "setAntiAlias", "(Z)V", 1);
    LOG("Startup create %u",uptime());
    // Resolve app classes on the Activity path, before a native Looper
    // callback can request audio using Android's bootstrap class loader.
    timeout=J(NewGlobalRef,create(e,"lab/Timeout"));
    if(!timeout) return;
    events = J(NewGlobalRef, create(e, "lab/Events"));
    jobject filter = create(e, "android/content/IntentFilter");
    const char *actions[] = {"radio.widgetupdate", "aux.widgetupdate", "audio.widgetupdate",
        DIPO, HFP_EVENT, MODE_EVENT, USB_EJECT, BT_STATUS "_CHANGED", BT_PLAY, AVRCP_TIME, AVRCP_TIME "_NOT_SUPPORTED",
        "com.hkmc.intent.action.AV_ENABLED", "com.hkmc.intent.action.AV_DISABLED", "android.intent.action.TIME_TICK",
        "android.intent.action.TIMEZONE_CHANGED", "android.intent.action.TIME_SET"};
    for (unsigned i = 0; i < sizeof(actions) / sizeof(*actions); i++)
        VOID(filter, "addAction", "(" STRING ")V", STR(actions[i]));
    CALL(activity, "registerReceiver", "(Landroid/content/BroadcastReceiver;Landroid/content/IntentFilter;)"
         INTENT, events, filter);
    LOG("Startup listening %u",uptime());
    // E543 restricts delivery of the sink broadcast to Bluetooth readers.
    // Successful registration alone does not establish this permission.
    LOG("Bluetooth permission %d", INT(activity,"checkCallingOrSelfPermission","(" STRING ")I",
                                      STR("android.permission.BLUETOOTH"))==0);
    init_panel(e);
    VOID(activity, "setContentView", "(Landroid/view/View;)V", view);
    listen_light(e,activity);
    listen_climate(e,activity);
    LOG("Home attached");
}

static void lifecycle(JNIEnv *e, jobject activity, const char *name) {
    jclass base = CLASS("android/app/Activity");
    J(CallNonvirtualVoidMethod, activity, base, J(GetMethodID, base, name, "()V"));
}

void ACT(onResume)(JNIEnv *e, jobject activity) {
    lifecycle(e, activity, "onResume");
    opening_map=MAP_IDLE;
    read_clock(e);
    /* Returning from a menu with a map already in hand needs the widget,
     * not another navigation startup request. */
    if (!swap_global(e, 0, 0, &preview)) {
        VOID(activity, "sendBroadcast", "(" INTENT ")V",
             intent_for(e, NAV, NAV ".message.NaviBroadcastRecevier", "android.intent.action.NAVI_START"));
        service(e, activity, NAV, NAV ".NaviService", 0);
        service(e, activity, "com.mnsoft.navipopupservice", "com.mnsoft.navipopupservice.NaviPopupService", 0);
    }
    broadcast(e, activity, CLIMATE ".IS_CLIMATE_WIDGET");
    broadcast(e, activity, "com.android.launcher2.WIDGET_ACTIVATE");
    update(e, panel);
    LOG("Home resumed");
}

void ACT(onPause)(JNIEnv *e, jobject activity) {
    if(opening_map && panel)
        J(CallBooleanMethod,panel,method(e,panel,"removeCallbacks","(" RUNNABLE ")Z"),panel);
    if(opening_map==MAP_QUEUED) opening_map=MAP_IDLE;
    detach_keys();
    pressed = 0;
    broadcast(e, activity, "com.android.launcher2.WIDGET_DEACTIVATE");
    lifecycle(e, activity, "onPause");
}

void ACT(onDestroy)(JNIEnv *e, jobject activity) {
    detach_keys();
    stop_light(e);
    stop_climate(e);
    cancel_timeout(e);
    if(timeout) { J(DeleteGlobalRef,timeout); timeout=0; }
    audio=(struct Receiver){0};
    reset_tags();
    VOID(activity, "unregisterReceiver", "(Landroid/content/BroadcastReceiver;)V", events);
    swap_global(e, &panel, 0, 0);
    release_panel(e);
    J(DeleteGlobalRef, events);
    J(DeleteGlobalRef, paint);
    paint = events = 0;
    lifecycle(e, activity, "onDestroy");
}

#include "panel.h"
#include "panel_keys.h"
