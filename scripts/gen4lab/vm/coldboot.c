/* The E543 daemon has its own QEMU tty emulator on Android loopback.
 * The guest has no NIC. Simulate cold boot, four read-only audio levels,
 * and the interactive display selector. No vehicle or host audio I/O. */
extern int socket(int, int, int);
extern int connect(int, const void *, unsigned);
extern int close(int);
extern int usleep(unsigned);
extern int read(int, void *, unsigned);
extern int write(int, const void *, unsigned);
extern int access(const char *, int);
extern void _exit(int) __attribute__((noreturn));

#define NOTE(s) write(1, s "\n", sizeof(s "\n") - 1)

static int is_guest(void) {
    return access("/init.virt.rc", 4) == 0 && access("/labhw/gralloc.virt.so", 4) == 0
        && access("/dev/hvc0", 0) == 0;
}

static void receive(int fd, unsigned char *p, int left) {
    while (left) {
        int n = read(fd, p, left);
        if (n <= 0) _exit(3);
        p += n;
        left -= n;
    }
}

void _start(void) {
    enum { INET = 2, STREAM = 1 };
    static const struct {
        unsigned short family;
        unsigned char port[2], loopback[4], pad[8];
    } addr = {INET, {8888 >> 8, 8888 & 255}, {127, 0, 0, 1}, {0}};
    if (!is_guest()) {
        NOTE("LAB_TTY_WRONG_BOARD");
        _exit(1);
    }
    /* init can start us just before the listener. Don't miss the first
     * poll waiting for init's five-second service restart. */
    int fd;
    for (int attempt = 0; ; attempt++) {
        fd = socket(INET, STREAM, 0);
        if (fd < 0) {
            NOTE("LAB_TTY_UNAVAILABLE");
            _exit(2);
        }
        if (!connect(fd, &addr, sizeof(addr))) break;
        close(fd);
        if (!attempt) NOTE("LAB_TTY_WAIT");
        if (attempt >= 200) _exit(2);
        usleep(25000);
    }
    NOTE("LAB_TTY_CONNECTED");
    unsigned char seq = 0, frame[260];
    int initial = 1, started = 0, powered = 0;
    for (;;) {
        receive(fd, frame, 1);
        if (frame[0] != 0x16) continue;
        receive(fd, frame + 1, 3);
        /* micomd's emulator opens with a four-byte greeting. Treating
         * it as a normal packet consumes the start of the first poll. */
        if (initial) {
            initial = 0;
            if (frame[1] == 0 && frame[2] == 1 && frame[3] == 1) {
                NOTE("LAB_TTY_HELLO");
                continue;
            }
        }
        receive(fd, frame + 4, frame[3] + 1);
        if (frame[2] == 0xe0 && frame[3] == 1 && frame[4] == 3 &&
            frame[5] == (frame[1] ^ 0xe0 ^ 1 ^ 3)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 3, 0x13, 1, 0, seq ^ 0xe0 ^ 3 ^ 0x13 ^ 1};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            started = 1;
            NOTE("LAB_COLD_REPLY");
        }
        /* Once Android has acknowledged this cold start, the desktop
         * supply is on for the lifetime of this disposable VM. */
        if (started && !powered && frame[2] == 0xe0 && frame[3] == 3 &&
            frame[4] == 0x13 && frame[5] == 1 && frame[6] == 0 &&
            frame[7] == (frame[1] ^ 0xe0 ^ 3 ^ 0x13 ^ 1)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 2, 0x12, 0, seq ^ 0xe0 ^ 2 ^ 0x12};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            powered = 1;
            NOTE("LAB_DESKTOP_ON");
        }
        /* Remember a powered desktop with FM1 as the previous source.
         * No tuner, phone or audio output is attached. */
        if (frame[2] == 0xe0 && frame[3] == 1 && frame[4] == 5 &&
            frame[5] == (frame[1] ^ 0xe0 ^ 1 ^ 5)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 4, 0x15, 1, 0, 0x81,
                                     seq ^ 0xe0 ^ 4 ^ 0x15 ^ 1 ^ 0x81};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_DESKTOP_REPLY");
        }
        /* The DIPO service polls these before there is a phone. Only reply
         * to the four status queries. No routes, calls or playback state. */
        if (frame[2] == 0xd0 && frame[3] == 1 && frame[5] == (frame[1] ^ 0xd0 ^ 1 ^ frame[4])) {
            unsigned char status;
            switch (frame[4]) {
                case 0x88: status = 0x98; break;  /* telephone */
                case 0x8a: status = 0x9a; break;  /* speech */
                case 0x8c: status = 0x9c; break;  /* guidance */
                case 0x6c: status = 0x7c; break;  /* ringtone */
                default: continue;
            }
            enum { LEVEL = 10 };
            unsigned char reply[] = {0x16, seq, 0xd0, 2, status, LEVEL, seq ^ 0xd0 ^ 2 ^ status ^ LEVEL};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_VOLUME_REPLY");
        }
#ifdef LAB_PANEL
        /* The virtual LCD has no light sensor. Echo only the factory
         * display setting (automatic, daylight, night) back to micomd. */
        if (frame[2] == 0xd8 && frame[3] == 2 && frame[4] == 0xa7 && frame[5] <= 2 &&
            frame[6] == (frame[1] ^ 0xd8 ^ 2 ^ 0xa7 ^ frame[5])) {
            unsigned char mode = frame[5];
            unsigned char reply[] = {0x16, seq, 0xd8, 2, 0xb7, mode, seq ^ 0xd8 ^ 2 ^ 0xb7 ^ mode};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_PANEL_REPLY");
        }
#endif
    }
}
