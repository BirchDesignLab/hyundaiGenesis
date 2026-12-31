/* The E543 daemon has its own QEMU tty emulator on Android loopback.
 * The guest has no NIC. Simulate cold boot and, on the interactive panel
 * only, acknowledge a display mode selected by Android. No vehicle I/O. */
extern int socket(int, int, int);
extern int connect(int, const void *, unsigned);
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
    int fd = socket(INET, STREAM, 0);
    if (fd < 0) {
        NOTE("LAB_TTY_UNAVAILABLE");
        _exit(2);
    }
    if (connect(fd, &addr, sizeof(addr))) {
        NOTE("LAB_TTY_WAIT");
        _exit(2);
    }
    NOTE("LAB_TTY_CONNECTED");
    unsigned char seq = 0, frame[260];
    for (;;) {
        receive(fd, frame, 1);
        if (frame[0] != 0x16) continue;
        receive(fd, frame + 1, 3);
        receive(fd, frame + 4, frame[3] + 1);
        if (frame[2] == 0xe0 && frame[3] == 1 && frame[4] == 3 &&
            frame[5] == (frame[1] ^ 0xe0 ^ 1 ^ 3)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 3, 0x13, 1, 0, seq ^ 0xe0 ^ 3 ^ 0x13 ^ 1};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_COLD_REPLY");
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
