/* Pure layout and North American dial checks. No firmware or Android runtime. */
#include <assert.h>
#include "../scripts/gen4lab/vm/home/controls.h"

int main(void) {
    for (int page=SCENIC; page<=FAVORITES; page++) {
        for (int i=0;i<6;i++)
            assert(target(page,66+i*133,433,1,0)==HOME_KEY+i);
        assert(target(page,547,36,0,0)==NEXT_FINISH);
        assert(target(page,799,480,1,0)==IDLE);
        assert(target(page,-1,200,1,0)==IDLE);
    }
    for(int i=0;i<3;i++) {
        assert(target(SCENIC,658+i*56,33,0,0)==FOREST+i);
        assert(target(FINISHES,133+i*267,155,0,0)==FOREST+i);
    }
    for(int i=0;i<6;i++) {
        assert(target(MENU,133+(i%3)*267,141+(i/3)*160,0,0)==SELECT_FINISH+i);
        assert(target(FAVORITES,133+(i%3)*267,120+(i/3)*92,1,0)==SLOT1+i);
    }
    assert(target(SCENIC,170,193,0,0)==SWAP_CLOCK);
    assert(target(SPLIT,395,394,0,0)==FULL_MAP);
    assert(target(SPLIT,395,395,0,0)==RADIO_KEY);
    assert(target(PHONE,515,315,0,0)==CARPLAY_SETTINGS);
    assert(target(PHONE,515,315,0,1)==PROJECTION);
    assert(target(TUNER,520,229,0,0)==IDLE);
    assert(target(TUNER,520,229,1,0)==SCALE);
    assert(target(TUNER,124,129,1,0)==LOWER);
    assert(target(TUNER,676,129,1,0)==HIGHER);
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
