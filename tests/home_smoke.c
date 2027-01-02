/* Pure layout and North American dial checks. No firmware or Android runtime. */
#include <assert.h>
#include "../scripts/gen4lab/vm/home/controls.h"

#include "../scripts/gen4lab/vm/home/driver.h"
#include "../scripts/gen4lab/vm/home/signals.h"

static void check_profile(void) {
    unsigned char data[RECORD_SIZE];
    struct Driver in={2,1,1,{{FM,875},{FM,1079},{AM,530},{AM,1710},{0,0},{FM,987}}},out={0};
    assert(encode_driver(&in,data) && decode_driver(&out,data));
    assert(out.finish==2 && out.digital && out.carplay);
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
static void check_sources(void) {
    struct AudioLink link={0};
    assert(!connect_audio(&link,0,0));
    assert(connect_audio(&link,1,0));
    assert(!connect_audio(&link,1,0));
    link.playing=1;
    assert(!connect_audio(&link,0,0) && !link.playing);
    assert(!connect_audio(&link,1,0));
    link=(struct AudioLink){0};
    assert(!connect_audio(&link,1,1) && !connect_audio(&link,1,0));
    assert(!temperatures(0,0,0,0,0).driver);
    assert(!temperatures(70,69,255,1,0).passenger);
    assert(temperatures(72,69,3,1,1).driver==72);
}
static int hit(int page,int x,int y,int on_air,int connected) {
    return target(page,x,y,on_air,connected,0,BT_AUDIO);
}

int main(void) {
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
    for(int i=0;i<3;i++) {
        assert(hit(SCENIC,658+i*56,33,0,0)==FOREST+i);
        assert(hit(FINISHES,133+i*267,155,0,0)==FOREST+i);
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
