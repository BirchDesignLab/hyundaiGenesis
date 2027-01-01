/* A virtual clock and in-memory packets. No guest, sockets or audio. */
#include <string.h>
#include <stdlib.h>

#define NOTE(s) ((void)0)
#define _exit exit
#define clock_gettime radio_clock
#define write capture
static int capture(int, const void *, unsigned);
#include "../scripts/gen4lab/vm/radio.h"

static unsigned now;
static unsigned char response[35], seq, expected;
int radio_clock(int clock, RadioTime *out) {
    if (clock != 1) return -1;
    out->sec = now / 1000;
    out->ns = (now % 1000) * 1000000;
    return 0;
}

static int capture(int fd, const void *data, unsigned size) {
    if (fd != 10 || (size != 35 && size != 7)) return -1;
    memcpy(response, data, size);
    if (response[0] != 0x16 || response[1] != expected++ ||
        response[3] + 5u != size || response[4] != 0x59) return -1;
    unsigned check = 0;
    for (unsigned i = 1; i < size; i++) check ^= response[i];
    return check ? -1 : (int)size;
}

static void send(unsigned char band, unsigned char op, unsigned char size, unsigned char value) {
    unsigned char p[10] = {0x16, 7, band, size, op, value};
    p[4 + size] = 7 ^ band ^ size ^ op ^ value;
    radio_input(10, &seq, p);
}

#define CHECK(test) do { if (!(test)) return __LINE__; } while (0)
int main(void) {
    radio_input(10, &seq, (unsigned char[]){0x16, 0, FM, 1, 0x49, 0});
    send(FM, 0x29, 2, 0);
    send(FM, 0x2a, 2, 13);
    send(FM, 0x2b, 5, 103);
    send(AM, 0x2b, 5, 119);
    send(AM, 0x2b, 2, 44);
    send(0, 0x49, 1, 0);
    CHECK(!seq && !expected && radio_timeout(10, &seq) == -1);
    send(0xc1, 0x49, 1, 0);
    CHECK(response[2] == 0xc1 && response[3] == 2 && response[5] == 1);
    send(0xe0, 4, 2, FM);
    CHECK(response[2] == FM && response[5] == FM && response[6] == 56 && response[8] == 1);
    CHECK(response[7] == 0x10 && response[22] == 53 && !response[32] && !response[33]);
    send(FM, 0x2b, 5, 63);
    send(FM, 0x29, 2, 6);
    CHECK(response[25] == 63 && response[7] == 0x16);
    send(AM, 0x2a, 2, 4);
    CHECK(response[6] == 87 && response[7] == 0x14 && !response[8] && !response[25]);
    send(FM, 0x2a, 2, 5);
    send(FM, 0x24, 2, 0);
    CHECK(!response[6] && response[7] == 0x10);
    send(FM, 0x25, 2, 0);
    CHECK(response[6] == 102);
    send(FM, 0x27, 1, 0);
    CHECK(response[6] == 1);
    send(FM, 0x28, 1, 0);
    CHECK(response[6] == 102);
    send(FM, 0x2a, 2, 6);
    CHECK(response[6] == 63 && response[7] == 0x16);

    now = ~0u - 1234; /* exercise millisecond wrap */
    send(FM, 0x20, 1, 0);
    CHECK(response[6] == 83 && response[7] == 0x70);
    send(AM, 0x49, 1, 0);
    CHECK(response[6] == 87 && response[7] == 0x14);
    now += DWELL_MS - 1;
    CHECK(radio_timeout(10, &seq) == 1);
    now++;
    CHECK(radio_timeout(10, &seq) == DWELL_MS && response[6] == 96);
    send(FM, 0x21, 1, 0);
    CHECK(response[6] == 96 && response[7] == 0x10 && radio_timeout(10, &seq) == -1);
    send(AM, 0x20, 1, 0);
    for (unsigned i = 0; i < sizeof(am_dial); i++) {
        now += DWELL_MS;
        radio_timeout(10, &seq);
    }
    CHECK(response[6] == 87 && response[7] == 0x14 && radio_timeout(10, &seq) == -1);
    send(FM, 0x20, 1, 0);
    send(0xe0, 4, 2, 0xc1);
    CHECK(radio_timeout(10, &seq) == -1);
    return 0;
}
