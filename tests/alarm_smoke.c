/* Use synthetic ARM messages and mock clocks. Never opens a device.
 * cc -std=c11 -ffreestanding -Wall -Wextra -Werror tests/alarm_smoke.c -o /tmp/alarm-test
 */
#define _start guest_entry
#define clock_gettime test_time
#define write test_write
#include "../scripts/gen4lab/vm/alarm.c"
#undef _start
#undef clock_gettime
#undef write

static Stamp times[2];
static Response last;
static int value;

int test_time(int which, Stamp *out) {
    *out = times[which];
    return 0;
}

int test_write(int fd, const void *data, U size) {
    if (fd == channel) {
        memcpy(&last, data, sizeof(last));
        if (size >= sizeof(last) + 4)
            memcpy(&value, (const unsigned char *)data + sizeof(last), 4);
    }
    return size;
}

#define CHECK(x) do { if (!(x)) return __LINE__; } while (0)
int main(void) {
    struct { Header h; Control args; Stamp end; } req = {
        .h = {.length = sizeof(Header) + sizeof(Control) + sizeof(Stamp), .op = IOCTL, .id = 7},
        .args = {.handle = 2, .command = SET, .in_size = sizeof(Stamp)},
        .end = {106, 20}
    };
    struct { Header h; Id mode; } file = {
        .h = {.length = sizeof(Header) + 8, .op = OPEN, .id = 2}, .mode = 2
    };
    channel = 5;
    CHECK(delay((Stamp){3, 0}, (Stamp){2, 999999999}) == 1);
    CHECK(delay((Stamp){9, 999999999}, (Stamp){9, 0}) == 1000);
    CHECK(delay((Stamp){2, 0}, (Stamp){3, 1}) == 0);
    CHECK(delay((Stamp){2000000000, 0}, (Stamp){1, 0}) == 60000);
    serve(&file.h);
    CHECK(owner == 2 && last.id == 2 && last.error == 0);
    times[0] = (Stamp){105, 999999990};
    times[1] = (Stamp){9, 0};
    serve(&req.h);
    CHECK(armed == 1 && schedule() == -1);
    req.args.command = SET_WAIT | (3 << 4);
    req.end = (Stamp){9, 1000000};
    serve(&req.h);
    CHECK(waiting == 7 && armed == 9 && schedule() == 1);
    times[0].sec++;
    times[1].ns += 1000000;
    CHECK(schedule() == -1 && !waiting && !armed && last.id == 7 && value == 9);
    req.end.ns = 1000000000;
    serve(&req.h);
    CHECK(last.error && !armed && !waiting);
    req.h.length -= sizeof(Stamp);
    serve(&req.h);
    CHECK(last.error && !armed && !waiting);
    req.args.command = 0x40086105;  /* No RTC writes. */
    serve(&req.h);
    CHECK(last.error && !armed && !waiting);
    req.args.command = WAIT;
    req.args.handle = 99;
    serve(&req.h);
    CHECK(last.error && !waiting);
    req.args.handle = 2;
    serve(&req.h);
    CHECK(waiting == 7);
    file.h.op = INTERRUPT;
    file.mode = 7;
    serve(&file.h);
    CHECK(!waiting && last.error && last.id == 7);
    file.h.op = RELEASE;
    file.mode = 2;
    serve(&file.h);
    CHECK(!owner);
    return 0;
}
