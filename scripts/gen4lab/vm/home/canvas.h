/* Android Canvas runs on the guest UI thread. Decode each finish once.
 * Bitmap references remain valid until the UI releases its resources. */
#define BITMAP "Landroid/graphics/Bitmap;"
#define BOX "Landroid/graphics/Rect;"
#define FACE "Landroid/graphics/Typeface;"
static jobject landscape, trim, cabin, gallery, src, dst, sans, serif;
static jmethodID draw_part, bounds, typeface, clip_id;
static jfieldID top_id,bottom_id,left_id,right_id;
/* Resolve Canvas methods once. No frame timer or per-frame bitmap allocation. */
static jmethodID color_id, line_id, width_id, rect_id, circle_id, size_id, text_id, measure_id;
#define PAINT "Landroid/graphics/Paint;"
static void methods(JNIEnv *e, jobject canvas) {
    if (color_id) return;
    draw_part = method(e, canvas, "drawBitmap", "(" BITMAP BOX BOX PAINT ")V");
    bounds = method(e, src, "set", "(IIII)V");
    clip_id = method(e, canvas, "getClipBounds", "(" BOX ")Z");
    jclass box=J(GetObjectClass,src);
    top_id=J(GetFieldID,box,"top","I");
    bottom_id=J(GetFieldID,box,"bottom","I");
    left_id=J(GetFieldID,box,"left","I");
    right_id=J(GetFieldID,box,"right","I");
    typeface = method(e, paint, "setTypeface", "(" FACE ")" FACE);
    color_id = method(e, paint, "setColor", "(I)V");
    width_id = method(e, paint, "setStrokeWidth", "(F)V");
    size_id = method(e, paint, "setTextSize", "(F)V");
    measure_id = method(e, paint, "measureText", "(" STRING ")F");
    line_id = method(e, canvas, "drawLine", "(FFFF" PAINT ")V");
    rect_id = method(e, canvas, "drawRect", "(FFFF" PAINT ")V");
    circle_id = method(e, canvas, "drawCircle", "(FFF" PAINT ")V");
    text_id = method(e, canvas, "drawText", "(" STRING "FF" PAINT ")V");
}

static void line(JNIEnv *e, jobject c, float x, float y, float x2, float y2, float width, unsigned color) {
    J(CallVoidMethod, paint, color_id, color);
    J(CallVoidMethod, paint, width_id, width);
    J(CallVoidMethod, c, line_id, x, y, x2, y2, paint);
}

static void rect(JNIEnv *e, jobject c, float x, float y, float w, float h, unsigned color) {
    J(CallVoidMethod, paint, color_id, color);
    J(CallVoidMethod, c, rect_id, x, y, x+w, y+h, paint);
}

static void dot(JNIEnv *e, jobject c, float x, float y, float r, unsigned color) {
    J(CallVoidMethod, paint, color_id, color);
    J(CallVoidMethod, c, circle_id, x, y, r, paint);
}
static void text(JNIEnv *e, jobject c, const char *s, float x, float y, float size,
                 unsigned color, int book, int left) {
    jobject prev = J(CallObjectMethod, paint, typeface, book ? serif : sans);
    if (prev) J(DeleteLocalRef, prev);
    J(CallVoidMethod, paint, color_id, color);
    J(CallVoidMethod, paint, size_id, size);
    jstring str = STR(s);
    float offset = left ? 0 : J(CallFloatMethod, paint, measure_id, str)*.5f;
    J(CallVoidMethod, c, text_id, str, x-offset, y, paint);
    J(DeleteLocalRef, str);
}

#define LABEL(s,x,y,sz,color) text(e,c,s,x,y,sz,color,0,0)
#define BOOK(s,x,y,sz,color) text(e,c,s,x,y,sz,color,1,0)
#define RULE(x,y,w,h,color) rect(e,c,x,y,w,h,color)

static void blit(JNIEnv *e, jobject c, jobject image, int u, int v, int w, int h, int x, int y) {
    J(CallVoidMethod, src, bounds, u,v,u+w,v+h);
    J(CallVoidMethod, dst, bounds, x,y,x+w,y+h);
    J(CallVoidMethod, c, draw_part, image, src, dst, 0);
}

static jobject resource(JNIEnv *e, const char *type, const char *fn, const char *sig, const char *path) {
    jclass cls = CLASS(type);
    jobject value = J(CallStaticObjectMethod, cls, J(GetStaticMethodID,cls,fn,sig), STR(path));
    if((*e)->ExceptionCheck(e)) { (*e)->ExceptionClear(e); return 0; }
    return value ? J(NewGlobalRef, value) : 0;
}

/* Android NDK bitmap interface. Check the actual row stride and format
 * before loading a build-time sheet directly into its final storage. */
struct BitmapInfo { unsigned width,height,stride; int format; unsigned flags; };
extern int AndroidBitmap_getInfo(JNIEnv *,jobject,struct BitmapInfo *);
extern int AndroidBitmap_lockPixels(JNIEnv *,jobject,void **);
extern int AndroidBitmap_unlockPixels(JNIEnv *,jobject);

static jobject sheet(JNIEnv *e, int fd, int w, int h, int opaque) {
    const char *config="Landroid/graphics/Bitmap$Config;";
    jclass cf=CLASS("android/graphics/Bitmap$Config");
    jobject format=J(GetStaticObjectField,cf,J(GetStaticFieldID,cf,opaque ? "RGB_565" : "ARGB_8888",config));
    jclass type=CLASS("android/graphics/Bitmap");
    jobject bmp=J(CallStaticObjectMethod,type,J(GetStaticMethodID,type,"createBitmap",
        "(IILandroid/graphics/Bitmap$Config;)" BITMAP),w,h,format);
    struct BitmapInfo info;
    void *pixels=0;
    unsigned row=w*(opaque ? 2 : 4);
    if(!bmp || AndroidBitmap_getInfo(e,bmp,&info) ||
       info.width!=(unsigned)w || info.height!=(unsigned)h || info.stride!=row ||
       info.format!=(opaque ? 4 : 1) || AndroidBitmap_lockPixels(e,bmp,&pixels)) return 0;
    int length=row*h;
    int loaded=pixels && read(fd,pixels,length)==length;
    if(AndroidBitmap_unlockPixels(e,bmp) || !loaded) return 0;
    return J(NewGlobalRef,bmp);
}

static jobject image(JNIEnv *e, const char *name, const char *suffix) {
    char path[64];
    int small=!strcmp(suffix,"Trim");
    snprintf(path,sizeof(path),"/birch/%s%s.%s",name,suffix,*suffix ? "rgba" : "565");
    int fd=open(path,0);
    if(fd>=0) {
        jobject bmp=sheet(e,fd,small ? 700 : 800,small ? 400 : 480,!*suffix);
        close(fd);
        if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
        return bmp;
    }
    snprintf(path,sizeof(path),"/birch/%s%s.png",name,suffix);
    return resource(e,"android/graphics/BitmapFactory","decodeFile","(" STRING ")" BITMAP,path);
}

static void drop_image(JNIEnv *e, jobject *obj) {
    if (*obj) {
        VOID(*obj,"recycle","()V");
        J(DeleteGlobalRef,*obj);
        *obj = 0;
    }
}

struct Material { jobject art, icons, instruments; };
static struct Material cache[3];
static jobject warmer;
static void discard(JNIEnv *e, struct Material item) {
    drop_image(e,&item.art);
    drop_image(e,&item.icons);
    drop_image(e,&item.instruments);
}

static void release_panel(JNIEnv *e) {
    pthread_mutex_lock(&mutex);
    if(warmer) J(DeleteGlobalRef,warmer);
    warmer=0;
    if(connected) J(DeleteGlobalRef,connected);
    connected=0;
    struct Material old[3];
    for(int i=0;i<3;i++) { old[i]=cache[i]; cache[i]=(struct Material){0}; }
    pthread_mutex_unlock(&mutex);
    landscape=trim=cabin=0;
    for(int i=0;i<3;i++) discard(e,old[i]);
    drop_image(e,&gallery);
    J(DeleteGlobalRef,src);
    J(DeleteGlobalRef,dst);
    J(DeleteGlobalRef,sans);
    J(DeleteGlobalRef,serif);
}

/* Only the first finish is loaded on the startup path. The other six
 * bitmaps cost at most 6.6 MiB. A racing tap may complete
 * its own decode. Never publish twice or after the activity is gone. */
static struct Material material(JNIEnv *e, int i, jobject worker) {
    pthread_mutex_lock(&mutex);
    struct Material item=cache[i];
    int current=!worker || J(IsSameObject,worker,warmer);
    pthread_mutex_unlock(&mutex);
    if(!current || item.art) return item;
    const char *name=finishes[i].name;
    struct Material fresh={image(e,name,""),image(e,name,"Trim"),image(e,name,"Cabin")};
    if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
    pthread_mutex_lock(&mutex);
    if(fresh.art && fresh.icons && fresh.instruments && !cache[i].art &&
       (!worker || J(IsSameObject,worker,warmer))) {
        cache[i]=fresh;
        fresh=(struct Material){0};
    }
    item=cache[i];
    pthread_mutex_unlock(&mutex);
    discard(e,fresh);
    return item;
}
void Java_lab_Warm_run(JNIEnv *e, jobject worker) {
    pthread_mutex_lock(&mutex);
    int current=connected && panel && J(IsSameObject,worker,warmer);
    jobject view=current ? J(NewLocalRef,panel) : 0;
    jobject callback=current ? J(NewLocalRef,connected) : 0;
    pthread_mutex_unlock(&mutex);
    if(view && callback && already_connected(e)) {
        jobject ctx=CALL(view,"getContext","()Landroid/content/Context;");
        VOID(ctx,"runOnUiThread","(" RUNNABLE ")V",callback);
    }
    for(int i=0;i<3;i++) material(e,i,worker);
    LOG("Finishes warmed");
}
static void warm_materials(JNIEnv *e) {
    jobject worker=create(e,"lab/Warm");
    VOID(worker,"setPriority","(I)V",3);
    jobject callback=demo ? 0 : create(e,"lab/Connected");
    pthread_mutex_lock(&mutex);
    if(callback) connected=J(NewGlobalRef,callback);
    warmer=J(NewGlobalRef,worker);
    pthread_mutex_unlock(&mutex);
    VOID(worker,"start","()V");
}
static int load_material(JNIEnv *e, int i) {
    struct Material item=material(e,i,0);
    if(!item.art) { LOG("Incomplete artwork"); return 0; }
    landscape=item.art;
    trim=item.icons;
    cabin=item.instruments;
    LOG("Finish %s",finishes[i].name);
    return 1;
}

static void load_resources(JNIEnv *e) {
    src = J(NewGlobalRef,create(e,"android/graphics/Rect"));
    dst = J(NewGlobalRef,create(e,"android/graphics/Rect"));
    sans = resource(e,"android/graphics/Typeface","createFromFile","(" STRING ")" FACE,
                    "/system/fonts/DroidSans.ttf");
    serif = resource(e,"android/graphics/Typeface","createFromFile","(" STRING ")" FACE,
                     "/system/fonts/DroidSerif-Regular.ttf");
    gallery = image(e,"Gallery","");
}
