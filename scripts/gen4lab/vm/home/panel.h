/* Birch Home. The landscape, watch case and icons are rendered once by
 * Scenery.java. Android draws all text, hands, state and touch feedback. */

static struct Illumination display_light;
static int night;
#define PAPER (night ? 0xffddd9cd : 0xfffffbef)
#define SILVER (night ? 0xffbcc1ba : 0xffe1e5dc)
#define EDGE (night ? 0x38fff2cb : 0x47fff2cb)
static const struct Finish {
    const char *name;
    unsigned metal, glass, lamp, shade;
} finishes[] = {
    {"Forest",  0xfff1cd8e, 0xff071d16, 0xffd6bf93, 0xff071418},
    {"Walnut",  0xffffc088, 0xff231212, 0xffeaaa76, 0xff1b1010}
};
#include "canvas.h"
static struct Driver driver;
static struct Edit draft;
static int profile_ready, profile_fd=-1, profile_error;
static int drag, drag_band, notice, rotary, interactive;
static int strip_source;
static struct Trail trail;
static unsigned glide, hint_time;
static int glide_from, glide_to, hint;
static struct Level level={10,0};
enum { LEVEL_HINT=1, SOURCE_HINT, LINK_HINT, QUIETER_HINT, MUTE_HINT, LOUDER_HINT };
#define FINISH (finishes[driver.finish])
#define GOLD (night ? FINISH.lamp : FINISH.metal)
#define GLASS(a) (((night ? FINISH.shade : FINISH.glass) & 0x00ffffff) | ((unsigned)(a)<<24))

static void read_driver(void) {
    if(profile_ready) return;
    unsigned char data[RECORD_SIZE];
    int fd=open("/birch/profile",0);
    if(fd<0 || read(fd,data,sizeof(data))!=RECORD_SIZE || !decode_driver(&driver,data)) {
        LOG("Profile read failed");
        profile_error=1;
    }
    if(fd>=0) close(fd);
    demo=access("/birch/demo",4)==0;
    profile_ready=1;
    int count=0;
    for(int i=0;i<6;i++) if(driver.favorites[i].value) count++;
    LOG("Driver loaded finish=%d digital=%d carplay=%d favorites=%d demo=%d",
        driver.finish,driver.digital,driver.carplay,count,demo);
}

static void save_driver(void) {
    unsigned char data[RECORD_SIZE];
    // A fixed, nonblocking update to the disposable board's output port.
    if(profile_fd<0) profile_fd=open("/dev/vport0p7",1|04000);
    if(profile_fd<0 || !encode_driver(&driver,data) || write(profile_fd,data,sizeof(data))!=RECORD_SIZE) {
        profile_error=1;
        LOG("Profile write failed");
        if(profile_fd>=0) close(profile_fd);
        profile_fd=-1;
        return;
    }
    profile_error=0;
    LOG("Driver saved");
}

static void display_page(int next) {
    int a=dock_index(page,driver.carplay), b=dock_index(next,driver.carplay);
    if(interactive && a>=0 && b>=0 && a!=b) {
        unsigned now=uptime();
        glide_from=glide ? position(glide_from,glide_to,now-glide) : (2*a+1)*800/12;
        glide_to=(2*b+1)*800/12;
        glide=now;
    } else if(b<0) glide=0;
    if(page!=next) rotary=0;
    page=next;
    notice=0;
    LOG("Page %d",page);
}

static void show_page(int next) {
    visit(&trail,page,next);
    display_page(next);
}

static void init_panel(JNIEnv *e) {
    int first_launch=!profile_ready;
    read_driver();
    load_resources(e);
    load_material(e,driver.finish);
    warm_materials(e);
    int split=access("/birch/split",4)==0;
    unsigned char slot=0;
    if(!first_launch) { display_page(page); return; }
    int fd=open("/dev/birch/start",0);
    if(fd>=0) {
        if(read(fd,&slot,1)!=1 || slot>5) slot=0;
        close(fd);
    }
    show_page(split ? SPLIT : slot==PHONE && !driver.carplay ? MEDIA_PAGE : slot);
}

static void arrow(JNIEnv *,jobject,int,int,int,int,unsigned);
static void header(JNIEnv *e, jobject c) {
    if(page==SCENIC) {
        blit(e,c,trim,416,0,88,64,18,1);
        LABEL("G E N E S I S",189,41,23,PAPER);
    } else if(page!=SPLIT) {
        const char *titles[PAGE_COUNT]={"","","Radio","Apple CarPlay","Climate","Menu",
            "Personalize","Favorites","Media","Sound","Display","Connections","System","Apps","Audio preview"};
        if(submenu(page)) {
            if(pressed==BACK_KEY) RULE(6,3,66,61,0x28fffaeb);
            arrow(e,c,41,34,-1,13,GOLD);
            RULE(76,20,1,28,EDGE);
        }
        text(e,c,titles[page],submenu(page) ? 99 : 33,46,33,PAPER,1,1);
        if(demo && (page==CABIN || page==MEDIA_PAGE || page==TUNER || page==PHONE)) {
            RULE(307,14,111,38,pressed==PREVIEW ? 0x49fff8eb : 0x24fff8eb);
            LABEL("Preview",362,40,20,GOLD);
        }
    }
    if(pressed==NEXT_FINISH) RULE(447,4,167,57,GLASS(178));
    blit(e,c,trim,448,272,32,32,464,17);
    LABEL(finishes[driver.finish].name,554,41,21,PAPER);
    RULE(626,19,1,28,0x78ffffff);
    if(page==SCENIC) {
        for(int i=0;i<FINISH_COUNT;i++) {
            int x=673+i*81;
            if(driver.finish==i || pressed==FOREST+i) {
                dot(e,c,x,33,21,pressed==FOREST+i ? PAPER : GOLD);
                dot(e,c,x,33,19,GLASS(255));
            }
            blit(e,c,trim,420+i*38,72,36,36,x-18,15);
        }
    } else LABEL(clock_text,710,43,26,PAPER);
}

static void dock(JNIEnv *e, jobject c, int only) {
    const char *names[]={"Home","Map","Radio",driver.carplay ? "CarPlay" : "Media","Climate","Menu"};
    int active=dock_index(page,driver.carplay);
    for(int i=0;i<6;i++) {
        if(only>=0 && i!=only) continue;
        int x=(2*i+1)*800/12;
        int lit=i==active || pressed==HOME_KEY+i;
        if(lit) {
            RULE(x-65,396,130,84,pressed==HOME_KEY+i ? 0x30ffedd2 : 0x0ffff1d0);
            RULE(x-41,395,82,3,GOLD);
        }
        int icon=i==3 && !driver.carplay ? 6 : i;
        blit(e,c,trim,32*(icon+(lit ? 7 : 0)),272,32,32,x-16,409);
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
    if(pressed==SWAP_CLOCK) RULE(12,68,313,305,0x26ffefd9);
    if (driver.digital) {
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
    return audio.enabled && audio.frequency && (audio.source==FM || audio.source==AM);
}

static void station(char *buf, int band, int f) {
    if (band==FM) snprintf(buf,16,"%d.%d",f/10,f%10);
    else snprintf(buf,16,"%d",f);
}

static void arrow(JNIEnv *e, jobject c, int x, int y, int direction, int size, unsigned ink) {
    line(e,c,x-direction*size*.45f,y-size,x+direction*size*.55f,y+1,2.6f,ink);
    line(e,c,x-direction*size*.45f,y+size,x+direction*size*.55f,y-1,2.6f,ink);
}

// Bound long phone labels to the available width. Elide at a character
// boundary and preserve both halves of a modified UTF-8 surrogate pair.
static void track_line(JNIEnv *e,jobject c,const char *value,int x,int y,int w,int size,unsigned ink,int book) {
    char buf[168];
    int n=snprintf(buf,sizeof(buf),"%s",value);
    if(n<0 || n>159) return;
    jobject prev=J(CallObjectMethod,paint,typeface,book ? serif : sans);
    if(prev) J(DeleteLocalRef,prev);
    J(CallVoidMethod,paint,size_id,(float)size);
    for(;;) {
        jstring s=STR(buf);
        float span=J(CallFloatMethod,paint,measure_id,s);
        J(DeleteLocalRef,s);
        if(span<=w || !n) break;
        do { n--; } while(n && (buf[n]&0xc0)==0x80);
        if(n>=3 && (unsigned char)buf[n]==0xed && (unsigned char)buf[n+1]>=0xb0) n-=3;
        snprintf(buf+n,5,"...");
    }
    text(e,c,buf,x,y,size,ink,book,1);
}

static const char *track_name(void) {
    static const char *samples[]={"Evergreen","The long way home","Still water"};
    if(demo) return samples[now_track];
    return title_text[0] ? title_text : input==BT_AUDIO ? "Bluetooth audio" : "USB audio";
}
static int media_active(void) {
    return audio.enabled && (audio.source==AUX || audio.source==BT || audio.source==USB);
}

static void now_playing(JNIEnv *e, jobject c) {
    if(pressed==PLAYING) RULE(404,283,396,107,GLASS(130));
    int joining=audio.connecting && !audio.enabled && !audio.pending;
    if(audio.call || (audio.projection && audio.source==BT) || audio.recover || audio.pending || joining) {
        const char *hint=audio.call ? "Hands-free audio" : audio.projection ? "Apple CarPlay" :
            joining ? "Connecting phone" : audio.recover ? "Waiting for phone" :
            radio_band(audio.pending) ? "Tuning radio" : "Switching source";
        track_line(e,c,hint,431,350,300,30,PAPER,1);
    } else if(on_air()) {
        char value[16];
        station(value,audio.source,audio.frequency);
        const int bars[]={7,13,21,10,16,6};
        for(int i=0;i<6;i++) RULE(435+6*i,335-bars[i],3,bars[i]*2,GOLD);
        LABEL(audio.source==FM ? "FM" : "AM",511,344,24,GOLD);
        BOOK(value,611,353,51,PAPER);
        LABEL(audio.source==FM ? "MHz" : "kHz",711,344,21,PAPER);
    } else {
        blit(e,c,trim,416,272,32,32,432,320);
        int active=media_active();
        const char *label=active ? audio.source==AUX ? "AUX" : audio.source==USB ? "USB audio" : "Bluetooth audio" :
                          audio.projection ? "Apple CarPlay" : "Bluetooth audio";
        int meta=active && audio.source!=AUX && (demo || title_text[0]);
        track_line(e,c,meta ? (demo ? track_name() : title_text) : label,485,330,253,29,PAPER,1);
        const char *detail=demo && active ? "Preview audio" : meta ? label : active ? "Audio on" : audio.projection ? "Open projection" :
                           audio.available ? audio.enabled ? "Connected" : "Connected   /   Audio off" :
                           audio.enabled ? "Open media" : "Audio off";
        track_line(e,c,detail,486,360,250,19,GOLD,0);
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
    if (pressed==FULL_MAP) RULE(0,0,396,395,0x20fff2cf);
    RULE(396,0,1,395,pressed==FULL_MAP ? GOLD : EDGE);
}

#include "pages.h"
#include "map_audio.h"

static void radio_bar(JNIEnv *e, jobject c) {
    int shown=radio_band(audio.pending) ? audio.pending : on_air() ? audio.source : NONE;
    choice(e,c,"FM",102,308,155,shown==FM,FM_KEY);
    choice(e,c,"AM",273,308,158,shown==AM,AM_KEY);
    choice(e,c,page==FAVORITES ? "Dial" : "Favorites",470,308,194,page==FAVORITES,BANK);
    choice(e,c,"Tuner",680,308,179,0,STOCK_TUNER);
    arrow(e,c,748,339,1,7,GOLD);
}

static void memory_page(JNIEnv *e, jobject c) {
    RULE(334,8,96,51,pressed==EDIT_FAVORITES ? 0x37fff3df : 0x16fff3df);
    LABEL(draft.open ? "Done" : "Edit",382,41,21,GOLD);
    for(int i=0;i<6;i++) {
        int x=133+267*(i%3), y=120+92*(i/3);
        struct Station s=draft.open ? draft.slots[i] : driver.favorites[i];
        int active=draft.open ? draft.selected==i+1 : on_air() && s.band==audio.source && s.value==audio.frequency;
        RULE(x-116,y-39,232,77,pressed==SLOT1+i || active ? 0x27ffeacc : 0x0fffffff);
        if (s.value) {
            char value[16];
            station(value,s.band,s.value);
            LABEL(s.band==FM ? "FM" : "AM",x-70,y+7,20,GOLD);
            BOOK(value,x+28,y+12,36,active ? GOLD : PAPER);
            if (active) RULE(x-22,y+35,44,3,GOLD);
        } else LABEL(draft.open ? draft.selected ? "Move here" : "Empty" :
                     on_air() ? "+  Save" : "Empty",x,y+7,21,SILVER);
    }
    if(draft.open) {
        LABEL(draft.selected ? "Choose a position to swap or move this favorite" :
              "Choose a favorite to move or remove",400,286,19,SILVER);
        choice(e,c,"Cancel",207,308,350,0,CANCEL_EDIT);
        if(draft.selected) choice(e,c,"Remove",593,308,350,0,REMOVE_STATION);
        else LABEL("Remove",593,349,23,0x73f8f5ea);
        return;
    }
    const char *hint=notice ? "Station saved to your favorites" :
        on_air() ? "Tap to recall     /     Hold to replace with the current station" :
                   "Select a band or choose a saved station";
    LABEL(hint,400,286,19,SILVER);
    radio_bar(e,c);
}

static void radio_page(JNIEnv *e, jobject c) {
    int pending=radio_band(audio.pending);
    int band=pending ? audio.pending : audio.source;
    int fm=band==FM;
    int value_now=dial_preview(&audio);
    if(audio.call || (pending && !value_now)) {
        BOOK(audio.call ? "Hands-free audio" : audio.pending==FM ? "Tuning FM" : "Tuning AM",400,179,48,PAPER);
        LABEL(audio.call ? "Radio controls on hold" : "Waiting for the tuner",400,237,23,GOLD);
    } else if (pending || on_air()) {
        int f=drag ? drag : value_now;
        char value[16];
        station(value,band,f);
        BOOK(value,399,160,83,drag || pending ? GOLD : PAPER);
        if(pending) LABEL("Tuning",399,192,19,GOLD);
        LABEL(fm ? "MHz" : "kHz",552,152,23,GOLD);
        if(pressed==LOWER || pressed==HIGHER) dot(e,c,pressed==LOWER ? 124 : 676,129,37,0x28fff2cf);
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
                station(value,band,tick);
                LABEL(value,x,279,18,SILVER);
            }
        }
        int x=TUNE_LEFT+(int)(scale*(f-min)+.5f);
        RULE(x-3,203,7,49,GLASS(255));
        RULE(x-1,201,3,52,GOLD);
        dot(e,c,x,202,5,GOLD);
    } else {
        BOOK(!audio.enabled ? "Audio off" : audio.source==AUX ? "AUX" : "Radio",400,171,55,PAPER);
        LABEL("Select FM, AM or a favorite",400,234,24,SILVER);
    }
    if(radio_band(audio.failed) && !audio.call) LABEL("Tune failed",demo ? 222 : 362,41,20,GOLD);
    radio_bar(e,c);
}

static void indicate(int what) {
    hint_time=uptime();
    hint=what;
}

static void motion(JNIEnv *e,jobject view,jobject c) {
    unsigned now=uptime();
    if(glide && !pressed && now-glide<TRAVEL_MS) {
        int x=position(glide_from,glide_to,now-glide);
        if(page!=SPLIT || x-42>=397) {
            RULE(x-42,391,84,4,GLASS(172));
            RULE(x-40,392,80,2,GOLD);
            RULE(x-14,392,28,2,PAPER);
        }
        VOID(view,"postInvalidateDelayed","(JIIII)V",(jlong)20,page==SPLIT ? 397 : 0,390,800,395);
    } else glide=0;
}
static void details(JNIEnv *e,jobject c) {
    if(rotary && choices(page)) {
        struct Focus box=location(page,trail.cursor[page]);
        int l=box.x-box.w/2,r=l+box.w,t=box.y-box.h/2,b=t+box.h;
        RULE(l,t,box.w,box.h,0x10fff5ce);
        RULE(l,t,box.w,2,GOLD);
        RULE(l,b-2,box.w,2,GOLD);
        RULE(l,t,2,box.h,GOLD);
        RULE(r-2,t,2,box.h,GOLD);
    }
    if(!hint) return;
    if(uptime()-hint_time>=1050) { hint=0; return; }
    // A temporary readout never moves or disables the main controls.
    int compact=page==SPLIT;
    int left=compact ? 397 : 0;
    RULE(left,0,800-left,68,GLASS(255));
    RULE(left,67,800-left,1,EDGE);
    if(hint>=QUIETER_HINT) {
        const char *action=hint==MUTE_HINT ? "Mute key" : hint==LOUDER_HINT ? "Volume up" : "Volume down";
        LABEL(action,compact ? 600 : 400,44,25,GOLD);
    } else if(hint==LEVEL_HINT) {
        char number[8];
        snprintf(number,sizeof(number),"%d",level.value);
        LABEL(compact ? "Preview" : "Preview volume",compact ? 463 : 114,43,compact ? 19 : 22,PAPER);
        for(int i=0;i<35;i++)
            RULE(compact ? 520+i*5 : 231+i*13,26,compact ? 3 : 9,17,!level.muted && i<level.value ? GOLD : EDGE);
        LABEL(level.muted ? "Muted" : number,742,44,level.muted ? 21 : 28,GOLD);
    } else {
        int route=audio.pending ? audio.pending : audio.source;
        const char *label=hint==LINK_HINT ? "Bluetooth" : audio.call ? "Hands-free" :
                          audio.projection ? "CarPlay" : route==FM ? "FM" : route==AM ? "AM" :
                          route==USB ? "USB" : route==AUX ? "AUX" : "Bluetooth";
        char frequency[16];
        int value=dial_preview(&audio);
        if(radio_band(route) && value) station(frequency,route,value);
        const char *value_text=hint==LINK_HINT ? "Waiting for phone" : suspended(&audio) ? "Audio controls on hold" :
            radio_band(route) ? value ? frequency : "Tuning" : audio.pending ? "Switching source" :
            route==AUX ? "Auxiliary input" : route==NONE ? "Select an audio source" : track_name();
        LABEL(label,compact ? 469 : 112,43,compact ? 20 : 22,GOLD);
        RULE(compact ? 538 : 214,17,1,34,EDGE);
        track_line(e,c,value_text,compact ? 553 : 238,44,compact ? 232 : 520,compact ? 22 : 27,PAPER,1);
        if(audio.pending) RULE(left,66,800-left,2,GOLD);
    }
}

// Keep the G45 preview at native scale. Its arrow now lands at (400,319),
// within a pixel of the full map. No scaled roads or cached controls.
static void navigation_frame(JNIEnv *e,jobject c) {
    jobject map=swap_global(e,0,0,&preview);
    RULE(0,0,800,480,GLASS(116));
    blit(e,c,trim,416,0,88,64,18,0);
    BOOK("Navigation",400,39,27,PAPER);
    LABEL(clock_text,710,42,23,PAPER);
    // The virtual display recognizes only this inset double rule.
    unsigned edge=night ? 0xffceaa73 : 0xffffcf8c;
    RULE(199,54,402,401,edge);
    RULE(200,55,400,399,GLASS(255));
    if(map) VOID(c,"drawBitmap","(" BITMAP "FF" PAINT ")V",map,202.0,57.0,0);
    else LABEL("Opening navigation",400,255,24,PAPER);
}

void Java_lab_Panel_onDraw(JNIEnv *e, jobject view, jobject c) {
    methods(e,c);
    pthread_mutex_lock(&mutex);
    // Preview updates may invalidate the left pane only while it is there.
    map_visible=page==SPLIT && !opening_map;
    display_light=lighting;
    pthread_mutex_unlock(&mutex);
    night=dark(display_light);
    jobject landscape=night ? current_material.night : current_material.art;
    if (!landscape || !trim || !cabin) {
        LOG("Incomplete artwork");
        VOID(c,"drawColor","(I)V",GLASS(255));
        LABEL("Rebuild Birch Home",400,245,28,PAPER);
        return;
    }
    int height=INT(view,"getHeight","()I");
    if (height!=480) VOID(c,"translate","(FF)V",0.0,(float)(height-480));
    // A new gesture can merge with a scheduled redraw. Trust the Canvas
    // clip, never a remembered assumption about which region is dirty.
    // blit() reuses the source Rect. Read all four edges before it changes.
    int top=0,l=0,r=800,bottom=480;
    if(height==480 && J(CallBooleanMethod,c,clip_id,src)) {
        top=J(GetIntField,src,top_id);
        l=J(GetIntField,src,left_id);
        r=J(GetIntField,src,right_id);
        bottom=J(GetIntField,src,bottom_id);
    }
    blit(e,c,landscape,0,0,800,480,0,0);
    if(opening_map) {
        navigation_frame(e,c);
        return;
    }
    if(page==SPLIT && r<=MAP_WIDTH && bottom<=DOCK && !profile_error) {
        static int clipped;
        split_view(e,c,height);
        if(!clipped) { LOG("Map redraw clipped 396x395"); clipped=1; }
        return;
    }
    if(top>=DOCK) {
        int slot=pressed-HOME_KEY;
        dock(e,c,slot>=0 && slot<6 && l>=slot*800/6 && r<=(slot+1)*800/6 ? slot : -1);
        return;
    }
    if (page!=SCENIC && page!=SPLIT) RULE(0,0,800,DOCK,GLASS(page==TUNER ? 218 : 202));
    if(page==TUNER && top>=308 && bottom<=373) {
        radio_bar(e,c);
        return;
    }
    if (height==480 && top>=390 && bottom<=DOCK && page!=SPLIT) {
        motion(e,view,c);
        return;
    }
    if (height==480) header(e,c);
    switch(page) {
        case SCENIC: watch(e,c); now_playing(e,c); break;
        case SPLIT:
            if(l<=MAP_WIDTH) split_view(e,c,height);
            map_audio(e,c);
            break;
        case MENU: case APPS: menu(e,c); break;
        case SOUND_PAGE: case DISPLAY_PAGE: case LINKS_PAGE: case SYSTEM_PAGE: settings_page(e,c); break;
        case CABIN: climate_page(e,c); break;
        case MEDIA_PAGE: media_page(e,c); break;
        case SIMULATOR: preview_page(e,c); break;
        case PHONE: phone_page(e,c); break;
        case FINISHES: appearance(e,c); break;
        case TUNER: radio_page(e,c); break;
        case FAVORITES: memory_page(e,c); break;
    }
    if(height==480) {
        motion(e,view,c);
        details(e,c);
    }
    if(profile_error) {
        RULE(0,0,800,68,GLASS(255));
        LABEL("Unable to save preferences",400,44,24,PAPER);
    }
    if(bottom>DOCK) dock(e,c,-1);
    static int last_light=-1;
    if(height==480 && !l && !top && r==800 && bottom==480 && last_light!=night) {
        LOG("Light drawn %s",night ? "night" : "day");
        last_light=night;
    }
    static int first=1;
    if(first) { first=0; LOG("Startup drawn %u",uptime()); }
}

static int open_app(JNIEnv *e, jobject ctx, const char *pkg, const char *activity, const char *action) {
    jobject intent = intent_for(e, pkg, activity, action ? action : "android.intent.action.MAIN");
    if (!action) CALL(intent, "addCategory", "(" STRING ")" INTENT, STR("android.intent.category.LAUNCHER"));
    /* NEW_TASK and NO_ANIMATION. Keep normal task history in Android. */
    CALL(intent, "addFlags", "(I)" INTENT, 0x10010000);
    VOID(ctx, "startActivity", "(" INTENT ")V", intent);
    if ((*e)->ExceptionCheck(e)) {
        (*e)->ExceptionClear(e);
        LOG("Unavailable app %s",activity);
        return 0;
    }
    VOID(ctx, "overridePendingTransition", "(II)V", 0, 0);
    return 1;
}

void Java_lab_Panel_run(JNIEnv *e,jobject view) {
    if(!opening_map || !panel || !J(IsSameObject,view,panel)) return;
    if(opening_map==MAP_QUEUED) {
        opening_map=MAP_OPENING;
        jobject ctx=CALL(view,"getContext","()Landroid/content/Context;");
        // onPause cancels this callback. Recover control if Android
        // accepts the intent but never takes over the window.
        if(open_app(e,ctx,NAV,NAV ".NaviApp",0) &&
           J(CallBooleanMethod,view,method(e,view,"postDelayed","(" RUNNABLE "J)Z"),view,(jlong)1500))
            return;
    }
    opening_map=MAP_IDLE;
    update(e,view);
}

/* When FM/AM is already active the E543 receiver would synchronously
 * write lastmode twice around the same service request.
 * The service owns its own save, audio focus, route and widget update.
 * Use the receiver for power-up, changing sources and specific channels. */
static int switch_band(JNIEnv *e,jobject ctx,int fm) {
    jobject request=intent_for(e,RADIO,RADIO ".RadioAppService",0);
    CALL(request,"putExtra","(" STRING "I)" INTENT,STR("wakeupreason"),2);
    CALL(request,"putExtra","(" STRING "I)" INTENT,STR("wakeupmode"),fm ? 354 : 356);
    CALL(request,"putExtra","(" STRING "I)" INTENT,STR("wakeupoption"),2);
    CALL(request,"putExtra","(" STRING "I)" INTENT,STR("wakeupfrequency"),-1);
    jobject result=CALL(ctx,"startService","(" INTENT ")Landroid/content/ComponentName;",request);
    if(!(*e)->ExceptionCheck(e)) return result!=0;
    (*e)->ExceptionClear(e);
    return 0;
}

/* The same frequency request consumed by the standard NA radio app.
 * A release sends one channel. The readout thereafter comes exclusively
 * from the receiver's widget broadcasts, even on a failed request. */
static void tune(JNIEnv *e, jobject ctx, int band, int f) {
    int fm=band==FM;
    // -1 asks for the band's last station. Option 2 leaves the UI in Birch.
    if (f!=-1 && (f<dial_value(fm,TUNE_LEFT) || f>dial_value(fm,TUNE_RIGHT))) return;
    int warm=warm_band(&audio,band,f);
    if(!begin_source(&audio,band,f)) return;
    deadline(e);
    if(warm && switch_band(e,ctx,fm)) {
        LOG("Tune requested %s -1 service",fm ? "FM" : "AM");
        return;
    }
    jobject intent=intent_for(e,RADIO,RADIO ".NaRadioBroadcastReceiver",
                              "android.intent.action.VIT_NOTI_AV_RADIO_SET_FREQUENCY");
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value1"),fm ? 1 : 2);
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value2"),fm && f!=-1 ? 100*f : f);
    CALL(intent,"putExtra","(" STRING "I)" INTENT,STR("Value3"),2);
    VOID(ctx,"sendBroadcast","(" INTENT ")V",intent);
    LOG("Tune requested %s %d",fm ? "FM" : "AM",f);
}

#define PREFS "com.android.settings"
static void back_page(void) {
    if(page==FAVORITES && draft.open) { draft.open=0; return; }
    display_page(pop_page(&trail));
}

static void preview_phone(JNIEnv *e, jobject ctx) {
    if(demo && !demo_ready) {
        demo_ready=1;
        link_changed(e,ctx,0);
    }
}
static void open_media(JNIEnv *e, jobject ctx) {
    preview_phone(e,ctx);
    int current=audio.pending ? audio.pending : audio.enabled ? audio.source : NONE;
    if(current==BT || current==AUX || current==USB) input=input_for(current);
    show_page(MEDIA_PAGE);
}
static void choose_input(JNIEnv *e,jobject ctx,int kind) {
    int source=input_source(kind);
    if(audio.call || (audio.projection && kind!=AUX_AUDIO)) return;
    input=kind;
    if(source==BT && !audio.available) {
        if(!audio.pending && !audio.enabled) {
            audio.recover=audio.started=1;
            audio.failed=0;
            LOG("Bluetooth selected while offline");
        }
        return;
    }
    if(is_active(&audio,source)) { audio.recover=0; return; }
    request_source(e,ctx,source);
}

static void select_key(JNIEnv *e, jobject ctx, int hit, int held) {
    LOG("Tap %d",hit);
    if(hit==EDIT_FAVORITES) {
        if(draft.open) {
            for(int i=0;i<6;i++) driver.favorites[i]=draft.slots[i];
            save_driver();
            draft.open=0;
        } else {
            for(int i=0;i<6;i++) draft.slots[i]=driver.favorites[i];
            draft.selected=notice=0;
            draft.open=1;
        }
        return;
    }
    if(hit==CANCEL_EDIT) { draft.open=0; return; }
    if(hit==REMOVE_STATION && draft.selected) {
        draft.slots[draft.selected-1]=(struct Station){0};
        draft.selected=0;
        return;
    }
    if(hit>=SLOT1 && hit<=SLOT6) {
        if(draft.open) { move_favorite(&draft,hit-SLOT1); return; }
        struct Station *s=&driver.favorites[hit-SLOT1];
        if(on_air() && !audio.pending && (held || !s->value)) {
            *s=(struct Station){audio.source,audio.frequency};
            LOG("Saved %d %d",hit-SLOT1+1,audio.frequency);
            save_driver();
            notice=1;
        } else if(s->value) {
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
        case DOCK_KEY:
            if(held) show_page(FINISHES);
            else if(driver.carplay) show_page(PHONE);
            else open_media(e,ctx);
            break;
        case PLAYING:
            if(page==SPLIT && suspended(&audio)) {
                if(audio.projection && !audio.call) show_page(PHONE);
            } else if(on_air()) show_page(TUNER);
            else if(audio.projection && !media_active()) show_page(PHONE);
            else open_media(e,ctx);
            break;
        case PHONE_KEY: show_page(PHONE); break;
        case CLIMATE_KEY: show_page(CABIN); break;
        case MEDIA_KEY:
            if(page==PHONE) {
                open_media(e,ctx);
                choose_input(e,ctx,BT_AUDIO);
            } else open_media(e,ctx);
            break;
        case BLUETOOTH_KEY: case USB_KEY: case AUX_KEY:
            choose_input(e,ctx,hit-BLUETOOTH_KEY);
            break;
        case PLAYER:
            if(input==AUX_AUDIO && !demo && (audio.failed==AUX || is_active(&audio,AUX)))
                open_app(e,ctx,AUX_PKG,AUX_PKG ".AuxView",0);
            else choose_input(e,ctx,input);
            break;
        case PREVIEW:
            if(demo) { preview_phone(e,ctx); show_page(SIMULATOR); }
            break;
        case LINK_TEST: case CALL_TEST: case PROJECTION_TEST: case USB_TEST: case LATE_TEST: case RETURN_TEST:
            if(!demo || page!=SIMULATOR) break;
            if(hit==LINK_TEST) link_changed(e,ctx,audio.available ? 2 : 0);
            if(hit==CALL_TEST) attention(e,ctx,!audio.call,audio.projection);
            if(hit==PROJECTION_TEST) attention(e,ctx,audio.call,!audio.projection);
            if(hit==USB_TEST) {
                demo_usb=!demo_usb;
                if(!demo_usb) clear_source(&audio,USB);
            }
            if(hit==LATE_TEST) {
                int accepted=accept_playback(&audio,1);
                LOG("Preview late play accepted %d",accepted);
            }
            if(hit==RETURN_TEST) back_page();
            break;
        case PREVIOUS: case PLAY: case NEXT:
            if(page==SPLIT) input=input_for(audio.source);
            transport(e,ctx,hit);
            break;
        case BACK_KEY: back_page(); break;
        case SELECT_FINISH: show_page(FINISHES); break;
        case SOUND: case DISPLAY: case CONNECTIONS: case SYSTEM: case ALL_APPS:
            show_page(SOUND_PAGE+hit-SOUND);
            break;
        case NEXT_FINISH: case FOREST: case WALNUT: {
            int next=hit==NEXT_FINISH ? (driver.finish+1)%FINISH_COUNT : hit-FOREST;
            if(next!=driver.finish && load_material(e,next)) {
                driver.finish=next;
                save_driver();
            }
            break;
        }
        case SWAP_CLOCK: case ANALOG: case DIGITAL:
            driver.digital=hit==SWAP_CLOCK ? !driver.digital : hit==DIGITAL;
            LOG("Digital %d",driver.digital);
            save_driver();
            break;
        case PIN_MEDIA: case PIN_PHONE:
            driver.carplay=hit==PIN_PHONE;
            save_driver();
            break;
        case FULL_MAP:
            // Submit the new composition before Android opens the G45 task.
            if(!opening_map) {
                opening_map=MAP_QUEUED;
                update(e,panel);
                if(!J(CallBooleanMethod,panel,method(e,panel,"post","(" RUNNABLE ")Z"),panel))
                    Java_lab_Panel_run(e,panel);
            }
            break;
        case MAP_FM: case MAP_AM:
            tune(e,ctx,hit==MAP_FM ? FM : AM,-1);
            break;
        case MAP_SEEK_BACK: case MAP_SEEK_FORWARD:
            tune(e,ctx,audio.source,seek_value(audio.source==FM,step_from(&audio),hit==MAP_SEEK_FORWARD));
            break;
        case STOCK_TUNER: open_app(e,ctx,RADIO,RADIO ".RadioMainActivity",0); break;
        case FM_KEY: case AM_KEY:
            show_page(TUNER);
            tune(e,ctx,hit==FM_KEY ? FM : AM,-1);
            break;
        case BANK: show_page(bank_destination(page)); break;
        case HIGHER: case LOWER: tune(e,ctx,audio.source,step_frequency(audio.source==FM,step_from(&audio),hit==HIGHER)); break;
        case SCALE: if(drag_band==audio.source) tune(e,ctx,audio.source,drag); break;
        case STOCK_APPS: open_app(e,ctx,"com.hkmc.system.app.allmenu","com.hkmc.system.app.allmenu.ApplicationMenu",0); break;
        case STOCK_CLIMATE: open_app(e,ctx,CLIMATE,CLIMATE ".UIClimate",0); break;
        case STOCK_SETUP: open_app(e,ctx,PREFS,PREFS ".Settings","android.settings.SETTINGS"); break;
        case STOCK_SOUND: open_app(e,ctx,PREFS,PREFS ".SoundSetting","android.settings.SOUND_SETTINGS"); break;
        case STOCK_DISPLAY: open_app(e,ctx,PREFS,PREFS ".DisplaySetting","com.android.settings.DISPLAY_SETTINGS"); break;
        case STOCK_LINKS: open_app(e,ctx,PREFS,PREFS ".ConnectivitySetting","android.settings.CONNECTIVITY_SETTINGS"); break;
        case STOCK_CLOCK: open_app(e,ctx,PREFS,PREFS ".ClockSetting","android.settings.DATE_SETTINGS"); break;
        case INFO: open_app(e,ctx,PREFS,PREFS ".deviceinfo.SystemInfoActivity",0); break;
        case BT_SETTINGS: open_app(e,ctx,PREFS,PREFS ".bluetooth.BluetoothSettings","android.settings.BLUETOOTH_SETTINGS"); break;
        case CARPLAY_SETTINGS: open_app(e,ctx,PREFS,PREFS ".CarPlaySetting",0); break;
        case PROJECTION:
            if(audio.projection && !demo) open_app(e,ctx,"com.hkmc.dipo","com.hkmc.dipo.DiPOMainActivity",0);
            break;
    }
}

void ACT(onNewIntent)(JNIEnv *e, jobject activity, jobject intent) {
    jclass base=CLASS("android/app/Activity");
    J(CallNonvirtualVoidMethod,activity,base,J(GetMethodID,base,"onNewIntent","(" INTENT ")V"),intent);
    if(J(CallBooleanMethod,intent,method(e,intent,"hasCategory","(" STRING ")Z"),
         STR("android.intent.category.HOME"))) show_page(SCENIC);
    update(e,panel);
}

void ACT(onBackPressed)(JNIEnv *e, jobject activity) {
    (void)activity;
    back_page();
    update(e,panel);
}

jboolean Java_lab_Panel_onTouchEvent(JNIEnv *e, jobject view, jobject motion) {
    if(opening_map) return JNI_TRUE;
    int action=INT(motion,"getAction","()I");
    int x=J(CallFloatMethod,motion,method(e,motion,"getX","()F"));
    int y=J(CallFloatMethod,motion,method(e,motion,"getY","()F"))+480-INT(view,"getHeight","()I");
    int usable=on_air() && !audio.call &&
        (!audio.pending || (audio.pending==audio.source && audio.goal>0));
    int hit=target(page,x,y,usable,page==PHONE ? audio.projection : audio.available,transports(),input);
    if(page==SPLIT && x>=MAP_WIDTH && y>=AUDIO_TOP && y<DOCK) {
        if(action==0) strip_source=audio.source;
        hit=strip_source==audio.source ? strip_key(strip_mode(&audio),x,y) : IDLE;
    }
    if(demo && (page==MEDIA_PAGE || page==TUNER || page==PHONE) && x>=295 && x<430 && y<66) hit=PREVIEW;
    if(page==MEDIA_PAGE && (hit==PLAYER || hit==BT_SETTINGS) &&
       (media_blocked() || audio.pending==input_source(input) ||
        (demo && input==AUX_AUDIO && is_active(&audio,AUX)))) hit=IDLE;
    if(demo && hit==PROJECTION) hit=PREVIEW;
    if(page==FAVORITES && draft.open) hit=edit_target(hit,x,y,draft.selected);
    int old=pressed, previous=drag;
    if (action==0) {
        if(rotary || hint) {
            rotary=0;
            if(hint && y<68 && (page!=SPLIT || x>=397)) hit=IDLE;
            hint=0;
            update(e,view);
        }
        pressed=hit;
        drag_band=audio.source;
    }
    if ((action!=0 && action!=1 && action!=2) || pressed!=hit) pressed=IDLE;
    drag=pressed==SCALE && audio.source==drag_band ? dial_value(audio.source==FM,x) : 0;
    if (action==1 && pressed!=IDLE) {
        pressed=IDLE;
        jlong held=J(CallLongMethod,motion,method(e,motion,"getEventTime","()J")) -
                   J(CallLongMethod,motion,method(e,motion,"getDownTime","()J"));
        select_key(e,CALL(view,"getContext","()Landroid/content/Context;"),hit,held>=700);
        drag=0;
    }
    if (previous!=drag || old!=pressed) {
        // A finger landing on the fixed dock changes a single tile. Let
        // Android clip the redraw, then commit navigation only on release.
        if(action==0 && hit>=HOME_KEY && hit<=MENU_KEY && INT(view,"getHeight","()I")==480) {
            int slot=hit-HOME_KEY;
            VOID(view,"invalidate","(IIII)V",slot*800/6,DOCK,(slot+1)*800/6,480);
        } else if(action==0 && page==TUNER && (hit==FM_KEY || hit==AM_KEY) && INT(view,"getHeight","()I")==480) {
            int left=hit==FM_KEY ? 25 : 194;
            VOID(view,"invalidate","(IIII)V",left,308,left+(hit==FM_KEY ? 155 : 158),373);
        } else if((page==SPLIT && (hit==MAP_FM || hit==MAP_AM)) ||
                  (page==TUNER && (hit==FM_KEY || hit==AM_KEY))) {
            update_radio(e,view);
        } else update(e,view);
    }
    return JNI_TRUE;
}
