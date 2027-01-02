/* Birch's outgoing 396 × 395 navigation frame. Check both rails and
 * their dark inset before considering a G45 starting window. */
enum { MAP_GRACE_MS=1100 };
static inline int navigation_frame_visible(const Pixel *screen) {
    if(!screen) return 0;
    Pixel edge=screen[54*800+199];
    if(edge!=0xfe71 && edge!=0xcd4e) return 0; /* day and night brass */
    const Pixel *bottom=screen+454*800;
    if(bottom[600]!=edge || bottom[199]!=edge || screen[54*800+600]!=edge) return 0;
    Pixel inset=screen[55*800+200];
    if(inset & 0xc618) return 0; /* Both high bits of each channel must be clear. */
    for(int x=199;x<=600;x++)
        if(screen[54*800+x]!=edge || bottom[x]!=edge) return 0;
    for(int x=200;x<600;x++)
        if(screen[55*800+x]!=inset || screen[453*800+x]!=inset) return 0;
    for(int y=55;y<454;y++)
        if(screen[y*800+199]!=edge || screen[y*800+600]!=edge ||
           screen[y*800+200]!=inset || screen[y*800+599]!=inset) return 0;
    return 1;
}

/* The G45 loading surface is either cleared or has a small neutral
 * spinner around (400,240). Any other content takes priority immediately. */
static inline int navigation_loading(const Pixel *frame) {
    unsigned count=0;
    if(!frame || frame[0] || frame[PIXELS-1]) return 0;
    for(int i=0;i<PIXELS;i++) if(frame[i]) {
        int x=2*(i%800)-799, y=2*(i/800)-479;
        int d=x*x+y*y;
        Pixel p=frame[i];
        int r=p>>11, g=(p>>6)&31, b=p&31;
        if(d<26*26*4 || d>42*42*4 || r-g>2 || g-r>2 || g-b>2 || b-g>2) return 0;
        ++count;
    }
    return !count || (count>=1400 && count<=1700);
}
