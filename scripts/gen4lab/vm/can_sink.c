/* Stand-in for the Android local CAN socket in the networkless ARM guest.
 * Accept clients and discard their writes. Never open a bus or return data.
 * Freestanding ARM32 executable, linked against the guest's Bionic libc. */
typedef struct { int fd; short events, revents; } Poll;
extern int socket(int, int, int);
extern int bind(int, const void *, unsigned);
extern int listen(int, int);
extern int accept(int, void *, void *);
extern int close(int);
extern int read(int, void *, unsigned);
extern int poll(Poll *, unsigned, int);
extern void _exit(int) __attribute__((noreturn));
extern int write(int, const void *, unsigned);

enum { LOCAL = 1, STREAM = 1, INPUT = 1, CLIENTS = 32 };

void _start(void) {
    static const struct {
        unsigned short family;
        char name[4];
    } address = {LOCAL, "\0can"};
    Poll fds[CLIENTS + 1];
    char discard[1024];
    int listener = socket(LOCAL, STREAM, 0);
    if (listener < 0 || bind(listener, &address, sizeof(address)) || listen(listener, CLIENTS))
        _exit(1);
    fds[0] = (Poll){listener, INPUT, 0};
    int n = 1;
    write(1, "LAB_CAN_LISTEN\n", sizeof("LAB_CAN_LISTEN\n") - 1);
    for (;;) {
        if (poll(fds, n, -1) < 0) _exit(2);
        for (int i = n - 1; i > 0; --i) {
            if (fds[i].revents && read(fds[i].fd, discard, sizeof(discard)) <= 0) {
                close(fds[i].fd);
                fds[i] = fds[--n];
            }
        }
        if (fds[0].revents & INPUT) {
            int fd = accept(listener, 0, 0);
            if (fd < 0) _exit(3);
            if (n == CLIENTS + 1) close(fd);
            else {
                fds[n++] = (Poll){fd, INPUT, 0};
                write(1, "LAB_CAN_CLIENT\n", sizeof("LAB_CAN_CLIENT\n") - 1);
            }
        }
    }
}
