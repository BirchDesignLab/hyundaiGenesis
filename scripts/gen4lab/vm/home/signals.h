/* Receiver policy. Opening a page does not claim an audio source. */
struct AudioLink {
    int available, playing, startup_done;
};
static int connect_audio(struct AudioLink *link, int connected, int busy) {
    int select_default=connected && !link->available && !link->startup_done && !busy;
    if(connected) link->startup_done=1;
    else link->playing=0;
    link->available=connected;
    return select_default;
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
