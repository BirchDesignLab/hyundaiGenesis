/* The disposable board's 800 x 480 RGB565 panel. No access to a device
 * outside QEMU. The safety screen remains owned by the Android framework. */
typedef unsigned short Pixel;
enum { PIXELS=800*480, BYTES=PIXELS*2 };
extern int open(const char *, int, ...);
extern int read(int, void *, unsigned);
extern int close(int);
extern int memcmp(const void *, const void *, unsigned);
extern void *memcpy(void *, const void *, unsigned);

extern void *mmap(void *,unsigned,int,int,int,long);
extern int munmap(void *,unsigned);

static inline Pixel *scanout(void) {
    int fd=open("/dev/graphics/fb0",2);
    if(fd<0) return 0;
    Pixel *screen=mmap(0,BYTES,3,1,fd,0);
    close(fd);
    return screen==(void *)-1 ? 0 : screen;
}
static inline int blank(const Pixel *frame) {
    for(int i=0;i<PIXELS;i++) if(frame[i]) return 0;
    return 1;
}
static inline void mark_slot(Pixel *frame,int slot) {
    for(int i=0;i<6;i++) {
        int x0=(2*i+1)*800/12-45;
        for(int y=395;y<399;y++) for(int x=x0;x<x0+90;x++)
            frame[y*800+x]=i==slot ? 0xffb8 : frame[y*800+x0-1];
    }
}
#ifdef BIRCH_ART
#include "home/sheet.h"
static inline int artwork(const char *path, Pixel *out) { return read_sheet(path,out,BYTES); }
#else
static inline int artwork(const char *path, Pixel *out) { (void)path; (void)out; return 0; }
#endif

/* Read Android's local RTC directly. No clock setters or controller
 * requests. Keep only the small strip behind the changing digits. */
enum { GLYPHS=14, CELL=22, FONT_H=36, CLOCK_X=37, CLOCK_Y=244, CLOCK_W=158 };
struct EarlyClock {
    unsigned char alpha[FONT_H][CELL*GLYPHS];
    Pixel behind[FONT_H][CLOCK_W];
    int minute;
};
extern long time(long *);
struct LocalTime { int second,minute,hour,day,month,year; long rest[16]; };
extern struct LocalTime *localtime_r(const long *,struct LocalTime *);
static inline int minute_of_day(void) {
    struct LocalTime local;
    long stamp=time(0);
    if(!localtime_r(&stamp,&local) || local.year<115) return -1;
    return local.hour*60+local.minute;
}

static inline void render_time(Pixel *image,struct EarlyClock *clock,int minute) {
    int hour=(minute/60+11)%12+1;
    int digits[]={hour<10 ? -1 : 1,hour%10,10,minute%60/10,minute%10,minute<720 ? 11 : 12,13};
    clock->minute=minute;
    for(int y=0;y<FONT_H;y++) {
        Pixel *dst=image+800*(CLOCK_Y+y)+CLOCK_X;
        memcpy(dst,clock->behind[y],2*CLOCK_W);
        for(int k=0;k<7;k++) if(digits[k]>=0) {
            int start=k*CELL+(k>=5 ? 4 : 0)-(hour<10 ? CELL : 0);
            for(int x=0;x<CELL;x++) {
                int alpha=clock->alpha[y][digits[k]*CELL+x];
                Pixel p=dst[start+x];
                int r=p>>11,g=p>>5&63,b=p&31;
                r+=((31-r)*alpha+127)/255;
                g+=((62-g)*alpha+127)/255;
                b+=((29-b)*alpha+127)/255;
                dst[start+x]=(r<<11)|(g<<5)|b;
            }
        }
    }
}
static inline void start_clock(Pixel *image,struct EarlyClock *clock) {
    int fd=open("/birch/clock",0);
    if(fd<0) return;
    int size=read(fd,clock->alpha,sizeof(clock->alpha));
    close(fd);
    int now=minute_of_day();
    if(size!=sizeof(clock->alpha) || now<0) { clock->minute=-1; return; }
    for(int y=0;y<FONT_H;y++)
        memcpy(clock->behind[y],image+800*(CLOCK_Y+y)+CLOCK_X,2*CLOCK_W);
    render_time(image,clock,now);
}

/* Two observed en_US screens only. Reject other displays including a
 * pressed button, language picker, camera or popup. Keep the actual text
 * and button faces at their original coordinates in both states. */
static inline int notice_state(const Pixel *frame) {
    if(frame[0] || frame[PIXELS-1] || frame[117*800+400]!=2774) return 0;
    unsigned stamp=2166136261u;
    for(int i=0;i<PIXELS;i++) stamp=(stamp^frame[i])*16777619u;
    return stamp==0xbf63f078 ? 1 : stamp==0x38a68e2a ? 2 : 0;
}

static inline void style_notice(Pixel *frame, const Pixel *art) {
    for(int y=0;y<480;y++) for(int x=0;x<800;x++) {
        int i=y*800+x;
        if(y>=423 && y<468 && ((x>=9 && x<395) || (x>=405 && x<791))) continue;
        if(y>=150 && y<408 && frame[i]!=0 && frame[i]!=2048) continue;
        frame[i]=art[i];
    }
}
