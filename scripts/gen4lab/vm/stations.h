/* A fixed set of simulated signals, independent of writable presets. */
static const unsigned char fm_dial[] = {1, 3, 19, 33, 53, 56, 63, 83, 96, 102};
static const unsigned char am_dial[] = {0, 7, 24, 47, 48, 66, 87, 107, 118};

static unsigned char signal_channel(int fm_band,int channel,int up) {
    const unsigned char *dial=fm_band ? fm_dial : am_dial;
    unsigned count=fm_band ? sizeof(fm_dial) : sizeof(am_dial);
    unsigned i=0;
    while(i<count && (up ? dial[i]<=channel : dial[i]<channel)) i++;
    if(up) return dial[i==count ? 0 : i];
    return dial[i==0 ? count-1 : i-1];
}
