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

static int open_device(const Module *module, const char *name, Device **out) {
    (void)module;
    if (!ready()) return -19;
    int result = generic->methods->open(generic, name, out);
    if (result != 0 || strcmp(name, "fb0")) return result;
    Screen *screen = (Screen *)*out;
    if (screen->width != 800 || screen->height != 480 || screen->format != 4 ||
        screen->stride != 800 || !screen->post || screen->buffer_count != 0) {
        screen->device.close(screen);
        *out = 0;
        return -22;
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
