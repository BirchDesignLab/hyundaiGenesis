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

static jobject image(JNIEnv *e, const char *name, const char *suffix) {
    char path[64];
    /* A single, pre-expanded finish in the disposable boot archive avoids
     * decoding three large PNGs on the cold UI thread. No saved frame. */
    snprintf(path,sizeof(path),"/birch/%s%s.argb",name,suffix);
    int fd=open(path,0);
    if(fd>=0) {
        enum { COUNT=800*480 };
        jintArray data=J(NewIntArray,COUNT);
        jint *raw=data ? J(GetIntArrayElements,data,0) : 0;
        int loaded=raw && read(fd,raw,4*COUNT)==4*COUNT;
        close(fd);
        if(raw) J(ReleaseIntArrayElements,data,raw,0);
        if(loaded) {
            jclass type=CLASS("android/graphics/Bitmap");
            const char *config="Landroid/graphics/Bitmap$Config;";
            jclass cf=CLASS("android/graphics/Bitmap$Config");
            // The opaque scene goes straight to the panel format. Preserve
            // full alpha for the two transparent instrument sheets.
            jobject argb=J(GetStaticObjectField,cf,J(GetStaticFieldID,cf,*suffix ? "ARGB_8888" : "RGB_565",config));
            jobject bmp=J(CallStaticObjectMethod,type,J(GetStaticMethodID,type,"createBitmap",
                "([IIILandroid/graphics/Bitmap$Config;)" BITMAP),data,800,480,argb);
            J(DeleteLocalRef,data);
            if(bmp) return J(NewGlobalRef,bmp);
        }
        if((*e)->ExceptionCheck(e)) (*e)->ExceptionClear(e);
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

/* Only the first finish is decoded on the startup path. The other six
 * bitmaps cost at most 8.8 MiB at ARGB_8888. A racing tap may complete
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
    for(int i=0;i<3;i++) material(e,i,worker);
    LOG("Finishes warmed");
}
static void warm_materials(JNIEnv *e) {
    jobject worker=create(e,"lab/Warm");
    VOID(worker,"setPriority","(I)V",3);
    pthread_mutex_lock(&mutex);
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
