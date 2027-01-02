/* The UI thread draws into Android's own window, at native panel resolution.
 * Keep G45's preview at the exact coordinates used by the original launcher. */
enum Key { IDLE, MAP, DIAL, BAND_FM, BAND_AM, THEME, MENUS, CABIN, SETUP };
enum { PAPER = 0xfff4f4ef, MUTED = 0xffb7c2c9, EDGE = 0xff34404b, INK = 0xff0b1118 };
static const struct Finish {
    unsigned accent, soft, surface, selected;
    const char *name;
} finishes[] = {
    {0xffffbc84, 0xff986446, 0xff19191d, 0xff392a24, "Copper"},
    {0xff72e6d3, 0xff387e79, 0xff0f1e24, 0xff193936, "Jade"},
    {0xff9ac8ff, 0xff46739f, 0xff121c2b, 0xff203858, "Glacier"}
};
static const struct Finish *finish = finishes;

/* Resolve Canvas methods once. The dial uses the same Paint and no bitmap
 * allocations. Android invalidates this View on events, never on a frame timer. */
static jmethodID color_id, line_id, width_id, rect_id, circle_id, size_id, text_id, measure_id;
#define PAINT "Landroid/graphics/Paint;"
static void methods(JNIEnv *e, jobject canvas) {
    if (color_id) return;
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

static void label(JNIEnv *e, jobject c, const char *s, float x, float y, float size, unsigned color) {
    J(CallVoidMethod, paint, color_id, color);
    J(CallVoidMethod, paint, size_id, size);
    jstring str = STR(s);
    float width = J(CallFloatMethod, paint, measure_id, str);
    J(CallVoidMethod, c, text_id, str, x - width/2, y, paint);
    J(DeleteLocalRef, str);
}

static void header(JNIEnv *e, jobject c) {
    for (int side = -1; side <= 1; side += 2)
        for (int i = 0; i < 3; i++)
            line(e, c, 153 + side*86, 27 + i*6, 153 + side*(130-i*12), 24 + i*6, 2, finish->accent);
    label(e, c, "G E N E S I S", 153, 41, 23, PAPER);
    label(e, c, date, 531, 39, 18, MUTED);
    rect(e, c, 613, 17, 1, 31, EDGE);
    label(e, c, clock_text, 705, 43, 29, PAPER);
    rect(e, c, 0, 64, 800, 1, finish->soft);
}

static void dial(JNIEnv *e, jobject c) {
    /* Fifty divisions sweep half a circle. The illuminated division follows
     * the actual widget value. With AV off there is no fictitious station. */
    int active = enabled && (source == FM || source == AM) && frequency;
    int point = -1;
    if (active) point = source == FM ? ((frequency-875)*50+102)/204 : ((frequency-530)*50+590)/1180;
    float u = -1, v = 0;
    for (int i = 0; i <= 50; i++) {
        int marker = i == point;
        int major = i % 5 == 0;
        float length = marker ? 33 : major ? 21 : 10;
        unsigned ink = marker ? PAPER : i < point ? finish->accent : major ? 0xff84929f : 0xff455360;
        line(e, c, 600 + u*164, 242 + v*151, 600 + u*(164-length), 242 + v*(151-length),
             marker ? 4 : major ? 2.6f : 1.6f, ink);
        if (marker) dot(e, c, 600 + u*171, 242 + v*158, 4, finish->accent);
        /* Rotate by pi/50, avoiding a libm dependency on the guest. */
        float old = u;
        u = old*0.99802673f - v*0.06279052f;
        v = old*0.06279052f + v*0.99802673f;
    }
    if (active) {
        char value[16];
        if (source == FM) snprintf(value, sizeof(value), "%d.%d", frequency/10, frequency%10);
        else snprintf(value, sizeof(value), "%d", frequency);
        label(e, c, value, 600, 205, 69, PAPER);
        label(e, c, source == FM ? "FM   /   MHz" : "AM   /   kHz", 600, 239, 19, finish->accent);
    } else if (enabled && source == AUX) {
        label(e, c, "AUX", 600, 205, 62, PAPER);
        label(e, c, "External audio", 600, 239, 19, finish->accent);
    } else {
        label(e, c, enabled ? "Radio" : "Audio off", 600, 202, 43, PAPER);
        label(e, c, "Open tuner", 600, 238, 19, finish->accent);
    }
    for (int i = 0; i < 3; i++) {
        int x = 467 + i*133;
        int selected = i < 2 && active && source == (i ? AM : FM);
        if (pressed == BAND_FM + i || selected) rect(e, c, x-57, 268, 114, 56, finish->selected);
        if (selected) rect(e, c, x-23, 322, 46, 2, finish->accent);
        if (i < 2) label(e, c, i ? "AM" : "FM", x, 304, 23, selected ? finish->accent : PAPER);
        else {
            dot(e, c, x - 45, 296, 7, finish->accent);
            label(e, c, finish->name, x+9, 303, 19, MUTED);
        }
    }
}

static void shortcuts(JNIEnv *e, jobject c) {
    const char *names[] = {"All Menus", "Climate", "Setup"};
    unsigned accent = finish->accent;
    rect(e, c, 416, 343, 368, 1, EDGE);
    for (int i = 0; i < 3; i++) {
        int x = 467+i*133;
        if (i) rect(e, c, x-67, 368, 1, 86, EDGE);
        if (pressed == MENUS+i) rect(e, c, x-64, 351, 128, 119, finish->selected);
        label(e, c, names[i], x, 448, 21, PAPER);
    }
    for (int i = -1; i <= 1; i++) {
        for (int j = -1; j <= 1; j++) rect(e, c, 463+i*13, 387+j*13, 8, 8, accent);
        int y = 391 + i*13, k = 733 + (i ? -8 : 8);
        line(e, c, 714, y, 752, y, 2.3f, accent);
        dot(e, c, k, y, 4.6f, accent);
    }
    /* Six-armed climate symbol. */
    float u = 0, v = -1;
    for (int i = 0; i < 6; i++) {
        line(e, c, 600, 391, 600+u*22, 391+v*22, 2.4f, accent);
        for (int sign = -1; sign <= 1; sign += 2)
            line(e, c, 600+u*10, 391+v*10, 600+u*16+v*6*sign, 391+v*16-u*6*sign, 2.2f, accent);
        float old = u;
        u = old*0.5f - v*0.8660254f;
        v = old*0.8660254f + v*0.5f;
    }
}

void Java_lab_Panel_onDraw(JNIEnv *e, jobject view, jobject c) {
    static int first = 1;
    methods(e, c);
    int height = INT(view, "getHeight", "()I");
    VOID(c, "drawColor", "(I)V", INK);
    if (height != 480) VOID(c, "translate", "(FF)V", 0.0, (float)(height-480));
    if (height == 480) header(e, c);
    rect(e, c, 404, 78, 392, 395, pressed == DIAL ? finish->selected : finish->surface);
    dial(e, c);
    shortcuts(e, c);
    jobject map = swap_global(e, 0, 0, &preview);
    if (pressed == MAP) rect(e, c, 0, 75, 402, 401, finish->accent);
    if (map) {
        VOID(c, "drawBitmap", "(Landroid/graphics/Bitmap;FF" PAINT ")V", map, 3.0, 78.0, 0);
        if (first) {
            LOG("Map drawn %dx%d height %d", INT(map, "getWidth", "()I"), INT(map, "getHeight", "()I"), height);
            first = 0;
        }
    } else label(e, c, "Opening navigation", 201, 277, 23, MUTED);
}

static void open_app(JNIEnv *e, jobject ctx, const char *pkg, const char *activity, const char *action) {
    jobject intent = intent_for(e, pkg, activity, action ? action : "android.intent.action.MAIN");
    if (!action) CALL(intent, "addCategory", "(" STRING ")" INTENT, STR("android.intent.category.LAUNCHER"));
    /* NEW_TASK and NO_ANIMATION. Keep normal task history in Android. */
    CALL(intent, "addFlags", "(I)" INTENT, 0x10010000);
    VOID(ctx, "startActivity", "(" INTENT ")V", intent);
    if (!(*e)->ExceptionCheck(e)) VOID(ctx, "overridePendingTransition", "(II)V", 0, 0);
}

static void select_key(JNIEnv *e, jobject ctx, int hit) {
    LOG("Tap %d", hit);
    switch (hit) {
        case MAP: open_app(e, ctx, NAV, NAV ".NaviApp", 0); break;
        case DIAL: open_app(e, ctx, RADIO, RADIO ".RadioMainActivity", 0); break;
        case BAND_FM: service(e, ctx, RADIO, RADIO ".RadioAppService", "com.hkmc.intent.action.FM1_SHORTCUT"); break;
        case BAND_AM: service(e, ctx, RADIO, RADIO ".RadioAppService", "com.hkmc.intent.action.AM_SHORTCUT"); break;
        case THEME:
            if (++finish == finishes + sizeof(finishes)/sizeof(*finishes)) finish = finishes;
            LOG("Finish %s", finish->name);
            break;
        case MENUS: open_app(e, ctx, "com.hkmc.system.app.allmenu", "com.hkmc.system.app.allmenu.ApplicationMenu", 0); break;
        case CABIN: open_app(e, ctx, CLIMATE, CLIMATE ".UIClimate", 0); break;
        case SETUP: open_app(e, ctx, "com.android.settings", "com.android.settings.Settings", "android.settings.SETTINGS"); break;
    }
}

jboolean Java_lab_Panel_onTouchEvent(JNIEnv *e, jobject view, jobject motion) {
    int action = INT(motion, "getAction", "()I");
    int x = J(CallFloatMethod, motion, method(e, motion, "getX", "()F"));
    int y = J(CallFloatMethod, motion, method(e, motion, "getY", "()F")) + 480 - INT(view, "getHeight", "()I");
    int column = x < 533 ? 0 : x < 667 ? 1 : 2;
    int hit = x < 0 || x >= 800 || y < 75 || y >= 476 ? IDLE :
              x < 402 ? MAP : y < 258 ? DIAL : (y < 344 ? BAND_FM : MENUS) + column;
    int old = pressed;
    if (action == 0) pressed = hit;
    else if (action == 1 && pressed == hit && hit != IDLE) {
        pressed = IDLE;
        jobject ctx = CALL(view, "getContext", "()Landroid/content/Context;");
        select_key(e, ctx, hit);
    } else if (action == 3 || hit != pressed) pressed = IDLE;
    if (old != pressed) update(e, view);
    return JNI_TRUE;
}
