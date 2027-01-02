/* On the disposable board only, route fixed short presses directly to
 * the same UI thread as touch. No polling, worker thread or service. */
#include "../buttons.h"
extern void *ALooper_forThread(void);
extern int ALooper_addFd(void *,int,int,int,int (*)(int,int,void *),void *);
extern int ALooper_removeFd(void *,int);
extern int recvfrom(int,void *,unsigned,int,void *,unsigned *);
static int buttons_fd=-1;
static void physical(JNIEnv *e,jobject ctx,int code) {
    int hit=code==HOME ? HOME_KEY : code==MAP ? MAP_KEY : code==MENUS ? MENU_KEY :
            code==RADIO_BUTTON ? RADIO_KEY : code==MEDIA_BUTTON ? MEDIA_KEY :
            code==BACK_BUTTON ? BACK_KEY : IDLE;
    hint=0;
    if(hit) {
        if(code==MEDIA_BUTTON) open_media(e,ctx);
        else select_key(e,ctx,hit,0);
        return;
    }
    int up=code==SEEK_UP || code==TRACK_UP || code==TUNE_UP;
    int knob=code==TUNE_DOWN || code==TUNE_UP;
    int count=choices(page);
    if(volume_key(code)) {
        int dir=code==VOLUME_UP || code==LOUDER ? 1 : code==QUIETER || code==VOLUME_DOWN ? -1 : 0;
        if(demo) adjust(&level,dir);
        indicate(demo ? LEVEL_HINT : MUTE_HINT+dir);
    } else if(knob && count) {
        int *cursor=&trail.cursor[page];
        if(rotary) *cursor=turn(*cursor,up ? 1 : -1,count);
        else if(page==MEDIA_PAGE) *cursor=input;
        else if(page==FINISHES) *cursor=driver.finish;
        else if(!up) *cursor=count-1;
        rotary=1;
    } else if(code==ENTER_BUTTON && count && (rotary || page!=MEDIA_PAGE)) {
        struct Focus f=location(page,trail.cursor[page]);
        int action=target(page,f.x,f.y,on_air(),audio.projection,transports(),input);
        if(action==PROJECTION && demo) action=PREVIEW;
        select_key(e,ctx,action,0);
    } else if(suspended(&audio)) {
        indicate(SOURCE_HINT);
    } else if(code==MODE_BUTTON) {
        int current=audio.pending ? audio.pending : audio.enabled ? audio.source : NONE;
        if((current==NONE || current==AM || current==AUX) && audio.available)
            choose_input(e,ctx,BT_AUDIO);
        else if((current==BT || current==AM) && demo && demo_usb) choose_input(e,ctx,USB_AUDIO);
        else tune(e,ctx,current==FM ? AM : FM,-1);
        indicate(SOURCE_HINT);
    } else if(code==ENTER_BUTTON && page==TUNER) {
        select_key(e,ctx,BANK,0);
    } else if(code==ENTER_BUTTON || knob || code==TRACK_UP || code==TRACK_DOWN ||
              code==SEEK_UP || code==SEEK_DOWN) {
        if(on_air() && code!=ENTER_BUTTON && (!audio.pending || (audio.pending==audio.source && audio.goal>0))) {
            int fm=audio.source==FM, current=step_from(&audio);
            tune(e,ctx,audio.source,knob ? step_frequency(fm,current,up) : seek_value(fm,current,up));
            if(page!=TUNER) indicate(SOURCE_HINT);
        } else if(is_active(&audio,BT) || is_active(&audio,USB)) {
            input=input_for(audio.source);
            transport(e,ctx,code==ENTER_BUTTON ? PLAY : up ? NEXT : PREVIOUS);
            if(page!=MEDIA_PAGE) indicate(SOURCE_HINT);
        } else if(!audio.enabled && !audio.pending) indicate(LINK_HINT);
    }
    if(hint) VOID(panel,"postInvalidateDelayed","(JIIII)V",(jlong)1060,0,0,800,68);
}
static int key_ready(int fd,int events_mask,void *unused) {
    (void)unused;
    if(fd!=buttons_fd || !(events_mask&1)) return 0;
    unsigned char key[2];
    struct PanelAddress from={0};
    unsigned len=sizeof(from);
    if(recvfrom(fd,key,2,0x40,&from,&len)!=1 || len!=KEYS_LEN || from.family!=1 ||
       from.path[sizeof("/dev/birch/keys")-1] || strcmp(from.path,sender.path)) return 1;
    JNIEnv *e=0;
    if((*runtime)->GetEnv(runtime,(void **)&e,JNI_VERSION_1_4)!=JNI_OK || !panel) return 1;
    if((*e)->PushLocalFrame(e,64)<0) return 1;
    VOID(panel,"applyKey","(I)V",(jint)key[0]);
    J(PopLocalFrame,0);
    return 1;
}
void Java_lab_Panel_applyKey(JNIEnv *e,jobject view,jint key) {
    if(!interactive || !J(IsSameObject,view,panel) || (opening_map && !volume_key(key))) return;
    LOG("Panel key %d",key);
    if(!volume_key(key)) pressed=drag=0;
    physical(e,CALL(view,"getContext","()Landroid/content/Context;"),key);
    update(e,view);
}
static void detach_keys(void) {
    if(buttons_fd<0) return;
    ALooper_removeFd(ALooper_forThread(),buttons_fd);
    close(buttons_fd);
    buttons_fd=-1;
}
void ACT(onWindowFocusChanged)(JNIEnv *e,jobject activity,jboolean focus) {
    jclass base=CLASS("android/app/Activity");
    J(CallNonvirtualVoidMethod,activity,base,J(GetMethodID,base,"onWindowFocusChanged","(Z)V"),focus);
    interactive=focus;
    if(!focus) { detach_keys(); hint=glide=0; return; }
    if(buttons_fd>=0 || !panel) return;
    int fd=socket(1,2,0);
    if(fd<0 || bind(fd,&dashboard,DEST_LEN) || !ALooper_forThread() ||
       ALooper_addFd(ALooper_forThread(),fd,-1,1,key_ready,0)!=1) {
        if(fd>=0) close(fd);
        LOG("Key listener unavailable");
        return;
    }
    buttons_fd=fd;
    LOG("Startup focused %u",uptime());
    if(demo && page==MEDIA_PAGE && !demo_ready) {
        preview_phone(e,activity);
        update(e,panel);
    }
}
