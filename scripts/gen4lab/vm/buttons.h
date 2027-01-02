/* Fixed virtual controls. Keep numeric order in sync with live.py. */
enum { POLL, DOWN, MOVE, UP, HOME, MAP, MENUS, SETUP };
enum { FRONT=16, POWER=FRONT, RADIO_BUTTON, MEDIA_BUTTON, SEEK_DOWN, SEEK_UP,
       TUNE_DOWN, ENTER_BUTTON, TUNE_UP, BACK_BUTTON, VOLUME_DOWN, VOLUME_UP, MUTE_BUTTON };
enum { WHEEL=32, MODE_BUTTON=WHEEL, TRACK_DOWN, TRACK_UP, QUIETER, LOUDER, MUTE_WHEEL };
static inline int volume_key(int op) {
    return (op>=VOLUME_DOWN && op<=MUTE_BUTTON) || (op>=QUIETER && op<=MUTE_WHEEL);
}
/* Return a dock column only. No early control operates the tuner,
 * playback, the clock, or a later Android window. */
static inline int opening_key(int key,int slot) {
    switch(key) {
        case HOME: return 0;
        case MAP: return 1;
        case RADIO_BUTTON: return 2;
        case MEDIA_BUTTON: return 3;
        case MENUS: return 5;
        case TUNE_UP: case TRACK_UP: case SEEK_UP: return (slot+1)%6;
        case TUNE_DOWN: case TRACK_DOWN: case SEEK_DOWN: return (slot+5)%6;
        case ENTER_BUTTON: return slot;
        case BACK_BUTTON: return 0;
        default: return -1;
    }
}
/* A single byte between the virtual front panel and the foreground
 * launcher. Only the shell user can bind within /dev/birch. */
struct PanelAddress { unsigned short family; char path[48]; };
static const struct PanelAddress sender={1,"/dev/birch/keys"};
static const struct PanelAddress dashboard={1,"\0birch.display"};
extern int socket(int,int,int);
extern int bind(int,const void *,unsigned);
extern int close(int);
#define DEST_LEN (2 + sizeof("\0birch.display") - 1)
#define KEYS_LEN (2 + sizeof("/dev/birch/keys"))
