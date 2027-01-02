/* Geometry shared by the ARM View and the host-side input tests.
 * Coordinates are physical pixels on the Gen4 panel. */
enum Page { SCENIC, SPLIT, TUNER, PHONE, CLIMATE_APP, MENU, FINISHES, FAVORITES };
enum Key {
    IDLE, HOME_KEY, MAP_KEY, RADIO_KEY, PHONE_KEY, CLIMATE_KEY, MENU_KEY,
    SELECT_FINISH, SOUND, DISPLAY, CONNECTIONS, SETUP, ALL_APPS,
    FOREST, WALNUT, EMERALD, ANALOG, DIGITAL, NEXT_FINISH, SWAP_CLOCK,
    FULL_MAP, STOCK_TUNER, FM_KEY, AM_KEY, SCALE, LOWER, HIGHER,
    CARPLAY_SETTINGS, PROJECTION, BANK, SLOT1, SLOT2, SLOT3, SLOT4, SLOT5, SLOT6
};
enum { DOCK = 395, TUNE_LEFT = 63, TUNE_RIGHT = 737 };
static int radio_key(int x) {
    return x<185 ? FM_KEY : x<365 ? AM_KEY : x<580 ? BANK : STOCK_TUNER;
}
static int target(int page, int x, int y, int on_air, int connected) {
    if (x < 0 || x >= 800 || y < 0 || y >= 480) return IDLE;
    if (y >= DOCK) return HOME_KEY + x*6/800;
    if (page == SPLIT && x < 396) return FULL_MAP;
    if (y < 68 && x >= 449 && x < 624) return NEXT_FINISH;
    if (page==SCENIC && y<68 && x>=630) return FOREST+(x-630)*3/170;
    switch(page) {
        case SCENIC:
            if (x < 334 && y >= 65) return SWAP_CLOCK;
            if (x >= 385 && y >= 265) return RADIO_KEY;
            break;
        case SPLIT:
            if (y >= 259) return RADIO_KEY;
            break;
        case FAVORITES:
            if (y>=306) return radio_key(x);
            if (y>=79 && y<261) return SLOT1 + x*3/800 + (y>=170 ? 3 : 0);
            break;
        case TUNER:
            if (y >= 306) return radio_key(x);
            if (on_air && y >= 191) return SCALE;
            if (on_air && y >= 74 && (x<218 || x>=582)) return x<218 ? LOWER : HIGHER;
            break;
        case PHONE:
            if (x>=329 && y>=251 && y<368) return connected ? PROJECTION : CARPLAY_SETTINGS;
            break;
        case MENU:
            if (y>=71) return SELECT_FINISH + x*3/800 + (y>=230 ? 3 : 0);
            break;
        case FINISHES:
            if (y>=75 && y<282) return FOREST + x*3/800;
            if (y>=299 && y<378 && x>=220) return x<500 ? ANALOG : DIGITAL;
            break;
    }
    return IDLE;
}

/* Frequencies in tenths of MHz on FM and kHz on AM. Only exact channel
 * detents are sent to the receiver. A drag is committed once on release. */
static int dial_value(int fm, int x) {
    int width = TUNE_RIGHT-TUNE_LEFT;
    if (x<TUNE_LEFT) x=TUNE_LEFT;
    if (x>TUNE_RIGHT) x=TUNE_RIGHT;
    int channel = ((x-TUNE_LEFT)*(fm ? 102 : 118)+width/2)/width;
    return fm ? 875+2*channel : 530+10*channel;
}

static int step_frequency(int fm, int value, int up) {
    int min = dial_value(fm,TUNE_LEFT), max = dial_value(fm,TUNE_RIGHT);
    int step = fm ? 2 : 10;
    return up ? (value>=max ? min : value+step) : (value<=min ? max : value-step);
}
