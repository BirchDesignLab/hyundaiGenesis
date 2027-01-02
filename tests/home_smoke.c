/* Pure layout and North American dial checks. No firmware or Android runtime. */
#include <assert.h>
#include "../scripts/gen4lab/vm/home/controls.h"

#include "../scripts/gen4lab/vm/home/driver.h"
#include "../scripts/gen4lab/vm/home/signals.h"
#include "../scripts/gen4lab/vm/home/interaction.h"
#include "../scripts/gen4lab/vm/buttons.h"
#include "../scripts/gen4lab/vm/arrival.h"
#include "../scripts/gen4lab/vm/navigation.h"

static void check_profile(void) {
    unsigned char data[RECORD_SIZE];
    struct Driver in={1,1,1,{{FM,875},{FM,1079},{AM,530},{AM,1710},{0,0},{FM,987}}},out={0};
    assert(encode_driver(&in,data) && decode_driver(&out,data));
    assert(out.finish==1 && out.digital && out.carplay);
    data[3]=2;
    assert(!decode_driver(&out,data) && out.finish==1);
    data[3]=1;
    for(int i=0;i<6;i++) {
        assert(in.favorites[i].band==out.favorites[i].band);
        assert(in.favorites[i].value==out.favorites[i].value);
    }
    data[11]=104;
    assert(!decode_driver(&out,data) && out.favorites[5].value==987);
    in.favorites[3].value=701;
    assert(!encode_driver(&in,data));
    for(int i=0;i<256;i++) {
        data[11]=i;
        assert(decode_driver(&out,data)==(i<=103 || (i>=128 && i<=246)));
    }
    struct Edit edit={1,0,{{FM,987},{AM,1010}}};
    move_favorite(&edit,3);
    assert(!edit.selected);
    move_favorite(&edit,1);
    move_favorite(&edit,0);
    assert(!edit.selected && edit.slots[0].value==1010 && edit.slots[1].value==987);
    move_favorite(&edit,0);
    move_favorite(&edit,5);
    assert(!edit.slots[0].value && edit.slots[5].value==1010);
    assert(edit_target(BANK,550,330,0)==IDLE);
    assert(edit_target(BANK,550,330,1)==REMOVE_STATION);
    assert(edit_target(FM_KEY,120,330,0)==CANCEL_EDIT);
}
static struct Receiver stereo(void) {
    struct Receiver r={0};
    assert(!stereo_link(&r,1) && r.connecting);
    assert(!stereo_link(&r,-1));
    assert(stereo_link(&r,0) && !r.connecting && r.available);
    assert(!stereo_link(&r,0));
    assert(begin_source(&r,BT,0));
    assert(!begin_source(&r,BT,0));
    assert(!accept_playback(&r,1)); /* A report from a phone is not a route. */
    receiver_power(&r,1);
    receiver_mode(&r,mode_source(256));
    assert(is_active(&r,BT) && !r.playing);
    assert(accept_playback(&r,1));
    return r;
}

static void check_sources(void) {
    struct Receiver early={0};
    assert(stereo_snapshot(&early)==1 && early.available && !early.playing);
    assert(stereo_snapshot(&early)==-1 && !stereo_link(&early,0));
    for(int state=0;state<=3;state++) {
        early=(struct Receiver){0};
        stereo_link(&early,state);
        assert(stereo_snapshot(&early)==-1);
        assert(early.available==(state==0) && early.connecting==(state==1));
    }
    early=(struct Receiver){0};
    assert(!stereo_link(&early,-1) && !early.link_reported);
    receiver_mode(&early,FM);
    assert(!stereo_snapshot(&early) && early.available && early.route==FM);
    early=(struct Receiver){0};
    assert(begin_source(&early,USB,0));
    assert(!stereo_snapshot(&early) && early.pending==USB && !early.recover);
    early=(struct Receiver){0};
    assert(!interrupt_audio(&early,1,1));
    assert(!stereo_snapshot(&early) && early.recover);
    assert(!interrupt_audio(&early,0,1) && interrupt_audio(&early,0,0));

    struct Receiver r=stereo();
    assert(!stereo_link(&r,3) && !r.playing && !r.source);
    assert(!stereo_link(&r,2) && r.recover);
    assert(!accept_playback(&r,1));
    assert(stereo_link(&r,0) && !stereo_link(&r,0));
    assert(!r.playing && !r.recover);
    assert(begin_source(&r,BT,0));
    assert(!interrupt_audio(&r,1,0) && !r.pending && r.recover);
    assert(!begin_source(&r,USB,0) && !begin_source(&r,FM,987));
    assert(!interrupt_audio(&r,1,1));
    assert(!interrupt_audio(&r,0,1) && !begin_source(&r,BT,0));
    assert(interrupt_audio(&r,0,0) && !interrupt_audio(&r,0,0));

    r=stereo();
    assert(accept_playback(&r,0)); /* Paused before a call. */
    assert(!interrupt_audio(&r,1,0) && suspended(&r));
    assert(!accept_playback(&r,1));
    assert(!interrupt_audio(&r,0,0) && !r.playing && is_active(&r,BT));
    assert(!interrupt_audio(&r,1,0));
    assert(!stereo_link(&r,2) && !stereo_link(&r,0));
    assert(interrupt_audio(&r,0,0) && !r.playing);

    r=stereo();
    assert(!interrupt_audio(&r,0,1));
    receiver_mode(&r,NONE);
    assert(interrupt_audio(&r,0,0) && !interrupt_audio(&r,0,0));
    r=stereo();
    assert(!stereo_link(&r,2));
    receiver_mode(&r,NONE);
    assert(stereo_link(&r,0));
    r=stereo();
    assert(!stereo_link(&r,2));
    receiver_power(&r,0);
    assert(!stereo_link(&r,0));
    r=(struct Receiver){0};
    receiver_power(&r,1);
    assert(!stereo_link(&r,0));
    r=(struct Receiver){0};
    assert(!interrupt_audio(&r,0,1) && !stereo_link(&r,0));
    assert(interrupt_audio(&r,0,0));

    const int modes[]={354,355,356,322,327};
    const int choices[]={FM,FM,AM,USB,AUX};
    const int values[]={987,1043,1010,0,0};
    for(int i=0;i<5;i++) {
        r=stereo();
        assert(!stereo_link(&r,2));
        assert(begin_source(&r,choices[i],values[i]));
        assert(!stereo_link(&r,0));
        assert(!accept_playback(&r,1));
        assert(!source_report(&r,BT,0));
        receiver_mode(&r,mode_source(modes[i]));
        assert(source_report(&r,choices[i],values[i]));
        assert(is_active(&r,choices[i]) && !r.pending);
        assert(!source_report(&r,BT,0) && !accept_playback(&r,1));
        assert(!stereo_link(&r,2) && !stereo_link(&r,0));
        assert(is_active(&r,choices[i]));
    }
    r=stereo();
    assert(begin_source(&r,USB,0) && !is_active(&r,USB));
    source_timeout(&r);
    assert(r.failed==USB && is_active(&r,BT));
    assert(begin_source(&r,USB,0) && source_report(&r,USB,0));
    r.playing=1;
    assert(!stereo_link(&r,2) && r.playing);
    assert(!stereo_link(&r,0) && r.playing);
    receiver_mode(&r,USB);
    assert(source_report(&r,USB,0) && r.playing);
    clear_source(&r,USB);
    assert(!r.source && !r.route && !r.failed && !r.playing);
    assert(begin_source(&r,FM,987));
    assert(!source_report(&r,AM,1010) && source_report(&r,FM,987));
    assert(dial_preview(&r)==987);
    assert(begin_source(&r,AM,-1) && !dial_preview(&r));
    assert(source_report(&r,AM,1010));
    assert(begin_source(&r,FM,-1) && dial_preview(&r)==987);
    assert(r.source==AM && r.frequency==1010);
    assert(source_report(&r,FM,987));
    assert(begin_source(&r,FM,989) && step_from(&r)==989 && dial_preview(&r)==989);
    assert(begin_source(&r,FM,991) && step_from(&r)==991);
    assert(!source_report(&r,FM,989) && r.frequency==987);
    assert(source_report(&r,FM,991) && r.frequency==991);
    assert(!source_report(&r,FM,990) && !source_report(&r,FM,0));
    assert(!source_report(&r,AM,531) && mode_source(999)==NONE);
    assert(!temperatures(0,0,0,0,0).driver);
    assert(!temperatures(70,69,255,1,0).passenger);
    assert(temperatures(72,69,3,1,1).driver==72);
}
static int hit(int page,int x,int y,int on_air,int connected) {
    return target(page,x,y,on_air,connected,0,BT_AUDIO);
}

static void check_map_audio(void) {
    struct Receiver r={0};
    assert(strip_mode(&r)==SILENT);
    assert(!warm_band(&r,FM,-1));
    assert(strip_key(SILENT,463,350)==MAP_FM);
    assert(strip_key(SILENT,598,350)==MAP_AM);
    assert(strip_key(SILENT,732,350)==MEDIA_KEY);
    assert(begin_source(&r,FM,-1) && strip_mode(&r)==WAITING);
    receiver_power(&r,1);
    assert(source_report(&r,FM,987) && strip_mode(&r)==BROADCAST);
    assert(warm_band(&r,AM,-1) && !warm_band(&r,AM,1010) && !warm_band(&r,FM,-1));
    assert(!warm_band(&r,BT,-1));
    interrupt_audio(&r,1,0);
    assert(!warm_band(&r,AM,-1));
    interrupt_audio(&r,0,1);
    assert(!warm_band(&r,AM,-1));
    interrupt_audio(&r,0,0);
    assert(strip_key(BROADCAST,448,350)==MAP_SEEK_BACK);
    assert(strip_key(BROADCAST,548,350)==MAP_FM);
    assert(strip_key(BROADCAST,648,350)==MAP_AM);
    assert(strip_key(BROADCAST,748,350)==MAP_SEEK_FORWARD);
    assert(begin_source(&r,FM,1001) && strip_mode(&r)==BROADCAST);
    assert(!warm_band(&r,AM,-1));
    assert(dial_preview(&r)==1001 && step_from(&r)==1001);
    assert(begin_source(&r,AM,-1) && strip_mode(&r)==WAITING);
    assert(!dial_preview(&r) && strip_key(strip_mode(&r),448,350)==IDLE);
    assert(!source_report(&r,FM,1001) && strip_mode(&r)==WAITING);
    assert(source_report(&r,AM,1010) && strip_mode(&r)==BROADCAST);
    assert(warm_band(&r,FM,-1));
    assert(!interrupt_audio(&r,1,0) && strip_mode(&r)==INTERRUPTED);
    r=stereo();
    assert(strip_mode(&r)==TRACK);
    assert(strip_key(TRACK,464,350)==PREVIOUS);
    assert(strip_key(TRACK,598,350)==PLAY);
    assert(strip_key(TRACK,732,350)==NEXT);
    assert(!interrupt_audio(&r,0,1) && strip_mode(&r)==INTERRUPTED);
    assert(!interrupt_audio(&r,0,0) && strip_mode(&r)==TRACK);
    assert(!stereo_link(&r,2) && strip_mode(&r)==SILENT);
    receiver_mode(&r,USB);
    assert(strip_mode(&r)==TRACK);
    clear_source(&r,USB);
    assert(strip_mode(&r)==SILENT);
    for(int x=0;x<800;x++) {
        assert(strip_key(WAITING,x,350)==IDLE && strip_key(INTERRUPTED,x,350)==IDLE);
        for(int mode=SILENT;mode<=TRACK;mode++) {
            assert(strip_key(mode,x,AUDIO_TOP-1)==IDLE && strip_key(mode,x,DOCK)==IDLE);
            assert((strip_key(mode,x,AUDIO_TOP)!=IDLE)==(x>=MAP_WIDTH));
            assert((strip_key(mode,x,DOCK-1)!=IDLE)==(x>=MAP_WIDTH));
        }
        assert(hit(SPLIT,x,233,1,0)==(x<MAP_WIDTH ? FULL_MAP : PLAYING));
    }
}

static void check_interactions(void) {
    for(int lamps=0;lamps<=1;lamps++) {
        assert(dark((struct Illumination){AUTOMATIC,lamps})==lamps);
        assert(!dark((struct Illumination){DAYLIGHT,lamps}));
        assert(dark((struct Illumination){NIGHT,lamps}));
    }
    struct Trail trail={0};
    visit(&trail,SCENIC,MENU);
    visit(&trail,MENU,SPLIT);
    visit(&trail,SPLIT,TUNER);
    visit(&trail,TUNER,FAVORITES);
    visit(&trail,FAVORITES,SPLIT);
    assert(pop_page(&trail)==FAVORITES);
    assert(pop_page(&trail)==TUNER);
    assert(pop_page(&trail)==MENU);
    assert(pop_page(&trail)==SCENIC && pop_page(&trail)==SCENIC);
    for(int i=0;i<400;i++) {
        int current=1+i%(PAGE_COUNT-1);
        int next=1+(i+1)%(PAGE_COUNT-1);
        visit(&trail,current,next);
        visit(&trail,next,next);
        assert(trail.depth<PAGE_COUNT && trail.path[trail.depth-1]==current);
    }
    visit(&trail,SPLIT,SCENIC);
    assert(!trail.depth);
    assert(dock_index(MEDIA_PAGE,1)<0 && dock_index(MEDIA_PAGE,0)==3);
    assert(dock_index(FAVORITES,0)==TUNER);
    assert(position(66,733,0)==66 && position(66,733,135)==733);
    for(unsigned t=0;t<TRAVEL_MS;t++) {
        assert(position(733,66,t)>=position(733,66,t+1));
        assert(position(66,733,t)<=position(66,733,t+1));
    }
    for(int p=SCENIC;p<PAGE_COUNT;p++) {
        int n=choices(p);
        assert(!location(p,n).w);
        if(!n) continue;
        assert(turn(0,-1,n)==n-1 && turn(n-1,1,n)==0);
        for(int i=0;i<n;i++) {
            struct Focus f=location(p,i);
            int key=target(p,f.x,f.y,0,0,0,0);
            assert(key!=IDLE && f.y+f.h/2<395 && f.x+f.w/2<800);
            if(p==MENU) assert(key==SELECT_FINISH+i);
            if(p==FINISHES) {
                const int keys[]={FOREST,WALNUT,ANALOG,DIGITAL,PIN_MEDIA,PIN_PHONE};
                assert(key==keys[i]);
            }
            if(p==APPS) assert(key==apps[i]);
            if(p==FAVORITES) assert(key==SLOT1+i);
            if(p>=SOUND_PAGE && p<=SYSTEM_PAGE) assert(key==rows[p-SOUND_PAGE][i]);
            if(p==MEDIA_PAGE) assert(key==(i<3 ? BLUETOOTH_KEY+i : PHONE_KEY));
        }
    }
    assert(seek_value(1,989,1)==1001 && seek_value(1,1001,0)==987);
    assert(seek_value(1,1079,1)==877 && seek_value(0,530,0)==1710);
    struct Level volume={0};
    for(int i=0;i<60;i++) adjust(&volume,1);
    assert(volume.value==35);
    adjust(&volume,0);
    assert(volume.muted && volume.value==35);
    for(int i=0;i<60;i++) adjust(&volume,-1);
    assert(!volume.muted && volume.value==0);
    struct Receiver r={0};
    assert(stereo_link(&r,0) && begin_source(&r,BT,0));
    receiver_power(&r,0);
    assert(!r.pending && !r.recover);
    assert(!stereo_link(&r,2) && !stereo_link(&r,0));
}

static void check_navigation(void) {
    static Pixel frame[PIXELS];
    assert(!navigation_frame_visible(0) && !navigation_frame_visible(frame));
    assert(navigation_loading(frame) && !navigation_loading(0));
    // An icon, message or even one non-black pixel outside the spinner
    // region must always pass. Model a broken ring with four cutouts.
    int count=0;
    for(int y=-40;y<=40;y++) for(int x=-40;x<=40;x++) {
        int rr=x*x+y*y;
        if(rr>30*30 && rr<38*38 && x && y) {
            frame[(240+y)*800+400+x]=0x7bef;
            count++;
        }
    }
    assert(count>1400 && navigation_loading(frame));
    frame[240*800+434]=0x07e0;
    assert(!navigation_loading(frame));
    frame[240*800+434]=0x7bef;
    frame[80*800+144]=1;
    assert(!navigation_loading(frame));
    for(int mode=0;mode<2;mode++) {
        Pixel edge=mode ? 0xcd4e : 0xfe71;
        for(int x=199;x<=600;x++) frame[54*800+x]=frame[454*800+x]=edge;
        for(int y=54;y<=454;y++) frame[y*800+199]=frame[y*800+600]=edge;
        assert(navigation_frame_visible(frame));
        frame[55*800+358]=1;
        assert(!navigation_frame_visible(frame));
        frame[55*800+358]=0;
        frame[78*800+600]=0;
        assert(!navigation_frame_visible(frame));
    }
}

static void check_arrival(void) {
    static Pixel frame[PIXELS], backdrop[PIXELS];
    assert(blank(frame) && !notice_state(frame));
    assert(opening_key(TUNE_DOWN,0)==5 && opening_key(TRACK_UP,5)==0);
    assert(opening_key(MEDIA_BUTTON,0)==3 && opening_key(POWER,0)<0);
    assert(opening_key(VOLUME_UP,3)<0 && opening_key(ENTER_BUTTON,5)==5);
    mark_slot(frame,5);
    assert(frame[395*800+733] && !frame[395*800+66]);
    mark_slot(frame,0);
    assert(!frame[395*800+733] && frame[395*800+66]);
    // Unrecognized frames, including other languages, never match.
    frame[117*800+400]=2774;
    assert(!notice_state(frame));
    frame[200*800+220]=0xdefb;
    frame[445*800+182]=1;
    frame[445*800+590]=2;
    backdrop[44]=0x3020;
    style_notice(frame,backdrop);
    assert(frame[44]==0x3020 && frame[200*800+220]==0xdefb);
    assert(frame[445*800+182]==1 && frame[445*800+590]==2);
    struct EarlyClock clock={0};
    clock.alpha[0][CELL]=255;
    render_time(frame,&clock,0); /* midnight, twelve */
    assert(frame[800*CLOCK_Y+CLOCK_X]!=0);
    render_time(frame,&clock,13*60+20);
    assert(clock.minute==800);
}

int main(void) {
    check_map_audio();
    check_navigation();
    check_interactions();
    check_arrival();
    check_profile();
    check_sources();
    assert(bank_destination(SOUND_PAGE)==FAVORITES);
    assert(bank_destination(TUNER)==FAVORITES);
    assert(bank_destination(FAVORITES)==TUNER);
    for (int page=SCENIC; page<PAGE_COUNT; page++) {
        for (int i=0;i<6;i++)
            assert(hit(page,66+i*133,433,1,0)==HOME_KEY+i);
        assert(hit(page,547,36,0,0)==NEXT_FINISH);
        assert(hit(page,799,480,1,0)==IDLE);
        assert(hit(page,-1,200,1,0)==IDLE);
    }
    for(int i=0;i<2;i++) {
        assert(hit(SCENIC,673+i*81,33,0,0)==FOREST+i);
        assert(hit(FINISHES,210+i*380,155,0,0)==FOREST+i);
    }
    for(int i=0;i<6;i++) {
        assert(hit(MENU,133+(i%3)*267,141+(i/3)*160,0,0)==SELECT_FINISH+i);
        assert(hit(FAVORITES,133+(i%3)*267,120+(i/3)*92,1,0)==SLOT1+i);
    }
    assert(hit(SCENIC,170,193,0,0)==SWAP_CLOCK);
    assert(hit(SPLIT,395,394,0,0)==FULL_MAP);
    assert(hit(SPLIT,395,395,0,0)==RADIO_KEY);
    assert(hit(PHONE,515,255,0,0)==CARPLAY_SETTINGS);
    assert(hit(PHONE,515,255,0,1)==PROJECTION);
    assert(hit(PHONE,515,339,0,0)==MEDIA_KEY);
    assert(hit(PHONE,515,339,0,1)==CARPLAY_SETTINGS);
    assert(hit(CABIN,639,355,0,0)==STOCK_CLIMATE);
    for(int i=0;i<6;i++) {
        assert(hit(SIMULATOR,133+i%3*267,148+i/3*102,0,0)==LINK_TEST+i);
        if(i<4) assert(hit(MEDIA_PAGE,100+i*200,339,0,0)==(i==3 ? PHONE_KEY : BLUETOOTH_KEY+i));
    }
    assert(hit(MEDIA_PAGE,515,255,0,0)==BT_SETTINGS);
    assert(hit(MEDIA_PAGE,515,255,0,1)==PLAYER);
    assert(hit(FINISHES,345,335,0,0)==PIN_MEDIA);
    assert(hit(FINISHES,627,335,0,0)==PIN_PHONE);
    for(int i=0;i<3;i++) {
        assert(target(MEDIA_PAGE,413+i*145,250,0,1,1,BT_AUDIO)==PREVIOUS+i);
        for(int p=SOUND_PAGE;p<=SYSTEM_PAGE;p++)
            assert(hit(p,500,128+100*i,0,0)==rows[p-SOUND_PAGE][i]);
    }
    for(int k=0;k<6;k++)
        assert(hit(APPS,133+(k%3)*267,141+(k/3)*160,0,0)==apps[k]);
    assert(hit(TUNER,520,229,0,0)==IDLE);
    assert(hit(TUNER,520,229,1,0)==SCALE);
    assert(hit(TUNER,124,129,1,0)==LOWER);
    assert(hit(TUNER,676,129,1,0)==HIGHER);
    for(int fm=0;fm<=1;fm++) {
        int floor=fm?875:530, ceil=fm?1079:1710, step=fm?2:10;
        int last=floor;
        for (int x=0;x<800;x++) {
            int f=dial_value(fm,x);
            assert(f==last || f==last+step);
            assert(f>=floor && f<=ceil);
            last=f;
        }
        assert(last==ceil);
        assert(step_frequency(fm,ceil,1)==floor);
        assert(step_frequency(fm,floor,0)==ceil);
        for (int f=floor;f<ceil;f+=step)
            assert(step_frequency(fm,f,1)==f+step && step_frequency(fm,f+step,0)==f);
    }
    return 0;
}
