/* UI-thread receiver policy shared by Android, the silent preview and tests.
 * Track connection, requested route and receiver confirmation separately. */
struct Receiver {
    int enabled, route, source, frequency;
    int last_fm, last_am; /* Last valid reports. Only for a tentative dial. */
    int available, connecting, playing, call, projection, link_reported;
    int started, recover, pending, goal, failed;
};

static int mode_source(int mode) {
    switch(mode) {
        case 354: case 355: return FM;
        case 356: return AM;
        case 256: return BT;
        case 322: return USB;
        case 327: return AUX;
        default: return NONE;
    }
}
static int radio_band(int source) { return source==FM || source==AM; }
static int suspended(const struct Receiver *r) { return r->call || r->projection; }
static int is_active(const struct Receiver *r, int source) {
    return r->enabled && r->source==source && !r->pending;
}
static int warm_band(const struct Receiver *r, int band, int goal) {
    return goal==-1 && radio_band(band) && radio_band(r->source) && r->source!=band &&
           is_active(r,r->source) && r->route==r->source && r->frequency && !r->failed && !suspended(r);
}
static int can_request(const struct Receiver *r, int source) {
    return !r->call && (source!=BT || r->available) &&
           (!r->projection || (source!=BT && source!=USB));
}

/* Only a new stereo link, or the end of the last interruption on a
 * restored link, may reselect Bluetooth. Never toggle playback here. */
static int take_recovery(struct Receiver *r) {
    if(!r->recover || !r->available || suspended(r) || r->pending) return 0;
    r->recover=0;
    return 1;
}
static int stereo_link(struct Receiver *r, int state) {
    if(state<0 || state>3) return 0;
    r->link_reported=1;
    if(state==1) {
        r->connecting=!r->available;
        return 0;
    }
    r->connecting=0;
    if(state) {
        if(r->available && (r->pending==BT || is_active(r,BT))) r->recover=1;
        if(r->source==BT) { r->source=NONE; r->playing=0; }
        if(r->route==BT) r->route=NONE;
        if(r->pending==BT) r->pending=NONE;
        if(r->failed==BT) r->failed=NONE;
        r->available=0;
        return 0;
    }
    if(r->available) return 0;
    r->available=1;
    if(!r->started && !r->enabled && !r->pending && !r->route) r->recover=1;
    r->started=1;
    return take_recovery(r);
}

/* Called once for an already connected sink. A newer asynchronous
 * report always wins, even if the intervening state was disconnected. */
static int stereo_snapshot(struct Receiver *r) {
    if(r->link_reported) return -1;
    return stereo_link(r,0);
}

static int interrupt_audio(struct Receiver *r, int call, int projection) {
    r->call=call;
    r->projection=projection;
    if(suspended(r) && r->pending==BT) {
        r->recover=1;
        r->pending=NONE;
    }
    return take_recovery(r);
}
static void receiver_power(struct Receiver *r, int on) {
    if(on) r->started=1;
    else if(r->enabled || r->pending || r->recover) {
        // Respect AV off even during an unconfirmed startup request.
        r->recover=r->pending=r->failed=r->playing=0;
        r->route=r->source=NONE;
        r->frequency=0;
    }
    r->enabled=on;
}
static int begin_source(struct Receiver *r, int source, int goal) {
    if(!can_request(r,source) || (r->pending==source && r->goal==goal)) return 0;
    r->started=1;
    r->recover=r->failed=0;
    r->pending=source;
    r->goal=goal;
    return 1;
}
static void source_timeout(struct Receiver *r) {
    r->failed=r->pending;
    r->pending=NONE;
}
static void clear_source(struct Receiver *r, int source) {
    if(r->source==source) { r->source=NONE; r->playing=0; }
    if(r->route==source) r->route=NONE;
    if(r->pending==source) source_timeout(r);
}
static void receiver_mode(struct Receiver *r, int source) {
    if(r->pending && source!=r->pending) return;
    if(source==BT && (!r->available || suspended(r))) return;
    if(source==NONE && suspended(r) && is_active(r,BT)) r->recover=1;
    else if(source!=NONE) r->recover=0;
    r->route=source;
    if(source!=r->source) { r->source=NONE; r->frequency=0; r->playing=0; }
    if(source && !radio_band(source)) {
        r->source=source;
        r->pending=r->failed=NONE;
    }
}

/* Only matching, valid receiver data can replace the displayed station.
 * Ignore delayed metadata from a previous source and intermediate results
 * from fast, successive steps. External mode changes are authoritative. */
static int source_report(struct Receiver *r, int source, int frequency) {
    if(!source || (source==BT && (!r->available || suspended(r)))) return 0;
    if(source==FM && (frequency<875 || frequency>1079 || !(frequency%2))) return 0;
    if(source==AM && (frequency<530 || frequency>1710 || frequency%10)) return 0;
    if(r->pending) {
        if(source!=r->pending || (radio_band(source) && r->goal>0 && r->goal!=frequency)) return 0;
    } else if((r->route && r->route!=source) || (r->recover && source!=BT)) return 0;
    if(source!=r->source) r->playing=0;
    r->source=source;
    r->frequency=frequency;
    if(source==FM) r->last_fm=frequency;
    if(source==AM) r->last_am=frequency;
    if(r->pending || r->enabled) r->route=source;
    r->pending=r->failed=NONE;
    return 1;
}

static int dial_preview(const struct Receiver *r) {
    if(!radio_band(r->pending)) return r->frequency;
    if(r->goal>0) return r->goal;
    return r->pending==FM ? r->last_fm : r->last_am;
}
static int step_from(const struct Receiver *r) {
    return r->pending==r->source && r->goal>0 ? r->goal : r->frequency;
}

static int accept_playback(struct Receiver *r, int playing) {
    if(!r->available || r->source!=BT || r->pending || r->playing==playing ||
       (playing && suspended(r))) return 0;
    r->playing=playing;
    return 1;
}

struct CabinStatus { int driver, passenger, fan, cooling, automatic; };
static int degrees(float f) {
    return f>=55 && f<=90 ? (int)(f+.5f) : 0;
}
static struct CabinStatus temperatures(float dr, float ps, int level, int cooling, int automatic) {
    struct CabinStatus result={degrees(dr),degrees(ps),level, cooling==1,automatic==1};
    if(!result.driver || !result.passenger || level<0 || level>8) return (struct CabinStatus){0};
    return result;
}
