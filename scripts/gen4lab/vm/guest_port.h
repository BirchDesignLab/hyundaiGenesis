/* E543's two emulated controller sockets exist only inside the ARM guest.
 * No addresses or ports from command line arguments or external input. */
extern int socket(int, int, int);
extern int connect(int, const void *, unsigned);
extern int close(int);
extern int usleep(unsigned);
extern int read(int, void *, unsigned);
extern int write(int, const void *, unsigned);
extern int access(const char *, int);
extern void _exit(int) __attribute__((noreturn));

#define NOTE(s) write(1, s "\n", sizeof(s "\n") - 1)

enum controller { PRIMARY = 8888, SECONDARY = 8889 };

static int guest_port(enum controller device) {
    enum { INET = 2, STREAM = 1 };
    const struct {
        unsigned short family;
        unsigned char port[2], loopback[4], pad[8];
    } addr = {INET, {device >> 8, device & 255}, {127, 0, 0, 1}, {0}};
    if (access("/init.virt.rc", 4) || access("/labhw/gralloc.virt.so", 4)
        || access("/dev/hvc0", 0)) {
        NOTE("LAB_TTY_WRONG_BOARD");
        _exit(1);
    }
    /* init can start us just before the listener. Don't miss the first
     * poll waiting for init's five-second service restart. */
    for (int attempt = 0; ; attempt++) {
        int fd = socket(INET, STREAM, 0);
        if (fd < 0) _exit(2);
        if (!connect(fd, &addr, sizeof(addr))) return fd;
        close(fd);
        if (!attempt) NOTE("LAB_TTY_WAIT");
        if (attempt >= 200) _exit(2);
        usleep(25000);
    }
}
