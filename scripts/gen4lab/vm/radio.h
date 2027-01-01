/* In-memory North American tuner for micomd's virtual serial connection.
 * No antenna, audio samples, metadata or external device. */
enum { FM = 0x81, AM = 0x71, PRESETS = 12 };
typedef struct {
    unsigned char band, channel, preset, memory[PRESETS];
} Tuner;

/* E543's North American dial uses 87.5 + 0.2*i MHz and 530 + 10*i kHz.
 * Match the factory app's initial preset rows. Empty slots show the band floor. */
static Tuner fm = {FM, 56, 0, {1, 3, 53, 83, 102}};
static Tuner am = {AM, 48, 0, {0, 7, 47, 87, 107}};

/* A fixed set of simulated signals, independent of writable presets. */
static const unsigned char fm_dial[] = {1, 3, 19, 33, 53, 56, 63, 83, 96, 102};
static const unsigned char am_dial[] = {0, 7, 24, 47, 48, 66, 87, 107, 118};

static void seek_station(Tuner *t, int up) {
    const unsigned char *dial = t->band == FM ? fm_dial : am_dial;
    unsigned count = t->band == FM ? sizeof(fm_dial) : sizeof(am_dial);
    unsigned i = 0;
    while (i < count && (up ? dial[i] <= t->channel : dial[i] < t->channel)) i++;
    if (up) t->channel = dial[i == count ? 0 : i];
    else t->channel = dial[i == 0 ? count-1 : i-1];
    t->preset = 0;
}

typedef struct { int sec, ns; } RadioTime;
extern int clock_gettime(int, RadioTime *);
static unsigned radio_ms(void) {
    RadioTime now;
    if (clock_gettime(1, &now)) _exit(8); /* CLOCK_MONOTONIC */
    return (unsigned)now.sec * 1000 + (unsigned)now.ns / 1000000;
}

enum { DWELL_MS = 5000 };
static struct {
    Tuner *tuner;
    unsigned due, left;
    unsigned char channel, preset;
} scan;

static void radio_status(int fd, unsigned char *seq, const Tuner *t) {
    /* Normal or seek scan, FM stereo, no RDS or HD. Send the 15-byte status followed
     * by 12 channel indices and two clear fine-tuning masks. */
    unsigned char mode = scan.tuner == t ? 0x70 : 0x10;
    unsigned char reply[35] = {0x16, *seq, t->band, 30, 0x59, t->band, t->channel,
                               mode | t->preset, t->band == FM};
    for (unsigned i = 0; i < PRESETS; i++) reply[20+i] = t->memory[i];
    for (unsigned i = 1; i < sizeof(reply) - 1; i++) reply[34] ^= reply[i];
    if (write(fd, reply, sizeof(reply)) != sizeof(reply)) _exit(4);
    (*seq)++;
    if (t->band == FM) NOTE("LAB_RADIO_FM");
    else NOTE("LAB_RADIO_AM");
}

/* After one pass, return to the original station. A manual stop keeps the
 * displayed channel. No periodic wakeups when the radio is idle. */
static int radio_timeout(int fd, unsigned char *seq) {
    Tuner *t = scan.tuner;
    if (!t) return -1;
    unsigned now = radio_ms();
    int wait = (int)(scan.due - now);
    if (wait > 0) return wait;
    if (--scan.left) {
        seek_station(t, 1);
        scan.due = now + DWELL_MS;
    } else {
        t->channel = scan.channel;
        t->preset = scan.preset;
        scan.tuner = 0;
    }
    radio_status(fd, seq, t);
    return scan.tuner ? DWELL_MS : -1;
}

static void radio_input(int fd, unsigned char *seq, const unsigned char *frame) {
    unsigned char band = frame[2], size = frame[3], func = frame[4], check = 0;
    if (size == 0 || size > 5) return;
    for (unsigned i = 1; i <= 4u + size; i++) check ^= frame[i];
    if (check) return;
    if (band == 0xc1 && size == 1 && func == 0x49) {
        /* Virtual audio jack, no video signal or host audio. */
        unsigned char jack[] = {0x16, *seq, 0xc1, 2, 0x59, 1, *seq ^ 0xc1 ^ 2 ^ 0x59 ^ 1};
        if (write(fd, jack, sizeof(jack)) != sizeof(jack)) _exit(4);
        (*seq)++;
        NOTE("LAB_AUX_STATUS");
        return;
    }
    if (band == 0xe0 && size == 2 && func == 4) { /* selected source */
        band = frame[5];
        if (scan.tuner && band != scan.tuner->band) scan.tuner = 0;
        func = 0x49;
    }
    if (band != FM && band != AM) return;
    Tuner *t = band == FM ? &fm : &am;
    unsigned char last = band == FM ? 102 : 118;
    if (func == 0x49 && (size == 1 || frame[2] == 0xe0)) {
        /* Status reads may target the other band's cached state. */
        radio_status(fd, seq, t);
        return;
    }
    if (func == 0x20 && size == 1) {
        if (scan.tuner != t) {
            scan.tuner = t;
            scan.channel = t->channel;
            scan.preset = t->preset;
            scan.left = band == FM ? sizeof(fm_dial) : sizeof(am_dial);
            scan.due = radio_ms() + DWELL_MS;
            seek_station(t, 1);
        }
        radio_status(fd, seq, t);
        return;
    }
    if ((func == 0x2a || func == 0x29) && size == 2) {
        if (!frame[5] || frame[5] > PRESETS) return;
        t->preset = frame[5];
        if (func == 0x29) t->memory[t->preset-1] = t->channel;
        else t->channel = t->memory[t->preset-1];
    } else if (func == 0x2b && size == 5 && frame[5] <= last &&
               !frame[6] && !frame[7] && !frame[8]) {
        t->channel = frame[5];
        t->preset = 0;
    } else if ((func == 0x24 || func == 0x25) && size == 2) {
        /* The front panel sends zero for a single detent. */
        int steps = frame[5] ? frame[5] : 1;
        int pos = t->channel + (func == 0x24 ? steps : -steps);
        while (pos < 0) pos += last + 1;
        while (pos > last) pos -= last + 1;
        t->channel = pos;
        t->preset = 0;
    } else if ((func == 0x27 || func == 0x28) && size == 1) {
        seek_station(t, func == 0x27);
    } else if (size != 1 || (func != 0x21 && func != 0x2c)) {
        return;
    }
    if (scan.tuner == t) scan.tuner = 0;
    radio_status(fd, seq, t);
}
