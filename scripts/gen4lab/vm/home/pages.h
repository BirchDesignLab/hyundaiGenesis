/* Secondary pages use the same instruments, button geometry and live
 * states as Home. Nothing in this file rasterizes the scenery at runtime. */
static void action_row(JNIEnv *e,jobject c,const char *name,int x,int y,int w,int h,int key,int accent) {
    RULE(x,y,w,h,pressed==key ? 0x44fff0cc : accent ? 0x1efff5d7 : 0x0efff5d7);
    if(accent) RULE(x,y,3,h,GOLD);
    text(e,c,name,x+23,y+h/2+8,23,accent ? GOLD : PAPER,0,1);
    arrow(e,c,x+w-31,y+h/2,1,9,accent ? GOLD : SILVER);
}

// Reuse the active landscape for the tiny screens, including both icons.
static void wallpaper(JNIEnv *e,jobject c,int phone,int x,int y,int w,int h) {
    int left=driver.finish==WALNUT-FOREST ? 427 : 471;
    stretch(e,c,night ? current_material.night : current_material.art,
            phone ? left : 0,0,phone ? 186 : 800,phone ? 390 : 480,x,y,w,h);
}

static void menu(JNIEnv *e, jobject c) {
    const char *main_names[]={"Personalize","Sound","Display","Connections","System","Apps"};
    const char *app_names[]={"Media","CarPlay","Climate","Navigation","Tuner","All Menus"};
    RULE(29,70,742,1,EDGE);
    RULE(29,230,742,1,EDGE);
    for(int i=0;i<6;i++) {
        int x=(2*(i%3)+1)*800/6, y=i<3 ? 133 : 294;
        int key=page==MENU ? SELECT_FINISH+i : apps[i];
        if(pressed==key) RULE(x-129,y-60,258,149,0x23ffedd2);
        if(i%3) RULE(x-133,y-28,1,98,EDGE);
        if(key==PHONE_KEY) wallpaper(e,c,1,x-23,y-52,46,100);
        blit(e,c,cabin,i*120,page==MENU ? 240 : 360,120,120,x-60,y-60);
        if(key==DISPLAY) wallpaper(e,c,0,x-50,y-30,100,60);
        LABEL(page==MENU ? main_names[i] : app_names[i],x,y+79,22,pressed==key ? GOLD : PAPER);
    }
}

static void settings_page(JNIEnv *e, jobject c) {
    int group=page-SOUND_PAGE;
    const char *labels[][3]={
        {"Media","Radio favorites","Sound settings"},
        {driver.digital ? "Clock face     Digital" : "Clock face     Analog","Personalize","Display settings"},
        {"Bluetooth settings","Apple CarPlay","Phone projection"},
        {"Date & time","System information","All settings"}
    };
    const char *captions[]={"Audio","Appearance","Devices","Genesis DH"};
    RULE(29,70,742,1,EDGE);
    blit(e,c,cabin,(group+1)*120,240,120,120,99,121);
    if(page==DISPLAY_PAGE) wallpaper(e,c,0,109,151,100,60);
    BOOK(captions[group],159,291,28,PAPER);
    for(int i=0;i<3;i++)
        action_row(e,c,labels[group][i],302,90+i*100,465,82,rows[group][i],i==0);
}

static void choice(JNIEnv *e, jobject c, const char *name, int x, int y, int w, int chosen, int hit) {
    int left=x-w/2;
    RULE(left,y,w,65,chosen ? 0x23ffefdb : 0x0afffafa);
    if(pressed==hit) RULE(left,y,w,65,0x27ffefdb);
    if(chosen) RULE(x-31,y+61,62,3,GOLD);
    LABEL(name,x,y+41,23,chosen ? GOLD : PAPER);
}

static void appearance(JNIEnv *e, jobject c) {
    const char *mode=display_light.mode==AUTOMATIC ? night ? "Auto  /  Night" : "Auto  /  Day" :
                     night ? "Night" : "Daylight";
    LABEL(observer ? mode : "Day",359,41,18,GOLD);
    for(int i=0;i<FINISH_COUNT;i++) {
        int x=210+i*380;
        struct Material sample=material(e,i,0);
        if(pressed==FOREST+i) RULE(x-182,73,364,108,PAPER);
        else if(i==driver.finish) RULE(x-179,76,358,102,finishes[i].metal);
        if(sample.art)
            stretch(e,c,night ? sample.night : sample.art,48,77,748,204,x-176,79,352,96);
        BOOK(finishes[i].name,x,209,23,i==driver.finish ? GOLD : PAPER);
    }
    RULE(31,223,738,1,EDGE);
    LABEL("Clock face",113,274,22,PAPER);
    LABEL("Dock shortcut",113,350,22,PAPER);
    choice(e,c,"Analog",360,233,241,!driver.digital,ANALOG);
    choice(e,c,"Digital",644,233,241,driver.digital,DIGITAL);
    choice(e,c,"Media",360,309,241,!driver.carplay,PIN_MEDIA);
    choice(e,c,"CarPlay",644,309,241,driver.carplay,PIN_PHONE);
}

static void phone_page(JNIEnv *e, jobject c) {
    wallpaper(e,c,1,106,106,98,202);
    // The badge shares the empty space to the right of the phone.
    blit(e,c,trim,272,0,144,224,90,89);
    blit(e,c,trim,272,224,240,48,90,313);
    text(e,c,audio.projection ? "iPhone connected" : "Connect iPhone",340,124,37,PAPER,1,1);
    if(audio.projection) {
        text(e,c,demo ? "Simulated connection" : "Phone projection is ready.",342,174,22,SILVER,0,1);
    } else {
        text(e,c,"Plug your iPhone into the USB port",342,166,22,SILVER,0,1);
        text(e,c,"in the center console.",342,195,22,SILVER,0,1);
    }
    action_row(e,c,audio.projection ? demo ? "Audio preview" : "Open CarPlay" : "CarPlay settings",340,223,426,66,
               audio.projection ? PROJECTION : CARPLAY_SETTINGS,1);
    action_row(e,c,audio.projection ? "CarPlay settings" : "Bluetooth audio",340,306,426,66,
               audio.projection ? CARPLAY_SETTINGS : MEDIA_KEY,0);
}

static void transport_buttons(JNIEnv *e,jobject c,int center,int y,int step) {
    for(int i=0;i<3;i++) {
        int x=center+step*(i-1);
        int active=pressed==PREVIOUS+i;
        if(i==1 || active) {
            dot(e,c,x,y,35,active ? PAPER : GOLD);
            dot(e,c,x,y,33,GLASS(255));
        }
        int symbol=i==0 ? 0 : i==2 ? 3 : audio.playing ? 2 : 1;
        blit(e,c,trim,362+36*symbol,304,36,40,x-18,y-20);
    }
}

static void media_page(JNIEnv *e,jobject c) {
    blit(e,c,cabin,0,0,304,240,23,65);
    int bt=input==BT_AUDIO, usb=input==USB_AUDIO;
    int play=transports();
    const char *name=bt ? "Bluetooth audio" : usb ? "USB audio" : "AUX";
    int wanted=input_source(input);
    if(media_blocked()) {
        text(e,c,audio.call ? "Hands-free audio" : "Apple CarPlay",344,137,36,PAPER,1,1);
        text(e,c,"Playback controls on hold",346,182,22,SILVER,0,1);
        text(e,c,audio.call ? "Phone audio active" : "Projection connected",346,248,24,GOLD,0,1);
    } else if(play) {
        text(e,c,name,346,108,20,GOLD,0,1);
        track_line(e,c,track_name(),344,156,426,36,PAPER,1);
        const char *artist=demo ? "Birch Studio" : performer[0] ? performer : "Connected";
        track_line(e,c,artist,346,191,421,22,SILVER,0);
        transport_buttons(e,c,558,250,145);
    } else {
        text(e,c,name,344,140,38,PAPER,1,1);
        int waiting=audio.pending==wanted;
        int failed=audio.failed==wanted;
        const char *status=waiting ? "Waiting for the receiver" :
            failed ? (usb ? "No USB audio detected" : "Source did not respond") :
            bt ? audio.available ? "Phone connected" : audio.connecting ? "Connecting to phone" :
                audio.recover ? "Waiting for phone to reconnect" : "No phone connected" :
            usb ? "Connect a USB music drive." : media_active() && audio.source==AUX ?
            "Auxiliary input active" : "Use the console audio jack.";
        text(e,c,status,346,181,22,SILVER,0,1);
        int settings=bt && !audio.available;
        if(waiting || (demo && wanted==AUX && is_active(&audio,AUX)))
            text(e,c,waiting ? "Switching source" : "Connected",346,256,23,GOLD,0,1);
        else action_row(e,c,settings ? "Bluetooth settings" :
                        wanted==AUX && (failed || is_active(&audio,AUX)) ? "Factory AUX" : failed ? "Try again" :
                        bt ? "Use Bluetooth audio" : usb ? "Open USB audio" : "Open AUX",
                        344,218,421,65,settings ? BT_SETTINGS : PLAYER,1);
    }
    choice(e,c,"Bluetooth",108,308,178,bt,BLUETOOTH_KEY);
    choice(e,c,"USB",304,308,177,usb,USB_KEY);
    choice(e,c,"AUX",496,308,177,input==AUX_AUDIO,AUX_KEY);
    choice(e,c,"CarPlay",692,308,178,0,PHONE_KEY);
}

/* Preview controls change only Birch's in-memory test inputs. */
static void preview_page(JNIEnv *e, jobject c) {
    const char *titles[]={"Bluetooth","Hands-free","CarPlay","USB drive","Late play event","Return"};
    const char *values[]={audio.available ? "Connected" : "Disconnected",audio.call ? "On" : "Off",
        audio.projection ? "Connected" : "Off",demo_usb ? "Inserted" : "Removed","Send","Back to panel"};
    static const char *sources[]={"None","FM","AM","AUX","Bluetooth","USB"};
    RULE(27,74,746,1,EDGE);
    for(int i=0;i<6;i++) {
        int x=133+267*(i%3), y=i<3 ? 145 : 254;
        RULE(x-119,y-48,238,96,pressed==LINK_TEST+i ? 0x44fff2d4 : 0x17fff2d4);
        LABEL(titles[i],x,y-8,22,PAPER);
        LABEL(values[i],x,y+26,21,GOLD);
    }
    char status[100];
    const char *why=audio.call ? "Hands-free audio" : audio.projection ? "Projection" :
        audio.recover ? "Waiting for phone" : audio.pending ? "Switching" :
        audio.failed ? "No response" : audio.playing ? "Playing" : "Ready";
    snprintf(status,sizeof(status),"Simulated    /    %s    /    %s",
             sources[audio.enabled ? audio.source : NONE],why);
    LABEL(status,400,354,23,GOLD);
}

static void climate_page(JNIEnv *e,jobject c) {
    pthread_mutex_lock(&mutex);
    struct CabinStatus live=climate;
    pthread_mutex_unlock(&mutex);
    if(demo) live=temperatures(72,69,3,1,1);
    blit(e,c,cabin,304,0,416,240,192,69);
    for(int side=0;side<2;side++) {
        int x=side ? 689 : 111;
        int temp=side ? live.passenger : live.driver;
        char value[12];
        if(temp) snprintf(value,sizeof(value),"%d",temp);
        else snprintf(value,sizeof(value),"--");
        LABEL(side ? "Passenger" : "Driver",x,148,22,SILVER);
        BOOK(value,x-5,229,73,PAPER);
        if(temp) {
            dot(e,c,x+49,185,7,GOLD);
            dot(e,c,x+49,185,4,GLASS(255));
            LABEL("F",x+65,201,18,GOLD);
        }
        RULE(x-44,258,88,2,EDGE);
        if(temp) {
            int marker=x-44+(temp-55)*88/35;
            RULE(x-44,258,marker-x+44,2,GOLD);
            dot(e,c,marker,259,5,GOLD);
        }
    }
    RULE(32,307,736,1,EDGE);
    if(live.driver) {
        LABEL("Fan",60,357,22,SILVER);
        for(int i=0;i<8;i++) RULE(104+i*18,358-10-i*3,12,10+i*3,i<live.fan ? GOLD : EDGE);
        if(live.automatic) LABEL("AUTO",330,356,22,GOLD);
        if(live.cooling) LABEL("A/C",441,356,22,GOLD);
    } else text(e,c,listener ? "Waiting for cabin data" : "Cabin data unavailable",41,357,23,SILVER,0,1);
    action_row(e,c,"Factory view",518,317,249,64,STOCK_CLIMATE,1);
}
