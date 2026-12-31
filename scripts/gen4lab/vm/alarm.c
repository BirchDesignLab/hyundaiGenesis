/* Guest-only CUSE device for Android's legacy ARM32 alarm manager.
 * The emulator stays awake. No RTC writes, host timers or host devices.
 * Interface references: Linux 3.18 fuse.h and the Gingerbread alarm ABI. */
typedef unsigned U;
typedef unsigned long long Id;
typedef struct { int sec, ns; } Stamp;
typedef struct { int fd; short events, ready; } Poll;
extern int open(const char *, int);
extern int access(const char *, int);
extern int read(int, void *, U);
extern int write(int, const void *, U);
extern int clock_gettime(int, Stamp *);
extern int poll(Poll *, U, int);
extern void *memcpy(void *, const void *, U);
extern void _exit(int) __attribute__((noreturn));

#define NOTE(s) write(1, s "\n", sizeof(s "\n") - 1)
enum { OPEN = 14, RELEASE = 18, FLUSH = 25, INTERRUPT = 36, IOCTL = 39, INIT = 4096 };
enum { TYPES = 5, WAIT = 0x6101, CLEAR = 0x6100, SET = 0x40086102, SET_WAIT = 0x40086103 };
typedef struct {
    U length, op;
    Id id, node;
    U uid, gid, pid, padding;
} Header;
typedef struct {
    Id handle;
    U flags, command;
    Id arg;
    U in_size, out_size;
} Control;
typedef struct { U length; int error; Id id; } Response;
_Static_assert(sizeof(Stamp) == 8 && sizeof(Header) == 40 &&
               sizeof(Control) == 32 && sizeof(Response) == 16, "unexpected CUSE ABI");

static int channel;
static Id owner, waiting;
static Stamp alarms[TYPES];
static U armed;

static void reply(Id id, int error, const void *data, U size) {
    struct { Response head; unsigned char body[128]; } out;
    if (size > sizeof(out.body)) _exit(2);
    out.head = (Response){sizeof(Response) + size, error, id};
    if (size) memcpy(out.body, data, size);
    /* An interrupted caller can discard its pending request. */
    write(channel, &out, out.head.length);
}

static void result(Id id, int value) {
    int body[4] = {value, 0, 0, 0};
    reply(id, 0, body, sizeof(body));
}

/* The first two slots use wall time, the rest count time since boot.
 * Round up to avoid waking Android before the requested deadline. */
static int delay(Stamp end, Stamp now) {
    if (end.sec < now.sec || (end.sec == now.sec && end.ns <= now.ns)) return 0;
    U seconds = (U)end.sec - (U)now.sec;
    if (seconds > 60) return 60000;
    int nanos = end.ns - now.ns;
    if (nanos < 0) { seconds--; nanos += 1000000000; }
    return seconds * 1000 + (nanos + 999999) / 1000000;
}

static int schedule(void) {
    static U fired;
    if (!waiting || !armed) return -1;
    Stamp wall, elapsed;
    if (clock_gettime(0, &wall) || clock_gettime(1, &elapsed)) _exit(3);
    int next = 60000;
    U due = 0;
    for (U i = 0; i < TYPES; ++i) {
        if (!(armed & (1u << i))) continue;
        int ms = delay(alarms[i], i < 2 ? wall : elapsed);
        if (!ms) due |= 1u << i;
        if (ms < next) next = ms;
    }
    if (!due) return next;
    armed &= ~due;
    result(waiting, due);
    waiting = 0;
    if (!fired++) NOTE("LAB_ALARM_FIRED");
    return -1;
}

static void control(Id id, const Control *in, U size) {
    if (size < sizeof(*in)) { reply(id, -22, 0, 0); return; }
    U cmd = in->command & ~0xf0u, slot = (in->command >> 4) & 15;
    if (slot >= TYPES || (cmd != SET && cmd != SET_WAIT && cmd != CLEAR && in->command != WAIT)) {
        reply(id, -25, 0, 0);
        return;
    }
    if (owner != in->handle) { reply(id, -13, 0, 0); return; }
    if ((cmd == WAIT || cmd == SET_WAIT) && waiting) { reply(id, -16, 0, 0); return; }
    if (cmd == CLEAR) armed &= ~(1u << slot);
    if (cmd == SET || cmd == SET_WAIT) {
        static U sets;
        Stamp deadline;
        if (size != sizeof(*in) + sizeof(deadline) || in->in_size != sizeof(deadline)) {
            reply(id, -22, 0, 0);
            return;
        }
        memcpy(&deadline, in + 1, sizeof(deadline));
        if ((U)deadline.ns >= 1000000000u) { reply(id, -22, 0, 0); return; }
        alarms[slot] = deadline;
        armed |= 1u << slot;
        if (!sets++) NOTE("LAB_ALARM_SET");
    }
    if (cmd == WAIT || cmd == SET_WAIT) waiting = id;
    else result(id, 0);
}

static void serve(const Header *req) {
    Id id = req->id;
    U size = req->length - sizeof(Header);
    const void *body = req + 1;
    if (req->op == INIT && size >= 16) {
        struct { U fields[18]; char name[14]; } init = {
            {7, 23, 0, 0, 4096, 4096}, "DEVNAME=alarm"
        };
        reply(id, 0, &init, sizeof(init.fields) + sizeof(init.name));
        NOTE("LAB_ALARM_DEVICE");
    } else if (req->op == OPEN && size >= 8) {
        U flags;
        memcpy(&flags, body, sizeof(flags));
        if ((flags & 3) != 0) {
            if (owner) { reply(id, -16, 0, 0); return; }
            owner = id;
            NOTE("LAB_ALARM_OPEN");
        }
        Id handle[2] = {id, 0};
        reply(id, 0, handle, sizeof(handle));
    } else if (req->op == IOCTL) {
        control(id, body, size);
    } else if (req->op == INTERRUPT && size >= 8) {
        Id original;
        memcpy(&original, body, sizeof(original));
        if (waiting && waiting == original) {
            reply(waiting, -4, 0, 0);
            waiting = 0;
        } else reply(id, -11, 0, 0);
    } else if (req->op == RELEASE && size >= 8) {
        Id handle;
        memcpy(&handle, body, sizeof(handle));
        if (handle == owner) {
            if (waiting) reply(waiting, -4, 0, 0);
            waiting = owner = armed = 0;
        }
        reply(id, 0, 0, 0);
    } else if (req->op == FLUSH) reply(id, 0, 0, 0);
    else reply(id, -38, 0, 0);
}

void _start(void) {
    static union { Header header; unsigned char data[16384]; } request;
    if (access("/init.virt.rc", 4) || access("/labhw/gralloc.virt.so", 4)) _exit(1);
    channel = open("/dev/cuse", 2);
    if (channel < 0) { NOTE("LAB_ALARM_UNAVAILABLE"); _exit(1); }
    Poll p = {channel, 1, 0};
    for (;;) {
        int n = poll(&p, 1, schedule());
        if (!n) continue;
        if (n < 0 || !(p.ready & 1)) _exit(4);
        n = read(channel, &request, sizeof(request));
        if (n < (int)sizeof(Header) || request.header.length != (U)n) _exit(5);
        serve(&request.header);
    }
}
