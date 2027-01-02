/* Birch Home. The landscape, watch case and icons are rendered once by
 * Scenery.java. Android draws all text, hands, state and touch feedback. */
#include "canvas.h"

enum { PAPER = 0xfffffbef, SILVER = 0xffe1e5dc, EDGE = 0x47fff2cb };
static const struct Finish {
    const char *name;
    unsigned metal, glass;
} finishes[] = {
    {"Forest",  0xfff1cd8e, 0xff071d16},
    {"Walnut",  0xffffc088, 0xff231212},
    {"Emerald", 0xff90e9c5, 0xff031b1d}
};
static int finish, page, digital, drag, drag_band;
static struct Station { int band, value; } favorites[6];
static int notice;
#define GOLD (finishes[finish].metal)
#define GLASS(a) ((finishes[finish].glass & 0x00ffffff) | ((unsigned)(a)<<24))

static void show_page(int next) {
    page = next;
    notice = 0;
    pthread_mutex_lock(&mutex);
    map_visible = next==SPLIT;
    pthread_mutex_unlock(&mutex);
    LOG("Page %d",page);
}

static void init_panel(JNIEnv *e) {
    load_resources(e);
    load_material(e,finishes[finish].name);
    show_page(access("/birch/split",4)==0 ? SPLIT : SCENIC);
}

static void header(JNIEnv *e, jobject c) {
    if (page != SPLIT) {
        if (page == SCENIC) {
            blit(e,c,trim,612,0,88,64,18,1);
            LABEL("G E N E S I S",189,41,23,PAPER);
        } else {
            const char *titles[] = {"","","Radio","CarPlay","","Menu","Appearance","Radio favorites"};
            text(e,c,titles[page],33,46,33,PAPER,1,1);
        }
    }
    if (pressed==NEXT_FINISH) RULE(447,4,167,57,GLASS(178));
    blit(e,c,trim,480,272,64,64,448,1);
    LABEL(finishes[finish].name,554,41,21,PAPER);
    RULE(626,19,1,28,0x78ffffff);
    if (page==SCENIC) {
        const unsigned swatch[]={0xff356e48,0xffb76c3f,0xff0ba783};
        for(int i=0;i<3;i++) {
            int x=658+i*56;
            if (finish==i || pressed==FOREST+i) {
                dot(e,c,x,33,15,PAPER);
                dot(e,c,x,33,13,GLASS(255));
            }
            dot(e,c,x,33,10,swatch[i]);
            dot(e,c,x-2,30,5,0x2affffff);
        }
    } else LABEL(clock_text,710,43,26,PAPER);
}

static void dock(JNIEnv *e, jobject c) {
    const char *names[] = {"Home","Map","Radio","CarPlay","Climate","Menu"};
    int active = page==FINISHES ? MENU : page==FAVORITES ? TUNER : page;
    for (int i=0;i<6;i++) {
        int x=(2*i+1)*800/12;
        int lit = i==active || pressed==HOME_KEY+i;
        if (lit) {
            RULE(x-65,396,130,84,pressed==HOME_KEY+i ? 0x30ffedd2 : 0x0ffff1d0);
            RULE(x-41,395,82,3,GOLD);
        }
        blit(e,c,trim,i*64,lit ? 336 : 272,64,57,x-32,393);
        LABEL(names[i],x,466,20,lit ? GOLD : SILVER);
    }
}

static void hand(JNIEnv *e, jobject c, int minute, int steps) {
    // Advance in half-degree increments, including the hour hand's
    // offset within the current hour. The clock ticks once a minute.
    float x=0, y=-1;
    for(int i=0;i<steps;i++) {
        float previous=x;
        x=x*.999961923f-y*.008726535f;
        y=previous*.008726535f+y*.999961923f;
    }
    int cx=170, cy=193, len=minute ? 94 : 63;
    float w=minute ? 4.4f : 7.5f;
    line(e,c,cx-12*x+1,cy-12*y+2,cx+len*x+1,cy+len*y+2,w+1.5f,0x8e020605);
    line(e,c,cx-13*x,cy-13*y,cx+len*x,cy+len*y,w,GOLD);
    line(e,c,cx-10*x-y*w/4,cy-10*y+x*w/4,cx+(len-2)*x-y*w/4,cy+(len-2)*y+x*w/4,w*.45f,PAPER);
    line(e,c,cx+12*x,cy+12*y,cx+(len-10)*x,cy+(len-10)*y,1.4f,0xff664f35);
}

static void watch(JNIEnv *e, jobject c) {
    if (digital) {
        BOOK(digits,169,225,98,PAPER);
        RULE(90,261,46,1,GOLD);
        RULE(204,261,46,1,GOLD);
        LABEL(hours<12 ? "AM" : "PM",170,268,20,GOLD);
    } else {
        blit(e,c,trim,0,0,272,272,34,57);
        LABEL(hours<12 ? "AM" : "PM",170,245,15,GOLD);
        hand(e,c,0,(hours%12)*60+minutes);
        hand(e,c,1,minutes*12);
        dot(e,c,170,193,6.5f,GOLD);
        dot(e,c,170,193,3,0xff281d16);
    }
    BOOK(date,170,356,22,PAPER);
}

static int on_air(void) {
    return enabled && frequency && (source==FM || source==AM);
}

static void station(char *buf, int band, int f) {
    if (band==FM) snprintf(buf,16,"%d.%d",f/10,f%10);
    else snprintf(buf,16,"%d",f);
}

static void arrow(JNIEnv *e, jobject c, int x, int y, int direction, int size, unsigned ink) {
    line(e,c,x-direction*size*.45f,y-size,x+direction*size*.55f,y+1,2.6f,ink);
    line(e,c,x-direction*size*.45f,y+size,x+direction*size*.55f,y-1,2.6f,ink);
}

static void now_playing(JNIEnv *e, jobject c) {
    if (pressed==RADIO_KEY) RULE(404,283,396,107,GLASS(130));
    if (on_air()) {
        char value[16];
        station(value,source,frequency);
        const int bars[]={7,13,21,10,16,6};
        for (int i=0;i<6;i++) RULE(435+6*i,335-bars[i],3,bars[i]*2,GOLD);
        LABEL(source==FM ? "FM" : "AM",511,344,24,GOLD);
        BOOK(value,611,353,51,PAPER);
        LABEL(source==FM ? "MHz" : "kHz",711,344,21,PAPER);
    } else {
        if (!enabled) blit(e,c,trim,544,272,64,64,445,302);
        else blit(e,c,trim,128,336,64,58,445,302);
        text(e,c,!enabled ? "Audio off" : source==AUX ? "AUX" : "Radio",518,346,32,PAPER,1,1);
    }
    arrow(e,c,759,335,1,9,GOLD);
}

static void split_view(JNIEnv *e, jobject c, int height) {
    jobject map = swap_global(e,0,0,&preview);
    if (map) {
        static int first=1;
        VOID(c,"drawBitmap","(" BITMAP "FF" PAINT ")V",map,0.0,0.0,0);
        if (first && height==480) {
            LOG("Map drawn 396x395 height 480");
            first = 0;
        }
    } else {
        RULE(0,0,396,395,GLASS(228));
        LABEL("Opening navigation",198,207,24,PAPER);
    }
    RULE(396,0,1,395,pressed==FULL_MAP ? GOLD : EDGE);
}

static void menu(JNIEnv *e, jobject c) {
    const char *titles[] = {"Appearance","Sound","Display","Connections","Setup","All Menus"};
    RULE(29,70,742,1,EDGE);
    RULE(29,230,742,1,EDGE);
    for(int i=0;i<6;i++) {
        int x=(2*(i%3)+1)*800/6, y=i<3 ? 141 : 301;
        if (pressed==SELECT_FINISH+i) RULE(x-129,y-66,258,149,0x1fffe6c3);
        if (i%3) RULE(x-133,y-43,1,104,EDGE);
        blit(e,c,trim,i*80,400,80,80,x-40,y-43);
        LABEL(titles[i],x,y+55,23,PAPER);
    }
}

static void choice(JNIEnv *e, jobject c, const char *name, int x, int y, int w, int chosen, int hit) {
    int left=x-w/2;
    RULE(left,y,w,65,chosen ? 0x23ffefdb : 0x0afffafa);
    if (pressed==hit) RULE(left,y,w,65,0x27ffefdb);
    if (chosen) RULE(x-31,y+61,62,3,GOLD);
    LABEL(name,x,y+41,23,chosen ? GOLD : PAPER);
}

static void appearance(JNIEnv *e, jobject c) {
    for(int i=0;i<3;i++) {
        int x=133+i*267;
        if (i==finish || pressed==FOREST+i) RULE(x-123,85,246,138,finishes[i].metal);
        blit(e,c,gallery,i*240,0,240,132,x-120,88);
        BOOK(finishes[i].name,x,260,24,i==finish ? GOLD : PAPER);
    }
    RULE(31,280,738,1,EDGE);
    LABEL("Clock face",113,344,23,PAPER);
    choice(e,c,"Analog",362,303,235,!digital,ANALOG);
    choice(e,c,"Digital",625,303,235,digital,DIGITAL);
}

static void phone_page(JNIEnv *e, jobject c) {
    blit(e,c,trim,275,0,330,272,0,89);
    text(e,c,projection ? "Open CarPlay" : "Connect iPhone",343,150,38,PAPER,1,1);
    text(e,c,projection ? "Phone projection is available." : "Connect your iPhone to the",345,199,23,SILVER,0,1);
    if (!projection) text(e,c,"USB port in the console.",345,232,23,SILVER,0,1);
    int hit=projection ? PROJECTION : CARPLAY_SETTINGS;
    RULE(345,271,396,74,pressed==hit ? 0x44fff0cc : 0x1cfff0cc);
    RULE(345,271,3,74,GOLD);
    text(e,c,projection ? "Continue" : "CarPlay settings",372,316,23,GOLD,0,1);
    arrow(e,c,710,308,1,9,GOLD);
}

static void radio_bar(JNIEnv *e, jobject c) {
    choice(e,c,"FM",102,308,155,on_air() && source==FM,FM_KEY);
    choice(e,c,"AM",273,308,158,on_air() && source==AM,AM_KEY);
    choice(e,c,page==FAVORITES ? "Dial" : "Favorites",470,308,194,page==FAVORITES,BANK);
    choice(e,c,"Tuner",680,308,179,0,STOCK_TUNER);
    arrow(e,c,748,339,1,7,GOLD);
}

static void memory_page(JNIEnv *e, jobject c) {
    for(int i=0;i<6;i++) {
        int x=133+267*(i%3), y=120+92*(i/3);
        struct Station s=favorites[i];
        int active=on_air() && s.band==source && s.value==frequency;
        RULE(x-116,y-39,232,77,pressed==SLOT1+i || active ? 0x27ffeacc : 0x0fffffff);
        if (s.value) {
            char value[16];
            station(value,s.band,s.value);
            LABEL(s.band==FM ? "FM" : "AM",x-70,y+7,20,GOLD);
            BOOK(value,x+28,y+12,36,active ? GOLD : PAPER);
            if (active) RULE(x-22,y+35,44,3,GOLD);
        } else LABEL(on_air() ? "+  Save" : "Empty",x,y+7,21,SILVER);
    }
    const char *hint=notice ? "Station saved for this session" :
        on_air() ? "Tap to recall     /     Hold to replace with the current station" :
                   "Select a band or choose a saved station";
    LABEL(hint,400,286,19,SILVER);
    radio_bar(e,c);
}

static void radio_page(JNIEnv *e, jobject c) {
    int fm=source==FM;
    if (on_air()) {
        int f=drag ? drag : frequency;
        char value[16];
        station(value,source,f);
        BOOK(value,399,160,83,drag ? GOLD : PAPER);
        LABEL(fm ? "MHz" : "kHz",552,152,23,GOLD);
        arrow(e,c,124,129,-1,17,pressed==LOWER ? PAPER : GOLD);
        arrow(e,c,676,129,1,17,pressed==HIGHER ? PAPER : GOLD);
        // Align the numbered scale with actual North American channel centers.
        int min=dial_value(fm,TUNE_LEFT), max=dial_value(fm,TUNE_RIGHT);
        float scale=(float)(TUNE_RIGHT-TUNE_LEFT)/(max-min);
        RULE(TUNE_LEFT,250,TUNE_RIGHT-TUNE_LEFT,1,EDGE);
        for(int tick=min;tick<=max;tick+=fm ? 2 : 10) {
            int major=(tick-min)% (fm ? 20 : 100)==0;
            int h=major ? 32 : (tick-min)%(fm ? 10 : 50)==0 ? 22 : 11;
            float x=TUNE_LEFT+scale*(tick-min);
            RULE(x,250-h,major ? 2 : 1,h,tick<=f ? GOLD : SILVER);
            if(major && (fm || (tick-min)%200==0)) {
                station(value,source,tick);
                LABEL(value,x,279,18,SILVER);
            }
        }
        int x=TUNE_LEFT+(int)(scale*(f-min)+.5f);
        RULE(x-3,203,7,49,GLASS(255));
        RULE(x-1,201,3,52,GOLD);
        dot(e,c,x,202,5,GOLD);
    } else {
        BOOK(!enabled ? "Audio off" : source==AUX ? "AUX" : "Radio",400,171,55,PAPER);
        LABEL("Select FM, AM or a favorite",400,234,24,SILVER);
    }
    radio_bar(e,c);
}

void Java_lab_Panel_onDraw(JNIEnv *e, jobject view, jobject c) {
    methods(e,c);
    if (!landscape || !trim || !gallery) {
        LOG("Incomplete artwork");
        VOID(c,"drawColor","(I)V",GLASS(255));
        LABEL("Rebuild Birch Home",400,245,28,PAPER);
        return;
    }
    int height=INT(view,"getHeight","()I");
    if (height!=480) VOID(c,"translate","(FF)V",0.0,(float)(height-480));
    blit(e,c,landscape,0,0,800,480,0,0);
    if (page!=SCENIC && page!=SPLIT) RULE(0,0,800,DOCK,GLASS(page==TUNER ? 218 : 202));
    if (height==480) header(e,c);
    switch(page) {
        case SCENIC: watch(e,c); now_playing(e,c); break;
        case SPLIT: split_view(e,c,height); now_playing(e,c); break;
        case MENU: menu(e,c); break;
        case PHONE: phone_page(e,c); break;
        case FINISHES: appearance(e,c); break;
        case TUNER: radio_page(e,c); break;
        case FAVORITES: memory_page(e,c); break;
    }
    dock(e,c);
}

static void open_app(JNIEnv *e, jobject ctx, const char *pkg, const char *activity, const char *action) {
    jobject intent = intent_for(e, pkg, activity, action ? action : "android.intent.action.MAIN");
    if (!action) CALL(intent, "addCategory", "(" STRING ")" INTENT, STR("android.intent.category.LAUNCHER"));
    /* NEW_TASK and NO_ANIMATION. Keep normal task history in Android. */
    CALL(intent, "addFlags", "(I)" INTENT, 0x10010000);
    VOID(ctx, "startActivity", "(" INTENT ")V", intent);
    if ((*e)->ExceptionCheck(e)) {
        (*e)->ExceptionClear(e);
        LOG("Unavailable app %s",activity);
    } else VOID(ctx, "overridePendingTransition", "(II)V", 0, 0);
}


/* The same frequency request consumed by the standard NA radio app.
 * A release sends one channel. The readout thereafter comes exclusively
 * from the receiver's widget broadcasts, even on a failed request. */
static void tune(JNIEnv *e, jobject ctx, int band, int f) {
    int fm=band==FM;
    // -1 asks for the band's last station. Option 2 leaves the UI in Birch.
    if (f!=-1 && (f<dial_value(fm,TUNE_LEFT) || f>dial_value(fm,TUNE_RIGHT))) return;
    jobject intent=intent_for(e,RADIO,RADIO ".NaRadioBroadcastReceiver",
                              "android.intent.action.VIT_NOTI_AV_RADIO_SET_FREQUENCY");
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value1"),fm ? 1 : 2);
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value2"),fm && f!=-1 ? 100*f : f);
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value3"),2);
    VOID(ctx,"sendBroadcast","(" INTENT ")V",intent);
    LOG("Tune requested %s %d",fm ? "FM" : "AM",f);
}

#define PREFS "com.android.settings"
static void select_key(JNIEnv *e, jobject ctx, int hit, int held) {
    LOG("Tap %d",hit);
    if (hit>=SLOT1 && hit<=SLOT6) {
        struct Station *s=&favorites[hit-SLOT1];
        if (on_air() && (held || !s->value)) {
            *s=(struct Station){source,frequency};
            LOG("Saved %d %d",hit-SLOT1+1,frequency);
            notice=1;
        } else if (s->value) {
            show_page(TUNER);
            tune(e,ctx,s->band,s->value);
        }
        return;
    }
    switch(hit) {
        case HOME_KEY: show_page(SCENIC); break;
        case MAP_KEY: show_page(SPLIT); break;
        case RADIO_KEY: show_page(TUNER); break;
        case MENU_KEY: show_page(MENU); break;
        case PHONE_KEY: show_page(PHONE); break;
        case SELECT_FINISH: show_page(FINISHES); break;
        case NEXT_FINISH: case FOREST: case WALNUT: case EMERALD:
            finish = hit==NEXT_FINISH ? (finish+1)%3 : hit-FOREST;
            load_material(e,finishes[finish].name);
            break;
        case SWAP_CLOCK: case ANALOG: case DIGITAL:
            digital = hit==SWAP_CLOCK ? !digital : hit==DIGITAL;
            LOG("Digital %d",digital);
            break;
        case FULL_MAP: open_app(e,ctx,NAV,NAV ".NaviApp",0); break;
        case STOCK_TUNER: open_app(e,ctx,RADIO,RADIO ".RadioMainActivity",0); break;
        case FM_KEY: case AM_KEY:
            show_page(TUNER);
            tune(e,ctx,hit==FM_KEY ? FM : AM,-1);
            break;
        case BANK: show_page(page==FAVORITES ? TUNER : FAVORITES); break;
        case HIGHER: case LOWER: tune(e,ctx,source,step_frequency(source==FM,frequency,hit==HIGHER)); break;
        case SCALE: if (drag_band==source) tune(e,ctx,source,drag); break;
        case ALL_APPS: open_app(e,ctx,"com.hkmc.system.app.allmenu","com.hkmc.system.app.allmenu.ApplicationMenu",0); break;
        case CLIMATE_KEY: open_app(e,ctx,CLIMATE,CLIMATE ".UIClimate",0); break;
        case SETUP: open_app(e,ctx,PREFS,PREFS ".Settings","android.settings.SETTINGS"); break;
        case SOUND: open_app(e,ctx,PREFS,PREFS ".SoundSetting","android.settings.SOUND_SETTINGS"); break;
        case DISPLAY: open_app(e,ctx,PREFS,PREFS ".DisplaySetting","com.android.settings.DISPLAY_SETTINGS"); break;
        case CONNECTIONS: open_app(e,ctx,PREFS,PREFS ".ConnectivitySetting","android.settings.CONNECTIVITY_SETTINGS"); break;
        case CARPLAY_SETTINGS: open_app(e,ctx,PREFS,PREFS ".CarPlaySetting",0); break;
        case PROJECTION:
            if (projection) open_app(e,ctx,"com.hkmc.dipo","com.hkmc.dipo.DiPOMainActivity",0);
            break;
    }
}

void ACT(onNewIntent)(JNIEnv *e, jobject activity, jobject intent) {
    jclass base=CLASS("android/app/Activity");
    J(CallNonvirtualVoidMethod,activity,base,J(GetMethodID,base,"onNewIntent","(" INTENT ")V"),intent);
    show_page(SCENIC);
    update(e,panel);
}

void ACT(onBackPressed)(JNIEnv *e, jobject activity) {
    (void)activity;
    show_page(page==FINISHES ? MENU : page==FAVORITES ? TUNER : SCENIC);
    update(e,panel);
}

jboolean Java_lab_Panel_onTouchEvent(JNIEnv *e, jobject view, jobject motion) {
    int action=INT(motion,"getAction","()I");
    int x=J(CallFloatMethod,motion,method(e,motion,"getX","()F"));
    int y=J(CallFloatMethod,motion,method(e,motion,"getY","()F"))+480-INT(view,"getHeight","()I");
    int hit=target(page,x,y,on_air(),projection);
    int old=pressed, previous=drag;
    if (action==0) {
        pressed=hit;
        drag_band=source;
    }
    if ((action!=0 && action!=1 && action!=2) || pressed!=hit) pressed=IDLE;
    drag=pressed==SCALE && source==drag_band ? dial_value(source==FM,x) : 0;
    if (action==1 && pressed!=IDLE) {
        pressed=IDLE;
        jlong held=J(CallLongMethod,motion,method(e,motion,"getEventTime","()J")) -
                   J(CallLongMethod,motion,method(e,motion,"getDownTime","()J"));
        select_key(e,CALL(view,"getContext","()Landroid/content/Context;"),hit,held>=700);
        drag=0;
    }
    if (previous!=drag || old!=pressed) update(e,view);
    return JNI_TRUE;
}
