/* Guest-only touchscreen and front panel. No host input devices or shell commands.
 * Linux 3.18 ARM EABI, using the original uinput_user_dev interface. */
extern int open(const char *, int);
extern int read(int, void *, unsigned);
extern int write(int, const void *, unsigned);
extern int ioctl(int, unsigned, ...);
extern int usleep(unsigned);
extern int access(const char *, int);
extern void _exit(int) __attribute__((noreturn));

#define NOTE(s) write(1, s "\n", sizeof(s "\n") - 1)
enum { WIDTH = 800, HEIGHT = 480 };
enum { SYN = 0, KEY = 1, ABS = 3, TOUCH = 330, X = 0, Y = 1 };
enum { SET_EV = 0x40045564, SET_KEY = 0x40045565, SET_ABS = 0x40045567, CREATE = 0x5501 };
enum { POLL, DOWN, MOVE, UP, HOME, MAP, MENUS, SETUP };
enum { FRONT = 16 };
/* E543 FrontPanel layout. Only these short presses exist on the virtual
 * panel. Never take a Linux key number or a hold time from the host. */
static const unsigned char panel_keys[] = {
    0x11, 0x15, 0x18,       /* AV, radio, media */
    0x2b, 0x2a,             /* seek down and up */
    0x2d, 0x29, 0x2c        /* tune down, enter and up */
};

struct Device {
    char name[80];
    unsigned short bus, vendor, product, version;
    unsigned effects;
    int max[64], min[64], fuzz[64], flat[64];
};

static int device(void) {
    int fd = open("/dev/uinput", 1);
    if (fd < 0) fd = open("/dev/input/uinput", 1);
    return fd;
}

static int front_panel(void) {
    static const struct Device front = {.name = "FrontPanel", .bus = 6, .version = 1};
    int fd = device();
    if (fd < 0 || ioctl(fd, SET_EV, KEY)) _exit(7);
    for (unsigned i = 0; i < sizeof(panel_keys); i++)
        if (ioctl(fd, SET_KEY, panel_keys[i])) _exit(7);
    if (write(fd, &front, sizeof(front)) != sizeof(front) || ioctl(fd, CREATE, 0)) _exit(7);
    NOTE("LAB_FRONT_READY");
    return fd;
}

static int touchscreen(void) {
    static const struct Device touch = { .name = "sec_touchscreen", .bus = 6, .version = 1,
                .max = { [X] = WIDTH - 1, [Y] = HEIGHT - 1 } };
    int fd = device();
    if (fd < 0 || ioctl(fd, SET_EV, KEY) || ioctl(fd, SET_EV, ABS) ||
        ioctl(fd, SET_KEY, TOUCH) || ioctl(fd, SET_ABS, X) || ioctl(fd, SET_ABS, Y) ||
        write(fd, &touch, sizeof(touch)) != sizeof(touch) || ioctl(fd, CREATE, 0)) {
        NOTE("LAB_TOUCH_DEVICE_ERROR");
        _exit(2);
    }
    return fd;
}

static void event(int fd, unsigned short type, unsigned short code, int value) {
    struct {
        long sec, usec;
        unsigned short type, code;
        int value;
    } e = {0, 0, type, code, value};
    if (write(fd, &e, sizeof(e)) != sizeof(e)) _exit(3);
}

static void transfer(int fd, void *data, int size, int send) {
    unsigned char *p = data;
    while (size > 0) {
        int n = send ? write(fd, p, size) : read(fd, p, size);
        if (n <= 0) _exit(4);
        p += n;
        size -= n;
    }
}

void _start(void) {
    if (access("/init.virt.rc", 4) || access("/labhw/gralloc.virt.so", 4) ||
        access("/dev/vport0p3", 0)) _exit(1);
    int port = open("/dev/vport0p3", 2);
    if (port < 0) {
        NOTE("LAB_TOUCH_PORT_ERROR");
        _exit(1);
    }
    int input = touchscreen(), front = front_panel(), pressed = 0;
    NOTE("LAB_TOUCH_READY");
    unsigned char status = 0;
    transfer(port, &status, 1, 1);
    for (;;) {
        struct { unsigned short op, x, y; } req;
        transfer(port, &req, sizeof(req), 0);
        if (!pressed && !req.x && !req.y && req.op >= HOME && req.op <= SETUP) {
            switch (req.op) {
                case HOME: NOTE("LAB_BUTTON_HOME"); break;
                case MAP: NOTE("LAB_BUTTON_MAP"); break;
                case MENUS: NOTE("LAB_BUTTON_MENUS"); break;
                case SETUP: NOTE("LAB_BUTTON_SETUP"); break;
            }
        } else if (!pressed && !req.x && !req.y &&
                   req.op >= FRONT && req.op < FRONT + sizeof(panel_keys)) {
            int key = panel_keys[req.op - FRONT];
            event(front, KEY, key, 1);
            event(front, SYN, 0, 0);
            usleep(80000);
            event(front, KEY, key, 0);
            event(front, SYN, 0, 0);
            NOTE("LAB_FRONT_PRESS");
        } else if (req.op >= DOWN && req.op <= UP && req.x < WIDTH && req.y < HEIGHT &&
                   (req.op == DOWN ? !pressed : pressed)) {
            if (req.op == DOWN) event(input, KEY, TOUCH, 1);
            event(input, ABS, X, req.x);
            event(input, ABS, Y, req.y);
            if (req.op == UP) event(input, KEY, TOUCH, 0);
            event(input, SYN, 0, 0);
            pressed = req.op != UP;
        } else {
            _exit(6);
        }
        transfer(port, &status, 1, 1);
    }
}
