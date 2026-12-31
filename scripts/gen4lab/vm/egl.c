/* Experimental ARM32 EGL device for the networkless QEMU guest.
 * One offscreen graphics context, backed by the isolated Mesa worker.
 * The system compositor continues to use the stock ES1 implementation. */
extern int open(const char *, int, ...);
extern int close(int);
extern int read(int, void *, unsigned);
extern int write(int, const void *, unsigned);
extern void *memcpy(void *, const void *, unsigned);
extern int __android_log_print(int, const char *, const char *, ...);
#define LOG(...) __android_log_print(4, "LabEGL", __VA_ARGS__)
typedef unsigned U;
typedef struct { U op, bytes, args[10]; } Call;
static int port = -1;
typedef struct {
    int width, height, stride, format;
    void *bits;
    U reserved[6];
} Buffer;
extern int ANativeWindow_setBuffersGeometry(void *, int, int, int);
extern int ANativeWindow_lock(void *, Buffer *, void *);
extern int ANativeWindow_unlockAndPost(void *);
extern void ANativeWindow_acquire(void *);
extern void ANativeWindow_release(void *);
static void *display;
enum { WINDOW = 256 };
static unsigned char pixels[480 * 800 * 4];

static int transfer(int output, void *data, U n) {
    char *p = data;
    while (n) {
        int count = output ? write(port, p, n) : read(port, p, n);
        if (count <= 0) return 0;
        n -= count;
        p += count;
    }
    return 1;
}

static U exchange(Call cmd, const void *data, void *out, U limit) {
    U reply[2];
    if (port < 0 || cmd.bytes > 16 * 1024 * 1024) return 0;
    if (!transfer(1, &cmd, sizeof(cmd)) || !transfer(1, (void *)data, cmd.bytes) ||
        !transfer(0, reply, sizeof(reply)) || reply[1] > limit ||
        (cmd.op == 51 && !((reply[0] == 1 && reply[1] == limit) || (reply[0] == 2 && !reply[1]))) ||
        !transfer(0, out, reply[1])) {
        LOG("transport failed on %u", cmd.op);
        close(port);
        port = -1;
        return 0;
    }
    return reply[0];
}

#include "gl_batch.inc"
static U pending;

static U request(Call cmd, const void *data, void *out, U limit) {
    if (port < 0 || cmd.bytes > 16 * 1024 * 1024 || (cmd.bytes && !data)) return 0;
    U size = sizeof(cmd) + cmd.bytes;
    int defer = cmd.op < sizeof(can_batch) && can_batch[cmd.op] && !out && !limit && size <= sizeof(queue);
    if (pending && (!defer || pending + size > sizeof(queue))) {
        U bytes = pending;
        pending = 0;
        if (!exchange((Call){.op=50, .bytes=bytes}, queue, 0, 0)) return 0;
    }
    if (!defer) return exchange(cmd, data, out, limit);
    /* The application can immediately reuse stack memory and client arrays. */
    memcpy(queue + pending, &cmd, sizeof(cmd));
    if (cmd.bytes) memcpy(queue + pending + sizeof(cmd), data, cmd.bytes);
    pending += size;
    return 0;
}

typedef struct { U rgba, depth, stencil, samples; } Config;
static const Config modes[] = {
    {0, 0, 0, 0}, {0, 16, 0, 0}, {0, 24, 0, 0}, {0, 24, 8, 0},
    {0, 0, 0, 4}, {0, 16, 0, 4}, {1, 24, 8, 4}, {1, 24, 0, 4},
    {1, 0, 0, 0}, {1, 16, 0, 0}, {1, 24, 0, 0}, {0, 24, 0, 4},
    {0, 24, 8, 4}, {0, 32, 0, 4}
};
enum { MODES = sizeof(modes) / sizeof(modes[0]), NONE = 0x3038 };
static int error = 0x3000;
static int fail(int e) { error = e; return 0; }
int eglGetError(void) { int e = error; error = 0x3000; return e; }
int eglGetDisplay(int display) { return display == 0; }
int eglInitialize(int d, int *major, int *minor) {
    if (!d) return fail(0x3008);
    if (major) *major = 1;
    if (minor) *minor = 4;
    LOG("offscreen driver ready");
    return 1;
}
int eglTerminate(int d) { return d != 0; }
const char *eglQueryString(int d, int name) {
    if (!d) return 0;
    switch (name) {
    case 0x3053: return "Gen4 Lab";
    case 0x3054: return "1.4";
    case 0x3055: return "";
    case 0x308D: return "OpenGL_ES";
    default: return 0;
    }
}
void *eglGetProcAddress(const char *name) { (void)name; return 0; }
int eglGetConfigAttrib(int d, int id, int key, int *value) {
    if (!d || id < 1 || id > MODES || !value) return 0;
    const Config *c = &modes[id - 1];
    int v;
    switch (key) {
    case 0x3020: v = c->rgba ? 32 : 16; break;
    case 0x3021: v = c->rgba ? 8 : 0; break;
    case 0x3022: case 0x3024: v = c->rgba ? 8 : 5; break;
    case 0x3023: v = c->rgba ? 8 : 6; break;
    case 0x3025: v = c->depth; break;
    case 0x3026: v = c->stencil; break;
    case 0x3027: case 0x3034: v = NONE; break;
    case 0x3028: v = id; break;
    case 0x3029: v = 480; break;
    case 0x302a: v = 800 * 480; break;
    case 0x302b: v = 800; break;
    case 0x302e: v = c->rgba ? 1 : 4; break;
    case 0x3031: v = c->samples; break;
    case 0x3032: v = !!c->samples; break;
    case 0x3033: v = 5; break; /* window and pbuffer */
    case 0x303f: v = 0x308e; break;
    case 0x3040: v = 4; break; /* ES2 */
    default: v = 0;
    }
    *value = v;
    return 1;
}

int eglChooseConfig(int d, const int *attrs, int *configs, int capacity, int *count) {
    if (!d || !count) return 0;
    int target = 0, render = 1, surface = 4;
    for (const int *p = attrs; p && *p != NONE; p += 2) {
        if (p[0] == 0x3028) target = p[1];
        if (p[0] == 0x3040) render = p[1];
        if (p[0] == 0x3033) surface = p[1];
    }
    *count = 0;
    if (target > 0) LOG("requested config %d", target);
    if (target <= 0 && (render != 4 || (surface & ~5))) return 1;
    for (int i = 1; i <= MODES && (!configs || *count < capacity); ++i) {
        if (target > 0 && target != i) continue;
        int ok = 1;
        if (target <= 0) {
            for (const int *p = attrs; p && *p != NONE; p += 2) {
                int value;
                if (p[1] >= 0 && (!eglGetConfigAttrib(d, i, p[0], &value) || value < p[1])) ok = 0;
            }
        }
        if (ok) {
            if (configs) configs[*count] = i;
            ++*count;
        }
    }
    return 1;
}

int eglGetConfigs(int d, int *configs, int capacity, int *count) {
    if (!d || !count) return 0;
    *count = !configs || capacity > MODES ? MODES : capacity;
    if (configs) for (int i = 0; i < *count; ++i) configs[i] = i + 1;
    return 1;
}

int eglCreateContext(int d, int id, int shared, const int *attrs) {
    int version = 1;
    for (const int *p = attrs; p && *p != NONE; p += 2)
        if (*p == 0x3098) version = p[1];
    LOG("context config %d ES%d", id, version);
    if (!d || shared || id < 1 || id > MODES || version != 2 || port >= 0)
        return fail(0x3009);
    port = open("/dev/vport0p2", 2);
    pending = 0;
    if (port < 0) { LOG("port unavailable"); return fail(0x3003); }
    Config c = modes[id - 1];
    if (!request((Call){1, 0, {c.rgba, c.depth, c.stencil, c.samples}}, 0, 0, 0)) {
        if (port >= 0) close(port);
        port = -1;
        return fail(0x3003);
    }
    LOG("Mesa context ready");
    return id;
}

int eglDestroyContext(int d, int ctx) {
    if (port >= 0 && d && ctx) {
        request((Call){.op=2}, 0, 0, 0);
        if (port >= 0) close(port);
        port = -1;
    }
    return 1;
}
int eglCreatePbufferSurface(int d, int id, const int *attrs) {
    int w = 0, h = 0;
    for (const int *p = attrs; p && *p != NONE; p += 2) {
        if (*p == 0x3057) w = p[1];
        if (*p == 0x3056) h = p[1];
    }
    LOG("pbuffer %dx%d", w, h);
    return d && w == 800 && h == 480 && port >= 0 ? id : fail(0x3009);
}
int eglCreateWindowSurface(int d, int id, void *window, const int *attrs) {
    (void)attrs;
    LOG("window requested");
    if (!d || !window || display || id < 1 || id > MODES || port < 0) return fail(0x3009);
    if (ANativeWindow_setBuffersGeometry(window, 800, 480, modes[id-1].rgba ? 1 : 4))
        return fail(0x300b);
    ANativeWindow_acquire(window);
    display = window;
    LOG("Android window ready");
    return id | WINDOW;
}
int eglDestroySurface(int d, int s) {
    if (s & WINDOW && display) {
        ANativeWindow_release(display);
        display = 0;
    }
    return d && s;
}
int eglMakeCurrent(int d, int draw, int read_s, int ctx) {
    return d && ((!ctx && !draw && !read_s) || (port >= 0 && ctx == (draw & ~WINDOW) && draw == read_s));
}
int eglQuerySurface(int d, int surface, int key, int *v) {
    if (!d || !surface || !v) return 0;
    *v = key == 0x3057 ? 800 : key == 0x3056 ? 480 : key == 0x3028 ? surface & ~WINDOW : 0;
    return 1;
}
int eglQueryContext(int d, int ctx, int key, int *v) {
    if (!d || !ctx || !v) return 0;
    *v = key == 0x3098 ? 2 : key == 0x3028 ? ctx : 0;
    return 1;
}
int eglSwapBuffers(int d, int s) {
    static U posted;
    if (!d || !s || !request((Call){.op=3}, 0, 0, 0)) return fail(0x300d);
    if (!(s & WINDOW)) return 1;
    if (!display) return fail(0x300d);
    Buffer b;
    if (ANativeWindow_lock(display, &b, 0)) return fail(0x300b);
    int valid = b.bits && b.width == 800 && b.height == 480 && b.stride >= 800 &&
                b.stride <= 4096 && (b.format == 1 || b.format == 4);
    if (valid) {
        U bpp = b.format == 4 ? 2 : 4;
        valid = request((Call){51, 0, {b.format}}, 0, pixels, 480 * 800 * bpp);
        /* Android can rotate its window buffers even if GL output repeats. */
        if (valid) {
            if (b.stride == 800) memcpy(b.bits, pixels, 480 * 800 * bpp);
            else for (U y = 0; y < 480; ++y)
                memcpy((unsigned char *)b.bits + y*b.stride*bpp, pixels + y*800*bpp, 800*bpp);
        }
    }
    if (ANativeWindow_unlockAndPost(display) || !valid) return fail(0x300b);
    if (!posted++) LOG("posted first frame");
    return 1;
}
int eglSwapInterval(int d, int interval) { (void)interval; return d != 0; }
int eglBindAPI(int api) { return api == 0x30a0; }
int eglQueryAPI(void) { return 0x30a0; }
int eglReleaseThread(void) { return 1; }
const char *glGetString(U name) {
    static char labels[4][8192];
    if (name < 0x1f00 || name > 0x1f03) return 0;
    char *buf = labels[name - 0x1f00];
    return request((Call){4, 0, {name}}, 0, buf, 8192) ? buf : 0;
}
U glGetError(void) { return request((Call){.op=5}, 0, 0, 0); }

static U bits(float v) {
    union { float f; U word; } value = {.f = v};
    return value.word;
}
#include "gl_calls.inc"
#include "gles.inc"
