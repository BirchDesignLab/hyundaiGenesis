/* ES2 state for one context. Client pointers are local to the ARM guest.
 * Vertex and index data travel as bounded copies to Mesa buffer objects. */
extern U strlen(const char *);
extern void *malloc(U);
extern void free(void *);
enum { MAX_TRANSFER = 16*1024*1024, ARRAY = 0x8892, ELEMENT = 0x8893 };
static U pack = 4, unpack = 4, array, element;

void glGetIntegerv(U key, int *v) { request((Call){7, 0, {key}}, 0, v, 4096); }
void glGetFloatv(U key, float *v) { request((Call){8, 0, {key}}, 0, v, 4096); }
void glGetBooleanv(U key, unsigned char *v) { request((Call){9, 0, {key}}, 0, v, 1024); }
#define OBJECTS(suffix, id) \
void glGen##suffix(U n, U *out) { \
    if (n <= 4096 && out) request((Call){10, 0, {id, n}}, 0, out, 4*n); \
} \
void glDelete##suffix(U n, const U *names) { \
    if (n <= 4096 && names) request((Call){11, 4*n, {id, n}}, names, 0, 0); \
}
OBJECTS(Textures, 0)
OBJECTS(Buffers, 1)
OBJECTS(Framebuffers, 2)
OBJECTS(Renderbuffers, 3)
void glBindBuffer(U target, U name) {
    if (target == ARRAY) array = name;
    else if (target == ELEMENT) element = name;
    else return;
    request((Call){43, 0, {target, name}}, 0, 0, 0);
}
void glBufferData(U target, U bytes, const void *data, U usage) {
    if (bytes <= MAX_TRANSFER) request((Call){12, data ? bytes : 0, {target, bytes, usage}}, data, 0, 0);
}
void glBufferSubData(U target, U offset, U bytes, const void *data) {
    if (data) request((Call){13, bytes, {target, bytes, offset}}, data, 0, 0);
}
void glPixelStorei(U key, U value) {
    if (value != 1 && value != 2 && value != 4 && value != 8) return;
    if (key == 0x0cf5) unpack = value;
    if (key == 0x0d05) pack = value;
}
static U image_bytes(U w, U h, U fmt, U type, U alignment) {
    if (w > 4096 || h > 4096 || !w || !h) return 0;
    U bpp = 0;
    if (type == 0x1401) {
        if (fmt == 0x1906 || fmt == 0x1909) bpp = 1;
        if (fmt == 0x190a) bpp = 2;
        if (fmt == 0x1907) bpp = 3;
        if (fmt == 0x1908 || fmt == 0x80e1) bpp = 4;
    } else if ((fmt == 0x1907 && type == 0x8363) ||
               (fmt == 0x1908 && (type == 0x8033 || type == 0x8034))) bpp = 2;
    U row = w*bpp;
    return ((row + alignment - 1) & ~(alignment - 1))*(h-1) + row;
}
void glReadPixels(U x, U y, U w, U h, U fmt, U type, void *p) {
    static int logged;
    U bytes = image_bytes(w, h, fmt, type, pack);
    if (!logged++) LOG("read pixels %ux%u %x %x", w, h, fmt, type);
    if (p && bytes && w <= 800 && h <= 480 && x <= 800-w && y <= 480-h)
        request((Call){52, 0, {x, y, w, h, fmt, type, pack}}, 0, p, bytes);
}
void glTexImage2D(U t, U level, U internal, U w, U h, U border, U fmt, U type, const void *p) {
    U bytes = image_bytes(w, h, fmt, type, unpack);
    if (bytes && !border)
        request((Call){14, p ? bytes : 0, {t, level, internal, 0, w, h, fmt, type, unpack}}, p, 0, 0);
}
void glTexSubImage2D(U t, U level, U x, U y, U w, U h, U fmt, U type, const void *p) {
    U bytes = image_bytes(w, h, fmt, type, unpack);
    if (bytes && p) request((Call){15, bytes, {t, level, x, y, w, h, fmt, type, unpack}}, p, 0, 0);
}
void glCompressedTexImage2D(U t, U level, U fmt, U w, U h, U border, U n, const void *p) {
    if (p && n && !border) request((Call){16, n, {t, level, fmt, w, h}}, p, 0, 0);
}
U glCreateShader(U type) { return request((Call){20, 0, {type}}, 0, 0, 0); }
U glCreateProgram(void) { return request((Call){.op=21}, 0, 0, 0); }
void glShaderSource(U id, U count, const char **strings, const int *lengths) {
    if (count > 256 || !strings) return;
    U total = 0, lengths_copy[256];
    for (U i = 0; i < count; ++i) {
        if (!strings[i]) return;
        U n = !lengths || lengths[i] < 0 ? strlen(strings[i]) : (U)lengths[i];
        if (n > 1048576 - total) return;
        total += lengths_copy[i] = n;
    }
    if (!total) return;
    char *data = malloc(total);
    if (!data) return;
    U pos = 0;
    for (U i = 0; i < count; ++i) {
        memcpy(data + pos, strings[i], lengths_copy[i]);
        pos += lengths_copy[i];
    }
    request((Call){22, total, {id}}, data, 0, 0);
    free(data);
}
void glGetShaderiv(U id, U key, int *v) { *v = request((Call){23, 0, {id, key}}, 0, 0, 0); }
void glGetProgramiv(U id, U key, int *v) { *v = request((Call){24, 0, {id, key}}, 0, 0, 0); }
int glGetAttribLocation(U id, const char *s) { return request((Call){25, strlen(s), {id}}, s, 0, 0); }
int glGetUniformLocation(U id, const char *s) { return request((Call){26, strlen(s), {id}}, s, 0, 0); }
void glBindAttribLocation(U id, U i, const char *s) { request((Call){27, strlen(s), {id, i}}, s, 0, 0); }
void glGetShaderInfoLog(U id, U size, int *len, char *buf) {
    int n = request((Call){28, 0, {id, size}}, 0, buf, size);
    if (len) *len = n;
}
void glGetProgramInfoLog(U id, U size, int *len, char *buf) {
    int n = request((Call){29, 0, {id, size}}, 0, buf, size);
    if (len) *len = n;
}
#define MATRIX(n) \
void glUniformMatrix##n##fv(U loc, U count, U transpose, const float *v) { \
    if (count <= 4096 && v) request((Call){30, 4*n*n*count, {loc, count, n, transpose}}, v, 0, 0); \
}
MATRIX(2)
MATRIX(3)
MATRIX(4)
#define VECTOR(n) \
void glUniform##n##fv(U loc, U count, const float *v) { \
    if (count <= 4096 && v) request((Call){31, 4*n*count, {loc, count, n}}, v, 0, 0); \
} \
void glUniform##n##iv(U loc, U count, const int *v) { \
    if (count <= 4096 && v) request((Call){32, 4*n*count, {loc, count, n}}, v, 0, 0); \
}
VECTOR(1)
VECTOR(2)
VECTOR(3)
VECTOR(4)
U glCheckFramebufferStatus(U t) { return request((Call){33, 0, {t}}, 0, 0, 0); }
void glGetShaderPrecisionFormat(U t, U key, int *range, int *precision) {
    int values[3] = {0};
    request((Call){34, 0, {t, key}}, 0, values, sizeof(values));
    range[0] = values[0]; range[1] = values[1]; *precision = values[2];
}

typedef struct {
    U enabled, size, type, normalized, stride, buffer;
    const void *pointer;
} Attribute;
static Attribute attrs[16];
void glEnableVertexAttribArray(U index) {
    if (index >= 16) return;
    attrs[index].enabled = 1;
    request((Call){44, 0, {index, 1}}, 0, 0, 0);
}
void glDisableVertexAttribArray(U index) {
    if (index >= 16) return;
    attrs[index].enabled = 0;
    request((Call){44, 0, {index, 0}}, 0, 0, 0);
}
void glVertexAttribPointer(U i, U n, U type, U norm, U stride, const void *p) {
    if (i >= 16 || n < 1 || n > 4 || stride > 4096) return;
    attrs[i] = (Attribute){attrs[i].enabled, n, type, norm, stride, array, p};
}
static int vertices(U count) {
    if (count > 1048576) return 0;
    for (U i = 0; i < 16; ++i) {
        Attribute a = attrs[i];
        if (!a.enabled) continue;
        U bytes = 0, offset = 0;
        if (a.buffer) {
            offset = (U)a.pointer;
        } else {
            if (!count || !a.pointer || !a.size) return 0;
            U elem = 0;
            switch (a.type) {
            case 0x1400: case 0x1401: elem = 1; break;
            case 0x1402: case 0x1403: elem = 2; break;
            case 0x1406: case 0x140c: elem = 4; break;
            default: return 0;
            }
            U width = elem*a.size;
            U step = a.stride ? a.stride : width;
            bytes = step*(count-1) + width;
            if (bytes > MAX_TRANSFER) return 0;
        }
        request((Call){40, bytes, {i, a.size, a.type, a.normalized, a.stride, a.buffer, offset}},
                a.pointer, 0, 0);
    }
    return 1;
}
void glDrawArrays(U mode, U first, U count) {
    if (mode <= 6 && count && count <= 1048576 && first <= 1048576 && vertices(first + count))
        request((Call){41, 0, {mode, count, first}}, 0, 0, 0);
}
void glDrawElements(U mode, U count, U type, const void *indices) {
    if (mode > 6 || !count || count > 1048576) return;
    U max = 0, bytes = 0;
    U size = type == 0x1401 ? 1 : type == 0x1403 ? 2 : type == 0x1405 ? 4 : 0;
    if (!size) return;
    if (!element) {
        if (!indices) return;
        bytes = size*count;
        for (U i = 0; i < count; ++i) {
            U value = size == 1 ? ((const unsigned char *)indices)[i] :
                      size == 2 ? ((const unsigned short *)indices)[i] : ((const U *)indices)[i];
            if (value > max) max = value;
        }
    }
    if (vertices(element ? 0 : max+1))
        request((Call){42, bytes, {mode, count, type, element, element ? (U)indices : 0}}, indices, 0, 0);
}
