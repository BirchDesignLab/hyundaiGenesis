/* Guest-only touchscreen and front panel. No host input devices or shell commands.
 * Linux 3.18 ARM EABI, using the original uinput_user_dev interface. */
#include "arrival.h"
#include "buttons.h"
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
/* E543 FrontPanel layout. Only these short presses exist on the virtual
 * panel. Never take a Linux key number or a hold time from the host. */
static const unsigned char panel_keys[] = {
    0x11, 0x15, 0x18,       /* AV, radio, media */
    0x2b, 0x2a,             /* seek down and up */
    0x2d, 0x29, 0x2c,       /* tune down, enter and up */
    0x30, 0x37, 0x36, 0x28  /* back, volume down and up, mute */
};
/* Mode, previous, next, volume down and up, mute. No call controls. */
static const unsigned char wheel_keys[]={0x02,0x04,0x03,0x06,0x05,0x08};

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

static int buttons(int wheel) {
    static const struct Device front = {.name = "FrontPanel", .bus = 6, .version = 1};
    static const struct Device steering = {.name = "SteerButton", .bus = 6, .version = 1};
    const unsigned char *keys=wheel ? wheel_keys : panel_keys;
    unsigned count=wheel ? sizeof(wheel_keys) : sizeof(panel_keys);
    int fd = device();
    if (fd < 0 || ioctl(fd, SET_EV, KEY)) _exit(7);
    for (unsigned i = 0; i < count; i++)
        if (ioctl(fd, SET_KEY, keys[i])) _exit(7);
    if (write(fd, wheel ? &steering : &front, sizeof(front)) != sizeof(front) || ioctl(fd, CREATE, 0)) _exit(7);
    if(wheel) NOTE("LAB_WHEEL_READY");
    else NOTE("LAB_FRONT_READY");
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

extern int sendto(int,const void *,unsigned,int,const void *,unsigned);

static Pixel arrival[PIXELS], *early;
static int channel=-1, finger, selection;
static struct EarlyClock early_clock;
struct PollFd { int fd; short events,revents; };
extern int poll(struct PollFd *,unsigned,int);
static void tick_until_input(int port) {
    struct PollFd p={port,1,0};
    while(early && poll(&p,1,500)==0) {
        if(memcmp(early,arrival,BYTES)) { early=0; return; }
        int minute=minute_of_day();
        if(minute<0 || early_clock.minute<0 || minute==early_clock.minute) continue;
        render_time(arrival,&early_clock,minute);
        // Android may have presented its first frame during the clock read.
        if(memcmp(early,arrival,800*CLOCK_Y*2)) { early=0; return; }
        for(int y=CLOCK_Y;y<CLOCK_Y+FONT_H;y++)
            memcpy(early+800*y+CLOCK_X,arrival+800*y+CLOCK_X,2*CLOCK_W);
        NOTE("LAB_CLOCK_TICK");
    }
}
static void welcome(void) {
    if(!artwork("/birch/arrival.565",arrival)) return;
    channel=socket(1,2,0);
    if(channel<0 || bind(channel,&sender,KEYS_LEN)) {
        NOTE("LAB_PANEL_UNAVAILABLE");
        channel=-1;
    }
    Pixel *screen=scanout();
    if(!screen || !blank(screen)) return;
    start_clock(arrival,&early_clock);
    if(early_clock.minute>=0) NOTE("LAB_CLOCK_VISIBLE");
    memcpy(screen,arrival,BYTES);
    early=screen;
    NOTE("LAB_WELCOME");
}

/* Never queue a raw gesture or a source change for Android. Store only
 * the last opening tile. A gesture that straddles handoff ends here. */
static int opening(unsigned op,int x,int y) {
    int slot=-1;
    if(finger && (op==MOVE || op==UP)) {
        if(y<395 || finger-1!=x*6/800) finger=7;
        if(op==MOVE) return 1;
        slot=finger-1;
        finger=0;
        if(slot>=6) return 1;
    }
    if(!early || memcmp(early,arrival,BYTES)) {
        early=0;
        return slot>=0;
    }
    if(op==DOWN) {
        finger=y>=395 ? 1+x*6/800 : 7;
        return 1;
    }
    if(slot<0) slot=opening_key(op,selection);
    if(slot<0) return 0;
    unsigned char code=slot;
    int fd=open("/dev/birch/start",1|0100|01000,0644);
    if(fd<0) return 1;
    int size=write(fd,&code,1);
    close(fd);
    if(size==1 && !memcmp(early,arrival,BYTES)) {
        selection=slot;
        mark_slot(arrival,slot);
        mark_slot(early,slot);
        NOTE("LAB_OPENING_PAGE");
    }
    return 1;
}

static int route(int op) {
    if(channel<0 || op==POWER || op==SETUP) return 0;
    unsigned char code=op;
    int delivered=sendto(channel,&code,1,0x40,&dashboard,DEST_LEN)==1;
    // Only Preview models a level. In a normal boot Birch acknowledges
    // the gesture and E543 receives exactly one original volume press.
    if(volume_key(op) && access("/birch/demo",4)) return 0;
    return delivered;
}

void _start(void) {
    if (access("/init.virt.rc", 4) || access("/labhw/gralloc.virt.so", 4) ||
        access("/dev/vport0p3", 0)) _exit(1);
    int port = open("/dev/vport0p3", 2);
    if (port < 0) {
        NOTE("LAB_TOUCH_PORT_ERROR");
        _exit(1);
    }
    int input = touchscreen(), front = buttons(0), wheel=buttons(1), pressed = 0;
    welcome();
    NOTE("LAB_TOUCH_READY");
    unsigned char status = 0;
    transfer(port, &status, 1, 1);
    for (;;) {
        struct { unsigned short op, x, y; } req;
        if(early) tick_until_input(port);
        transfer(port, &req, sizeof(req), 0);
        int panel=req.op>=FRONT && req.op<FRONT+sizeof(panel_keys);
        int steering=req.op>=WHEEL && req.op<WHEEL+sizeof(wheel_keys);
        int shortcut=req.op>=HOME && req.op<=SETUP;
        int independent=!pressed || volume_key(req.op);
        if (independent && !req.x && !req.y && (panel || steering || shortcut) &&
            (opening(req.op,0,0) || route(req.op))) {
            NOTE("LAB_BIRCH_PRESS");
        } else if (!pressed && !req.x && !req.y && shortcut) {
            switch (req.op) {
                case HOME: NOTE("LAB_BUTTON_HOME"); break;
                case MAP: NOTE("LAB_BUTTON_MAP"); break;
                case MENUS: NOTE("LAB_BUTTON_MENUS"); break;
                case SETUP: NOTE("LAB_BUTTON_SETUP"); break;
            }
        } else if (independent && !req.x && !req.y && (panel || steering)) {
            int key=steering ? wheel_keys[req.op-WHEEL] : panel_keys[req.op-FRONT];
            int device=steering ? wheel : front;
            event(device, KEY, key, 1);
            event(device, SYN, 0, 0);
            usleep(35000);
            event(device, KEY, key, 0);
            event(device, SYN, 0, 0);
            if(steering) NOTE("LAB_WHEEL_PRESS");
            else NOTE("LAB_FRONT_PRESS");
        } else if (req.op >= DOWN && req.op <= UP && req.x < WIDTH && req.y < HEIGHT &&
                   (req.op == DOWN ? !pressed : pressed)) {
            if(opening(req.op,req.x,req.y)) {
                pressed=req.op!=UP;
                transfer(port,&status,1,1);
                continue;
            }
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
