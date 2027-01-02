/* Android Canvas runs on the guest UI thread. Keep one finish resident
 * and reuse two Rects for all the icon blits. */
#define BITMAP "Landroid/graphics/Bitmap;"
#define BOX "Landroid/graphics/Rect;"
#define FACE "Landroid/graphics/Typeface;"
static jobject landscape, trim, cabin, gallery, src, dst, sans, serif;
static jmethodID draw_part, bounds, typeface;
/* Resolve Canvas methods once. No frame timer or per-frame bitmap allocation. */
static jmethodID color_id, line_id, width_id, rect_id, circle_id, size_id, text_id, measure_id;
#define PAINT "Landroid/graphics/Paint;"
static void methods(JNIEnv *e, jobject canvas) {
    if (color_id) return;
    draw_part = method(e, canvas, "drawBitmap", "(" BITMAP BOX BOX PAINT ")V");
    bounds = method(e, src, "set", "(IIII)V");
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
    return value ? J(NewGlobalRef, value) : 0;
}

static jobject image(JNIEnv *e, const char *name, const char *suffix) {
    char path[64];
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

static void release_panel(JNIEnv *e) {
    drop_image(e,&landscape);
    drop_image(e,&trim);
    drop_image(e,&cabin);
    drop_image(e,&gallery);
    J(DeleteGlobalRef,src);
    J(DeleteGlobalRef,dst);
    J(DeleteGlobalRef,sans);
    J(DeleteGlobalRef,serif);
}

static void load_material(JNIEnv *e, const char *name) {
    drop_image(e,&landscape);
    drop_image(e,&trim);
    drop_image(e,&cabin);
    landscape = image(e,name,"");
    trim = image(e,name,"Trim");
    cabin = image(e,name,"Cabin");
    LOG("Finish %s",name);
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
