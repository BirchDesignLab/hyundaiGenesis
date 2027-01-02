/* Return to the page the driver actually came from. There is at most
 * one entry per page, even after repeated switching between two tabs. */
struct Trail {
    int path[PAGE_COUNT], depth;
    int cursor[PAGE_COUNT];
};

// E543 delivers two independent settings. Remember the sensor even while
// a forced mode is active, so returning to Automatic is immediate.
enum { AUTOMATIC, DAYLIGHT, NIGHT };
struct Illumination { int mode, lamps; };
static int dark(struct Illumination light) {
    return light.mode==NIGHT || (light.mode==AUTOMATIC && light.lamps);
}

static void visit(struct Trail *trail,int current,int next) {
    if(next==SCENIC) { trail->depth=0; return; }
    if(current==next) return;
    /* Revisiting Map from Favorites should put Favorites one Back away.
     * Drop the older Map entry, keeping everything visited since. */
    int n=0;
    for(int i=0;i<trail->depth;i++)
        if(trail->path[i]!=next && trail->path[i]!=current) trail->path[n++]=trail->path[i];
    trail->path[n++]=current;
    trail->depth=n;
}

static int pop_page(struct Trail *trail) {
    return trail->depth ? trail->path[--trail->depth] : SCENIC;
}

/* The rotary focus lands in the same rectangles as touch. Resolve the
 * action when Enter is pressed, including changed projection state. */
static int choices(int p) {
    if(p==MENU || p==APPS || p==FAVORITES || p==SIMULATOR) return 6;
    if(p>=SOUND_PAGE && p<=SYSTEM_PAGE) return 3;
    if(p==FINISHES) return 6;
    if(p==PHONE) return 2;
    if(p==MEDIA_PAGE) return 4;
    return 0;
}
struct Focus { int x,y,w,h; };
static struct Focus location(int p,int i) {
    if(i<0 || i>=choices(p)) return (struct Focus){0};
    if(p==MEDIA_PAGE) return (struct Focus){108+195*i,340,182,67};
    if(p==PHONE) return (struct Focus){557,256+83*i,431,70};
    if(p==FINISHES) {
        if(i<2) return (struct Focus){210+380*i,145,368,143};
        return (struct Focus){360+284*((i-2)%2),265+76*((i-2)/2),246,69};
    }
    if(p>=SOUND_PAGE && p<=SYSTEM_PAGE) return (struct Focus){534,131+i*100,470,86};
    int x=133+267*(i%3), row=i/3;
    if(p==FAVORITES) return (struct Focus){x,120+92*row,236,81};
    if(p==SIMULATOR) return (struct Focus){x,145+109*row,242,100};
    return (struct Focus){x,150+160*row,250,146};
}
static int turn(int index,int direction,int count) {
    return count ? (index+direction+count)%count : 0;
}
static int dock_index(int p,int carplay) {
    if((p==MEDIA_PAGE && carplay) || (p==PHONE && !carplay)) return -1;
    return p==FAVORITES ? TUNER : submenu(p) ? MENU : p==MEDIA_PAGE ? PHONE : p;
}

/* A short ease-out in a four-pixel margin. Content and hit regions
 * change on release. No queue, screen capture, or fixed frame count. */
enum { TRAVEL_MS=135 };
static int position(int from,int to,unsigned elapsed) {
    if(elapsed>=TRAVEL_MS) return to;
    int left=TRAVEL_MS-(int)elapsed;
    return to+(from-to)*left*left/(TRAVEL_MS*TRAVEL_MS);
}

#include "../stations.h"
static int seek_value(int fm_band,int value,int up) {
    int low=fm_band ? 875 : 530, step=fm_band ? 2 : 10;
    return low+step*signal_channel(fm_band,(value-low)/step,up);
}

// The map's bottom row follows the confirmed source, independent of the
// tab the driver last browsed in Media. Recheck on release as for the dial.
enum Strip { SILENT, BROADCAST, TRACK, WAITING, INTERRUPTED };
static enum Strip strip_mode(const struct Receiver *r) {
    if(suspended(r)) return INTERRUPTED;
    if(r->pending && !(r->pending==r->source && radio_band(r->source) && r->goal>0)) return WAITING;
    if(r->enabled && radio_band(r->source) && r->frequency) return BROADCAST;
    if(r->enabled && ((r->source==BT && r->available) || r->source==USB)) return TRACK;
    return SILENT;
}
static int strip_key(enum Strip mode, int x, int y) {
    if(x<MAP_WIDTH || x>=800 || y<AUDIO_TOP || y>=DOCK) return IDLE;
    if(mode==BROADCAST)
        return x<498 ? MAP_SEEK_BACK : x<598 ? MAP_FM : x<698 ? MAP_AM : MAP_SEEK_FORWARD;
    if(mode==TRACK) return x<531 ? PREVIOUS : x<665 ? PLAY : NEXT;
    if(mode==SILENT) return x<531 ? MAP_FM : x<665 ? MAP_AM : MEDIA_KEY;
    return IDLE;
}

struct Level { int value, muted; };
static void adjust(struct Level *volume,int direction) {
    if(!direction) { volume->muted=!volume->muted; return; }
    volume->muted=0;
    if(direction>0 && volume->value<35) volume->value++;
    if(direction<0 && volume->value>0) volume->value--;
}
