/* ARM32 Android 2.3 VM display module. Use the stock software allocator and
 * its copy-to-framebuffer path. The E543 window manager needs a buffer count
 * that the generic HAL leaves in a reserved slot. Provide two software
 * buffers for one physical scanout. No GPU, page flipping or overlay support.
 * Build freestanding against the guest's libdl, libc and liblog. */
extern void *dlopen(const char *, int);
extern void *dlsym(void *, const char *);
extern int strcmp(const char *, const char *);
extern int pthread_once(volatile int *, void (*)(void));
extern int __android_log_print(int, const char *, const char *, ...);

typedef struct module Module;
typedef struct {
    unsigned tag, version;
    Module *owner;
    unsigned reserved[12];
    int (*close)(void *);
} Device;

typedef struct {
    Device device;
    unsigned flags, width, height, stride, format;
    float xdpi, ydpi, fps;
    int min_interval, max_interval, buffer_count;
    unsigned reserved[7];
    int (*interval)(void *, int);
    void *update_rect;
    int (*post)(void *, const void *);
    void *composition_complete;
    void *spare[8];
} Screen;

typedef struct {
    int (*open)(const Module *, const char *, Device **);
} Methods;

struct module {
    unsigned tag, version;
    const char *id, *name, *author;
    const Methods *methods;
    void *dso;
    unsigned reserved[25];
    int (*attach)(const Module *, const void *);
    int (*detach)(const Module *, const void *);
    int (*lock)(const Module *, const void *, int, int, int, int, int, void **);
    int (*unlock)(const Module *, const void *);
    void *perform;
    void *spare[7];
};

_Static_assert(__builtin_offsetof(Screen, buffer_count) == 104, "E543 framebuffer ABI");
_Static_assert(__builtin_offsetof(Screen, post) == 144, "Android framebuffer ABI");
_Static_assert(__builtin_offsetof(Module, attach) == 128, "Android module ABI");

static const Module *generic;

static void initialize(void) {
    void *lib = dlopen("/system/lib/hw/gralloc.default.so", 2);
    if (lib) generic = dlsym(lib, "HMI");
    if (!generic || strcmp(generic->id, "gralloc")) {
        generic = 0;
        __android_log_print(6, "LabDisplay", "Generic allocator unavailable");
    }
}

static int ready(void) {
    /* Gingerbread's linker holds a lock during shared library startup. */
    static volatile int once;
    return pthread_once(&once, initialize) == 0 && generic;
}

#include "arrival.h"
#include "navigation.h"
extern int access(const char *, int);
static int (*stock_post)(void *,const void *);
static Pixel original[PIXELS], background[PIXELS];
static const Pixel *front;

/* A synchronous virtual framebuffer can keep the launcher's presentation
 * until there is something to scan out. Never delay a call to the compositor
 * or erase a real window. This path is installed only for Birch. */
struct Time { long sec, ns; };
extern int clock_gettime(int,struct Time *);
static int map_post(void *screen,const void *handle) {
    static unsigned since, skipped;
    if(navigation_frame_visible(front)) {
        struct Time t;
        void *pixels=0;
        if(!clock_gettime(1,&t)) {
            unsigned now=(unsigned)t.sec*1000+(unsigned)t.ns/1000000;
            if(!since) since=now;
            if(now-since<MAP_GRACE_MS && !generic->lock(generic,handle,3,0,0,800,480,&pixels)) {
                int wait=navigation_loading(pixels);
                generic->unlock(generic,handle);
                if(wait) {
                    if(!skipped++) __android_log_print(4,"LabDisplay","Map transition");
                    return 0;
                }
            }
            if(skipped) __android_log_print(4,"LabDisplay","Map release %u ms %u buffers",now-since,skipped);
        }
    }
    since=skipped=0;
    return stock_post(screen,handle);
}

/* The software allocator clears simplefb during its first open. Reinstate
 * the opening tile only on an untouched black panel, before the first UI. */
static int opening_art(Pixel *target) {
    if(!artwork("/birch/arrival.gz",target)) return 0;
    struct EarlyClock clock;
    start_clock(target,&clock);
    int fd=open("/dev/birch/start",0);
    if(fd>=0) {
        unsigned char slot;
        if(read(fd,&slot,1)==1 && slot<6) mark_slot(target,slot);
        close(fd);
    }
    return 1;
}
static int arrival_post(void *screen,const void *handle) {
    /* The generic HAL posts synchronously into the single scanout. Restore
     * its source immediately, so a partial redraw still sees stock pixels. */
    static int calls, loaded, presented;
    void *pixels=0;
    if(++calls>96 || navigation_frame_visible(front)) {
        ((Screen *)screen)->post=map_post;
        return map_post(screen,handle);
    }
    if(generic->lock(generic,handle,0x33,0,0,800,480,&pixels)) return stock_post(screen,handle);
    int state=pixels ? notice_state(pixels) : 0;
    if(pixels && !presented && blank(pixels)) {
        if(opening_art(background)) {
            memcpy(original,pixels,BYTES);
            memcpy(pixels,background,BYTES);
            state=-1;
        }
    } else presented=1;
    if(state>0 && !loaded) loaded=artwork("/birch/notice.gz",background);
    if(state && loaded) {
        memcpy(original,pixels,BYTES);
        style_notice(pixels,background);
        __android_log_print(4,"LabDisplay","Birch notice style %d",state);
    }
    generic->unlock(generic,handle);
    int result=stock_post(screen,handle);
    if((state<0 || (state && loaded)) && !generic->lock(generic,handle,0x30,0,0,800,480,&pixels)) {
        memcpy(pixels,original,BYTES);
        generic->unlock(generic,handle);
    }
    return result;
}

static int open_device(const Module *module, const char *name, Device **out) {
    (void)module;
    if (!ready()) return -19;
    int themed=!strcmp(name,"fb0") && !stock_post && !access("/birch/notice.gz",4);
    // Do disk reads before the allocator clears the previous display.
    int arrival=themed && opening_art(background);
    int result = generic->methods->open(generic, name, out);
    if (result != 0 || strcmp(name, "fb0")) return result;
    Screen *screen = (Screen *)*out;
    if (screen->width != 800 || screen->height != 480 || screen->format != 4 ||
        screen->stride != 800 || !screen->post || screen->buffer_count != 0) {
        screen->device.close(screen);
        *out = 0;
        return -22;
    }
    if(themed) {
        Pixel *frame=scanout();
        if(frame) {
            if(arrival && blank(frame)) memcpy(frame,background,BYTES);
            front=frame;
        }
        stock_post=screen->post;
        screen->post=arrival_post;
    }
    screen->buffer_count = 2;
    __android_log_print(4, "LabDisplay", "800x480 RGB565, two software buffers");
    return 0;
}

static int attach(const Module *m, const void *handle) {
    (void)m;
    return ready() ? generic->attach(generic, handle) : -19;
}

static int detach(const Module *m, const void *handle) {
    (void)m;
    return ready() ? generic->detach(generic, handle) : -19;
}

static int lock(const Module *m, const void *handle, int usage, int x, int y,
                int w, int h, void **pixels) {
    (void)m;
    return ready() ? generic->lock(generic, handle, usage, x, y, w, h, pixels) : -19;
}

static int unlock(const Module *m, const void *handle) {
    (void)m;
    return ready() ? generic->unlock(generic, handle) : -19;
}

static const Methods methods = {open_device};
Module HMI = {
    .tag = 0x48574d54, .version = 1, .id = "gralloc", .name = "Virtual RGB565",
    .author = "Gen4 lab", .methods = &methods, .attach = attach, .detach = detach,
    .lock = lock, .unlock = unlock
};
