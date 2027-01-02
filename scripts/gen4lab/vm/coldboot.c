/* The E543 daemon has its own QEMU tty emulator on Android loopback.
 * The guest has no NIC. Simulate cold boot, four read-only audio levels,
 * display selector and live tuner. No vehicle or host audio I/O. */
#include "guest_port.h"
#ifdef LAB_PANEL
#include "radio.h"
#endif

static void receive(int fd, unsigned char *p, int left) {
    while (left) {
        int n = read(fd, p, left);
        if (n <= 0) _exit(3);
        p += n;
        left -= n;
    }
}

#if defined(LAB_PANEL) || defined(LAB_DRIVE)
typedef struct { int fd; short events, revents; } Poll;
extern int poll(Poll *, unsigned, int);
#endif

#ifdef LAB_DRIVE
/* This port exists only on the live drive board. Accept one of six
 * simulated states, never arbitrary packets, identifiers or commands. */
extern int open(const char *, int);
enum { PARKED, STOPPED, MOVING, LAMPS = 4 };

static void car_info(int fd, unsigned char *seq, unsigned char state) {
    unsigned int motion = state & 3;
    if (motion > MOVING || state > (LAMPS | MOVING)) _exit(6);
    /* A running desktop supply, illumination sensor and motion. The
     * parking brake is set in P. A stop on the road remains in D. */
    unsigned char status = 2 | ((state & LAMPS) ? 1 : 0) | (motion == MOVING ? 8 : 0);
    unsigned char brake = motion == PARKED ? 0x80 : 0;
    unsigned char gear = motion == PARKED ? 1 : 0x10;
    unsigned char reply[] = {0x16, *seq, 0xe0, 4, 0x95, status, brake, gear,
                             *seq ^ 0xe0 ^ 4 ^ 0x95 ^ status ^ brake ^ gear};
    if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
    (*seq)++;
    if (motion == PARKED) NOTE("LAB_STATE_PARK");
    if (motion == STOPPED) NOTE("LAB_STATE_STOPPED");
    if (motion == MOVING) NOTE("LAB_STATE_MOVING");
    if (state & LAMPS) NOTE("LAB_LIGHTS_ON");
    else NOTE("LAB_LIGHTS_OFF");
}
#endif

void _start(void) {
    int fd = guest_port(PRIMARY);
    NOTE("LAB_TTY_CONNECTED");
    unsigned char seq = 0, frame[260];
    int initial = 1, awaiting_ack = 0;
#ifdef LAB_PANEL
    unsigned char mode = 0;  /* Automatic on a fresh virtual board. */
#endif
#ifdef LAB_DRIVE
    int powered = 0;
    int vehicle = open("/dev/vport0p5", 0);
    if (vehicle < 0) { NOTE("LAB_VEHICLE_UNAVAILABLE"); _exit(5); }
    Poll ports[2] = {{fd, 1, 0}, {vehicle, 1, 0}};
    unsigned char state = PARKED;
    NOTE("LAB_VEHICLE_READY");
#elif defined(LAB_PANEL)
    Poll ports[] = {{fd, 1, 0}};
#endif
    for (;;) {
#if defined(LAB_PANEL) || defined(LAB_DRIVE)
        int timeout = -1;
#ifdef LAB_PANEL
        timeout = radio_timeout(fd, &seq);
#endif
        int ready = poll(ports, sizeof(ports)/sizeof(ports[0]), timeout);
        if (ready < 0) _exit(5);
        if (!ready) continue;
#endif
#ifdef LAB_DRIVE
        if (ports[1].revents) {
            receive(vehicle, &state, 1);
            if (powered) car_info(fd, &seq, state);
        }
        if (!ports[0].revents) continue;
#endif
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
            awaiting_ack = 1;
#ifdef LAB_PANEL
            scan.tuner = 0;
#endif
            NOTE("LAB_COLD_REPLY");
        }
        /* A new Android system server can repeat the boot handshake
         * while this peer stays alive. Report the supply once per cycle. */
        if (awaiting_ack && frame[2] == 0xe0 && frame[3] == 3 &&
            frame[4] == 0x13 && frame[5] == 1 && frame[6] == 0 &&
            frame[7] == (frame[1] ^ 0xe0 ^ 3 ^ 0x13 ^ 1)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 2, 0x12, 0, seq ^ 0xe0 ^ 2 ^ 0x12};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            awaiting_ack = 0;
#ifdef LAB_DRIVE
            powered = 1;
#endif
            NOTE("LAB_DESKTOP_ON");
        }
        /* Remember a powered desktop with FM1 as the previous source. */
        if (frame[2] == 0xe0 && frame[3] == 1 && frame[4] == 5 &&
            frame[5] == (frame[1] ^ 0xe0 ^ 1 ^ 5)) {
            unsigned char reply[] = {0x16, seq, 0xe0, 4, 0x15, 1, 0, 0x81,
                                     seq ^ 0xe0 ^ 4 ^ 0x15 ^ 1 ^ 0x81};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_DESKTOP_REPLY");
        }
#ifdef LAB_DRIVE
        if (powered && frame[2] == 0xe0 && frame[3] == 1 && frame[4] == 0x85 &&
            frame[5] == (frame[1] ^ 0xe0 ^ 1 ^ 0x85))
            car_info(fd, &seq, state);
#endif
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
        radio_input(fd, &seq, frame);
        /* Advertise the remembered display mode at startup and acknowledge
         * changes through Setup. The sensor is a separate car-info input. */
        if (frame[2] == 0xd8) {
            if (frame[3] == 2 && frame[4] == 0xa7 && frame[5] <= 2 &&
                frame[6] == (frame[1] ^ 0xd8 ^ 2 ^ 0xa7 ^ frame[5])) {
                mode = frame[5];
            } else if (frame[3] != 1 || frame[4] != 0x49 ||
                       frame[5] != (frame[1] ^ 0xd8 ^ 1 ^ 0x49)) {
                continue;
            }
            unsigned char reply[] = {0x16, seq, 0xd8, 2, 0xb7, mode, seq ^ 0xd8 ^ 2 ^ 0xb7 ^ mode};
            if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
            seq++;
            NOTE("LAB_PANEL_REPLY");
        }
#endif
    }
}
