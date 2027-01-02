/* The right side of Birch Map. G45 owns every pixel to the left of
 * MAP_WIDTH. The receiver owns the station and transport state. */
static void band_button(JNIEnv *e,jobject c,int x,int key,int active) {
    if(pressed==key) RULE(x-48,311,96,78,0x30ffedd2);
    LABEL(key==MAP_FM ? "FM" : "AM",x,358,24,active ? GOLD : PAPER);
    if(active) RULE(x-22,372,44,3,GOLD);
}

static void map_radio(JNIEnv *e,jobject c) {
    int band=audio.pending ? audio.pending : audio.source, fm=band==FM;
    int f=dial_preview(&audio);
    char value[16];
    if(f) station(value,band,f);
    LABEL(audio.pending ? "Tuning" : fm ? "FM" : "AM",460,231,21,GOLD);
    BOOK(f ? value : "–",592,246,66,audio.pending ? GOLD : PAPER);
    LABEL(fm ? "MHz" : "kHz",720,231,20,GOLD);
    arrow(e,c,768,223,1,8,GOLD);
    blit(e,c,trim,0,304,360,40,418,257);
    if(f) {
        int low=dial_value(fm,TUNE_LEFT), span=dial_value(fm,TUNE_RIGHT)-low;
        int x=423+((f-low)*350+span/2)/span;
        RULE(x-3,260,7,35,GLASS(255));
        RULE(x-1,262,3,32,PAPER);
        dot(e,c,x,262,4,GOLD);
    }
    for(int i=0;i<2;i++) {
        int cx=i ? 748 : 448;
        if(pressed==MAP_SEEK_BACK+i) dot(e,c,cx,350,35,0x30ffedd2);
        blit(e,c,trim,i ? 470 : 362,304,36,40,cx-18,330);
        band_button(e,c,548+i*100,MAP_FM+i,i ? !fm : fm);
    }
    RULE(598,335,1,31,EDGE);
}

static void map_audio(JNIEnv *e,jobject c) {
    enum Strip mode=strip_mode(&audio);
    stretch(e,c,trim,504,0,8,212,397,95,403,212);
    RULE(397,AUDIO_TOP,403,DOCK-AUDIO_TOP,GLASS(231));
    RULE(417,AUDIO_TOP,362,1,EDGE);
    if(pressed==PLAYING) RULE(397,166,403,AUDIO_TOP-166,0x22fff2cf);
    // Keep the scale and buttons in place during a band change. The
    // tentative dial stays amber and WAITING keeps seek disabled.
    if(mode==BROADCAST || (mode==WAITING && radio_band(audio.pending))) {
        map_radio(e,c);
    } else if(mode==TRACK) {
        int bt=audio.source==BT;
        const char *source=bt ? "Bluetooth audio" : "USB audio";
        const char *track=demo ? track_name() : title_text[0] ? title_text : source;
        const char *artist=demo ? "Birch Studio" : performer[0] ? performer :
                           audio.playing ? "Playing" : "Audio on";
        blit(e,c,cabin,0,360,120,120,407,177);
        text(e,c,demo ? "Preview" : bt ? "Bluetooth" : "USB",535,204,19,GOLD,0,1);
        track_line(e,c,track,534,245,217,29,PAPER,1);
        track_line(e,c,artist,535,276,220,20,SILVER,0);
        arrow(e,c,768,237,1,8,GOLD);
        transport_buttons(e,c,598,350,134);
    } else {
        int aux=is_active(&audio,AUX);
        const char *label=audio.call ? "Hands-free" : audio.projection ? "CarPlay" :
            mode==WAITING ? "Switching" :
            aux ? "AUX" : audio.connecting ? "Connecting" :
            audio.recover ? "Reconnecting" : audio.enabled ? "Audio" : "Audio off";
        const char *detail=mode==INTERRUPTED ? "Audio controls on hold" :
            mode==WAITING ? "Waiting for receiver" : radio_band(audio.failed) ? "Tune failed" :
            aux ? "Auxiliary input" : audio.recover ? "Waiting for phone" :
            audio.available ? "Phone connected" : "Choose a source";
        int icon=audio.projection ? 1 : audio.call || audio.recover ? 3 : 4;
        blit(e,c,cabin,icon*120,icon==3 ? 240 : 360,120,120,407,177);
        track_line(e,c,label,535,235,220,32,PAPER,1);
        track_line(e,c,detail,536,270,238,19,GOLD,0);
        if(mode==SILENT) {
            arrow(e,c,768,229,1,8,GOLD);
            band_button(e,c,464,MAP_FM,0);
            band_button(e,c,598,MAP_AM,0);
            if(pressed==MEDIA_KEY) RULE(667,311,130,78,0x30ffedd2);
            LABEL("Media",732,358,23,PAPER);
            RULE(531,335,1,31,EDGE);
            RULE(665,335,1,31,EDGE);
        } else LABEL(mode==WAITING ? "Switching source" : audio.call ?
                     "Phone audio active" : "Projection active",598,358,21,SILVER);
    }
}
