/* Exercise two Android handshakes against one controller. No devices or sockets. */
#include <setjmp.h>
#include <string.h>

#define _start guest_entry
#define _exit finish
#define read test_read
#define write test_write
#define access test_access
#define open test_open
#define poll test_poll
#define socket test_socket
#define connect test_connect
#define LAB_DRIVE
#define LAB_PANEL
#include "../scripts/gen4lab/vm/coldboot.c"

static jmp_buf finished;
static unsigned char messages[16][9];
static int count;
enum { PEER = 10, STATE = 11 };

int test_access(const char *path, int mode) { (void)path; (void)mode; return 0; }
int test_socket(int a, int b, int c) { (void)a; (void)b; (void)c; return PEER; }
int test_connect(int fd, const void *addr, unsigned size) {
    (void)addr; (void)size; return fd != PEER;
}
int test_open(const char *path, int mode) {
    return !mode && !strcmp(path, "/dev/vport0p5") ? STATE : -1;
}
int test_poll(Poll *ports, unsigned n, int timeout) {
    if (n != 2 || timeout != -1) return -1;
    ports[0].revents = 1;
    return 1;
}
void finish(int code) { longjmp(finished, code); }

int test_read(int fd, void *data, unsigned size) {
    static const unsigned char input[] = {
        0x16, 0, 1, 1,
        0x16, 0, 0xe0, 1, 3, 0xe2,
        0x16, 0, 0xe0, 3, 0x13, 1, 0, 0,    /* invalid ack */
        0x16, 0, 0xe0, 3, 0x13, 1, 0, 0xf1,
        0x16, 0, 0xe0, 3, 0x13, 1, 0, 0xf1, /* duplicate ack */
        0x16, 1, 0xe0, 1, 3, 0xe3,
        0x16, 1, 0xe0, 3, 0x13, 1, 0, 0xf0,
        0x16, 0, 0xd8, 1, 0x49, 0x90,        /* initial mode */
        0x16, 1, 0xd8, 2, 0xa7, 2, 0x7e,    /* night */
        0x16, 0, 0xd8, 1, 0x49, 0x90         /* read back */
    };
    static unsigned pos;
    if (fd != PEER || !size || pos == sizeof(input)) return 0;
    *(unsigned char *)data = input[pos++];
    return 1;
}

int test_write(int fd, const void *data, unsigned size) {
    if (fd == 1) return size;
    if (fd != PEER || count >= 16 || size > sizeof(messages[0])) return -1;
    memcpy(messages[count++], data, size);
    return size;
}

#define CHECK(test) do { if (!(test)) return __LINE__; } while (0)
int main(void) {
    int status = setjmp(finished);
    if (!status) guest_entry();
    CHECK(status == 3 && count == 7);
    for (int i = 0; i < 4; i++) {
        CHECK(messages[i][1] == i);
        CHECK(messages[i][4] == (i % 2 == 0 ? 0x13 : 0x12));
    }
    CHECK(messages[4][5] == 0 && messages[5][5] == 2 && messages[6][5] == 2);
    unsigned char seq = 7;
    for (int light = 0; light <= LAMPS; light += LAMPS) {
        for (int motion = PARKED; motion <= MOVING; motion++) {
            unsigned char *m = messages[count];
            car_info(PEER, &seq, light | motion);
            CHECK(m[1] == count-1 && m[3] == 4 && m[4] == 0x95);
            CHECK(!!(m[5] & 1) == !!light && !(m[5] & 4));
            CHECK(!!(m[5] & 8) == (motion == MOVING));
            CHECK(!!m[6] == (motion == PARKED));
            CHECK(m[7] == (motion == PARKED ? 1 : 0x10));
            unsigned char check = 0;
            for (int i = 1; i < 9; i++) check ^= m[i];
            CHECK(!check);
        }
    }
    return 0;
}
