/* Geometry shared by the ARM View and the host-side input tests.
 * Coordinates are physical pixels on the Gen4 panel. */
enum Page { SCENIC, SPLIT, TUNER, PHONE, CABIN, MENU, FINISHES, FAVORITES, MEDIA_PAGE,
            SOUND_PAGE, DISPLAY_PAGE, LINKS_PAGE, SYSTEM_PAGE, APPS, SIMULATOR, PAGE_COUNT };
enum Key {
    IDLE, HOME_KEY, MAP_KEY, RADIO_KEY, DOCK_KEY, CLIMATE_KEY, MENU_KEY,
    SELECT_FINISH, SOUND, DISPLAY, CONNECTIONS, SYSTEM, ALL_APPS,
    FOREST, WALNUT, ANALOG, DIGITAL, NEXT_FINISH, SWAP_CLOCK,
    FULL_MAP, STOCK_TUNER, FM_KEY, AM_KEY, SCALE, LOWER, HIGHER,
    CARPLAY_SETTINGS, PROJECTION, BANK, SLOT1, SLOT2, SLOT3, SLOT4, SLOT5, SLOT6,
    PIN_MEDIA, PIN_PHONE, PLAYING, BACK_KEY, STOCK_CLIMATE, MEDIA_KEY, PHONE_KEY,
    STOCK_SOUND, STOCK_DISPLAY, STOCK_LINKS, STOCK_SETUP, STOCK_APPS, STOCK_CLOCK, INFO,
    BT_SETTINGS, BLUETOOTH_KEY, USB_KEY, AUX_KEY, PREVIOUS, PLAY, NEXT, PLAYER,
    EDIT_FAVORITES, CANCEL_EDIT, REMOVE_STATION,
    PREVIEW, LINK_TEST, CALL_TEST, PROJECTION_TEST, USB_TEST, LATE_TEST, RETURN_TEST,
    MAP_FM, MAP_AM, MAP_SEEK_BACK, MAP_SEEK_FORWARD
};
enum Input { BT_AUDIO, USB_AUDIO, AUX_AUDIO };
static const int apps[]={MEDIA_KEY, PHONE_KEY, CLIMATE_KEY, FULL_MAP, STOCK_TUNER, STOCK_APPS};
static const int rows[][3]={
    {MEDIA_KEY, BANK, STOCK_SOUND},
    {SWAP_CLOCK, SELECT_FINISH, STOCK_DISPLAY},
    {BT_SETTINGS, PHONE_KEY, STOCK_LINKS},
    {STOCK_CLOCK, INFO, STOCK_SETUP}
};
static int submenu(int p) {
    return p==FINISHES || p==FAVORITES || p>=SOUND_PAGE;
}
static int bank_destination(int page) {
    return page==FAVORITES ? TUNER : FAVORITES;
}
enum { DOCK = 395, MAP_WIDTH = 396, AUDIO_TOP = 307, TUNE_LEFT = 63, TUNE_RIGHT = 737 };
static int radio_key(int x) {
    return x<185 ? FM_KEY : x<365 ? AM_KEY : x<580 ? BANK : STOCK_TUNER;
}
static int target(int page, int x, int y, int on_air, int connected, int controls, int input) {
    if (x < 0 || x >= 800 || y < 0 || y >= 480) return IDLE;
    if (y >= DOCK) return HOME_KEY + x*6/800;
    if (page == SPLIT && x < MAP_WIDTH) return FULL_MAP;
    if (submenu(page) && y<69 && x<79) return BACK_KEY;
    if (y < 68 && x >= 449 && x < 624) return NEXT_FINISH;
    if (page==SCENIC && y<68 && x>=630) return x<715 ? FOREST : WALNUT;
    switch(page) {
        case SCENIC:
            if (x < 334 && y >= 65) return SWAP_CLOCK;
            if (x >= 385 && y >= 265) return PLAYING;
            break;
        case SPLIT:
            if (y >= 166 && y < AUDIO_TOP) return PLAYING;
            break;
        case FAVORITES:
            if(y<68 && x>=324 && x<440) return EDIT_FAVORITES;
            if (y>=306) return radio_key(x);
            if (y>=79 && y<261) return SLOT1 + x*3/800 + (y>=170 ? 3 : 0);
            break;
        case TUNER:
            if (y >= 306) return radio_key(x);
            if (on_air && y >= 191) return SCALE;
            if (on_air && y >= 74 && (x<218 || x>=582)) return x<218 ? LOWER : HIGHER;
            break;
        case PHONE:
            if (x>=331 && x<769 && y>=218 && y<294) return connected ? PROJECTION : CARPLAY_SETTINGS;
            if (x>=331 && x<769 && y>=300 && y<379) return connected ? CARPLAY_SETTINGS : MEDIA_KEY;
            break;
        case MEDIA_PAGE:
            if (y>=306) return x<200 ? BLUETOOTH_KEY : x<400 ? USB_KEY : x<600 ? AUX_KEY : PHONE_KEY;
            if (x>=340 && x<777 && y>=207 && y<294) {
                if (controls) return x<485 ? PREVIOUS : x<631 ? PLAY : NEXT;
                return input==BT_AUDIO && !connected ? BT_SETTINGS : PLAYER;
            }
            if (x<330 && y>=72 && controls) return PLAY;
            break;
        case CABIN:
            if (y>=307 && x>=514) return STOCK_CLIMATE;
            break;
        case MENU:
            if (y>=71) return SELECT_FINISH + x*3/800 + (y>=230 ? 3 : 0);
            break;
        case SIMULATOR:
            if(y>=94 && y<311) return LINK_TEST + x*3/800 + (y>=203 ? 3 : 0);
            break;
        case APPS:
            if (y>=71) return apps[x*3/800 + (y>=230 ? 3 : 0)];
            break;
        case SOUND_PAGE: case DISPLAY_PAGE: case LINKS_PAGE: case SYSTEM_PAGE:
            if(x>=300 && y>=81 && y<381) return rows[page-SOUND_PAGE][(y-81)/100];
            break;
        case FINISHES:
            if (y>=75 && y<227) return x<400 ? FOREST : WALNUT;
            if (y>=231 && y<305 && x>=220) return x<500 ? ANALOG : DIGITAL;
            if (y>=307 && y<385 && x>=220) return x<500 ? PIN_MEDIA : PIN_PHONE;
            break;
    }
    return IDLE;
}

static int edit_target(int hit, int x, int y, int selected) {
    if(y>=307 && y<384 && x>=30 && x<770)
        return x<400 ? CANCEL_EDIT : selected ? REMOVE_STATION : IDLE;
    if(hit==FM_KEY || hit==AM_KEY || hit==BANK || hit==STOCK_TUNER) return IDLE;
    return hit;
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
