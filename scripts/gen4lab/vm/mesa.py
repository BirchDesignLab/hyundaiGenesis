"""Separate, networkless Mesa process for the optional virtual graphics device."""
import ctypes as c
import os
import struct
import sys
import time


I, P, F = c.c_int, c.c_void_p, c.c_float
HEADER = struct.Struct("<12I")
LIMIT = 16 * 1024 * 1024
ARRAY, ELEMENT = 0x8892, 0x8893
OBJECTS = ("Textures", "Buffers", "Framebuffers", "Renderbuffers")
PIXELS = {0x1906: 1, 0x1907: 3, 0x1908: 4, 0x1909: 1, 0x190a: 2, 0x80e1: 4}


def pixel_size(width, height, fmt, dtype, alignment):
    if width > 4096 or height > 4096 or alignment not in (1, 2, 4, 8):
        raise ValueError("invalid image geometry")
    if dtype == 0x1401 and fmt in PIXELS:
        bpp = PIXELS[fmt]
    elif (fmt, dtype) in ((0x1907, 0x8363), (0x1908, 0x8033), (0x1908, 0x8034)):
        bpp = 2
    else:
        raise ValueError("unsupported image format")
    row = width * bpp
    total = ((row + alignment - 1) // alignment * alignment) * max(height - 1, 0) + (row if height else 0)
    if total > LIMIT:
        raise ValueError("image too large")
    return total


def require(condition):
    if not condition:
        raise ValueError("invalid graphics command payload")


# Same truncation as the ARM window copy, with one lookup per channel.
RED = bytes(v & 0xf8 for v in range(256))
GREEN_HI = bytes(v >> 5 for v in range(256))
GREEN_LO = bytes((v & 0x1c) << 3 for v in range(256))
BLUE = bytes(v >> 3 for v in range(256))


def window_pixels(rgba, fmt):
    """Flip the fixed ES surface into Android row order and pack its window format."""
    require(len(rgba) == 800 * 480 * 4 and fmt in (1, 4))
    width = 800 * 4
    rows = b"".join(rgba[end - width:end] for end in range(len(rgba), 0, -width))
    if fmt == 1:
        return rows
    size = 800 * 480
    data = bytearray(2 * size)
    green = rows[1::4]
    lo = int.from_bytes(rows[2::4].translate(BLUE), "little") | int.from_bytes(green.translate(GREEN_LO), "little")
    hi = int.from_bytes(rows[::4].translate(RED), "little") | int.from_bytes(green.translate(GREEN_HI), "little")
    data[::2] = lo.to_bytes(size, "little")
    data[1::2] = hi.to_bytes(size, "little")
    return data


# Fixed API, no guest-specified symbols, addresses or function signatures.
SCALARS = (
    ("ClearColor", "ffff"), ("Clear", "i"), ("Viewport", "iiii"),
    ("Enable", "i"), ("Disable", "i"), ("BlendFunc", "ii"),
    ("Scissor", "iiii"), ("DepthMask", "i"), ("DepthFunc", "i"),
    ("ClearDepthf", "f"), ("ClearStencil", "i"), ("StencilMask", "i"),
    ("StencilFunc", "iii"), ("StencilOp", "iii"), ("ColorMask", "iiii"),
    ("PolygonOffset", "ff"), ("LineWidth", "f"), ("CullFace", "i"),
    ("FrontFace", "i"), ("ActiveTexture", "i"), ("BindTexture", "ii"),
    ("TexParameteri", "iii"), ("TexParameterf", "iif"), ("GenerateMipmap", "i"),
    ("AttachShader", "ii"), ("DetachShader", "ii"), ("CompileShader", "i"),
    ("DeleteShader", "i"), ("DeleteProgram", "i"), ("LinkProgram", "i"),
    ("UseProgram", "i"), ("ValidateProgram", "i"), ("Finish", ""), ("Flush", ""),
    ("Uniform1i", "ii"), ("Uniform1f", "if"), ("Uniform2f", "iff"),
    ("Uniform3f", "ifff"), ("Uniform4f", "iffff"), ("Hint", "ii"),
    ("BlendEquation", "i"), ("BlendFuncSeparate", "iiii"), ("BlendColor", "ffff"),
    ("BindFramebuffer", "ii"), ("BindRenderbuffer", "ii"),
    ("RenderbufferStorage", "iiii"), ("FramebufferRenderbuffer", "iiii"),
    ("FramebufferTexture2D", "iiiii"), ("DepthRangef", "ff"),
    ("BlendEquationSeparate", "ii"), ("SampleCoverage", "fi"),
    ("VertexAttrib4f", "iffff"), ("CopyTexSubImage2D", "iiiiiiii"),
)


BATCH_LIMIT = 256 * 1024
BATCHABLE = {11, 12, 13, 14, 15, 16, 22, 27, 30, 31, 32, 40, 41, 42, 43, 44}
BATCHABLE.update(op for op, (name, _) in enumerate(SCALARS, 100) if name not in ("Finish", "Flush"))


def batch_header():
    # Share the list with the ARM driver. Queries and barriers always wait.
    entries = ", ".join(f"[{op}]=1" for op in sorted(BATCHABLE))
    return (f"static const unsigned char can_batch[] = {{{entries}}};\n"
            f"static unsigned char queue[{BATCH_LIMIT}];\n")


def unpack_batch(data):
    require(0 < len(data) <= BATCH_LIMIT)
    pos = 0
    while pos < len(data):
        require(len(data) - pos >= HEADER.size)
        op, size, *args = HEADER.unpack_from(data, pos)
        pos += HEADER.size
        require(op in BATCHABLE and size <= len(data) - pos)
        yield op, args, data[pos:pos + size]
        pos += size


def scalar_wrappers():
    for op, (name, signature) in enumerate(SCALARS, 100):
        decl = ", ".join(f"{'float' if t == 'f' else 'U'} v{n}" for n, t in enumerate(signature)) or "void"
        args = ", ".join(f"bits(v{n})" if t == "f" else f"v{n}" for n, t in enumerate(signature)) or "0"
        yield f"void gl{name}({decl}) {{ request((Call){{{op}, 0, {{{args}}}}}, 0, 0, 0); }}"


def read(n):
    data = bytearray()
    while len(data) < n:
        part = os.read(0, n - len(data))
        if not part:
            raise EOFError
        data.extend(part)
    return bytes(data)


def send(data):
    data = memoryview(data)
    while data:
        data = data[os.write(1, data):]


def log(*args):
    print("LabMesa", *args, file=sys.stderr, flush=True)


class Renderer:
    """One 800x480 ES2 pbuffer. Only fixed, typed operations cross the VM boundary."""

    def __init__(self):
        self.lib = c.CDLL("libEGL.so.1")
        self.lib.eglGetProcAddress.restype = P
        self.funcs = {}
        self.dpy = self.fn("eglGetDisplay", P, P)(None)
        if not self.fn("eglInitialize", I, P, P, P)(self.dpy, None, None):
            raise RuntimeError("Mesa display unavailable")
        self.ctx = self.surface = None
        self.frames = 0
        self.draws = 0
        self.commands = self.requests = self.returned = self.repeats = 0
        self.first_frame = None
        self.uploads = {}

    def fn(self, name, result, *args):
        key = (name, result, args)
        if key not in self.funcs:
            ptr = self.lib.eglGetProcAddress(name.encode("ascii"))
            if not ptr:
                raise RuntimeError(f"missing {name}")
            self.funcs[key] = c.CFUNCTYPE(result, *args)(ptr)
        return self.funcs[key]

    def close(self):
        if self.ctx:
            self.fn("eglMakeCurrent", I, P, P, P, P)(self.dpy, None, None, None)
            self.fn("eglDestroyContext", I, P, P)(self.dpy, self.ctx)
        if self.surface:
            self.fn("eglDestroySurface", I, P, P)(self.dpy, self.surface)
        self.ctx = self.surface = None

    def start(self, rgba, depth, stencil, samples):
        self.close()
        self.previous = None
        self.uploads.clear()
        if rgba not in (0, 1) or depth not in (0, 16, 24, 32) or stencil not in (0, 8) or samples not in (0, 4):
            return 0
        config = (8, 8, 8, 8) if rgba else (5, 6, 5, 0)
        keys = (0x3024, 0x3023, 0x3022, 0x3021, 0x3025, 0x3026, 0x3031)
        configs, count, val = (P * 256)(), I(), I()
        if not self.fn("eglGetConfigs", I, P, P, I, P)(self.dpy, configs, len(configs), c.byref(count)):
            return 0
        get = self.fn("eglGetConfigAttrib", I, P, P, I, P)
        for cfg in configs[:count.value]:
            if all(get(self.dpy, cfg, k, c.byref(val)) and val.value == v
                   for k, v in zip(keys, (*config, depth, stencil, samples))):
                break
        else:
            return 0
        self.ctx = self.fn("eglCreateContext", P, P, P, P, P)(
            self.dpy, cfg, None, (I * 3)(0x3098, 2, 0x3038))
        self.surface = self.fn("eglCreatePbufferSurface", P, P, P, P)(
            self.dpy, cfg, (I * 5)(0x3057, 800, 0x3056, 480, 0x3038))
        if not (self.ctx and self.surface and self.fn("eglMakeCurrent", I, P, P, P, P)(
                self.dpy, self.surface, self.surface, self.ctx)):
            self.close()
            return 0
        name = self.fn("glGetString", c.c_char_p, I)(0x1f01)
        log("current", name, config, depth, stencil, samples)
        return 1

    def integer(self, tag):
        # Call only with fixed, scalar GL state names.
        result = I()
        self.fn("glGetIntegerv", None, I, P)(tag, c.byref(result))
        return result.value

    def buffer(self, target, name):
        self.fn("glBindBuffer", None, I, I)(target, name)
        actual = self.integer(0x8894 if target == ARRAY else 0x8895)
        require(actual == name)

    def upload(self, target, index, name, data):
        if not name:
            require(data)
            if index not in self.uploads:
                value = I()
                self.fn("glGenBuffers", None, I, P)(1, c.byref(value))
                self.uploads[index] = value.value
            name = self.uploads[index]
        require(name > 0)
        self.buffer(target, name)
        if data:
            self.fn("glBufferData", None, I, c.c_ssize_t, P, I)(target, len(data), data, 0x88e0)

    def geometry(self, op, a, data):
        if op == 40:  # A buffer offset or a bounded copy of a guest client array.
            index, n, typ, norm, stride, buffer, offset = a[:7]
            require(index < 16 and 1 <= n <= 4 and stride <= 4096 and offset <= LIMIT)
            require((buffer > 0 and not data) or (not buffer and data and offset == 0))
            old = self.integer(0x8894)
            self.upload(ARRAY, index, buffer, data)
            self.fn("glVertexAttribPointer", None, I, I, I, I, I, P)(index, n, typ, norm, stride, offset)
            self.buffer(ARRAY, old)
            return
        mode, count, kind, buffer, offset = a[:5]
        require(count <= 1048576 and mode <= 6)
        if op == 41:
            require(kind <= 1048576 and not data)
            self.fn("glDrawArrays", None, I, I, I)(mode, kind, count)
        else:
            size = {0x1401: 1, 0x1403: 2, 0x1405: 4}.get(kind)
            require(size and offset <= LIMIT and
                    ((buffer > 0 and not data) or (not buffer and len(data) == count*size and offset == 0)))
            old = self.integer(0x8895)
            self.upload(ELEMENT, 16, buffer, data)
            self.fn("glDrawElements", None, I, I, I, P)(mode, count, kind, offset)
            self.buffer(ELEMENT, old)
        self.draws += 1
        if self.draws in (1, 100, 1000):
            log("draw calls", self.draws)

    def objects(self, op, a, data):
        if op in (10, 11):
            kind, count = a[:2]
            require(kind < len(OBJECTS) and count <= 4096)
            if op == 10:
                out = (I * count)()
                self.fn("glGen" + OBJECTS[kind], None, I, P)(count, out)
                return 0, bytes(out)
            require(len(data) == count * 4)
            self.fn("glDelete" + OBJECTS[kind], None, I, P)(count, data)
        elif op in (12, 13):
            target, length, arg = a[:3]
            require(target in (ARRAY, ELEMENT) and length <= LIMIT)
            if op == 12:
                require(not data or len(data) == length)
                self.fn("glBufferData", None, I, c.c_ssize_t, P, I)(target, length, data or None, arg)
            else:
                require(len(data) == length and arg + length <= LIMIT)
                self.fn("glBufferSubData", None, I, c.c_ssize_t, c.c_ssize_t, P)(target, arg, length, data)
        elif op in (14, 15):
            size = pixel_size(*a[4:9])
            require(len(data) == size or (op == 14 and not data))
            self.fn("glPixelStorei", None, I, I)(0x0cf5, a[8])
            if op == 14:
                self.fn("glTexImage2D", None, *([I]*8), P)(a[0], a[1], a[2], a[4], a[5], 0, a[6], a[7], data or None)
            else:
                self.fn("glTexSubImage2D", None, *([I]*8), P)(*a[:8], data or None)
        elif op == 16:
            require(a[3] <= 4096 and a[4] <= 4096 and data)
            self.fn("glCompressedTexImage2D", None, *([I]*7), P)(*a[:5], 0, len(data), data)
        return 0, b""

    def program(self, op, a, data):
        if op == 20:
            return self.fn("glCreateShader", I, I)(a[0]), b""
        if op == 21:
            return self.fn("glCreateProgram", I)(), b""
        if op == 22:
            require(0 < len(data) <= 1048576)
            text = c.c_char_p(data)
            length = I(len(data))
            self.fn("glShaderSource", None, I, I, P, P)(a[0], 1, c.byref(text), c.byref(length))
        elif op in (23, 24):
            name = "glGetShaderiv" if op == 23 else "glGetProgramiv"
            out = (I * 4)()
            self.fn(name, None, I, I, P)(*a[:2], out)
            if a[1] in (0x8b81, 0x8b82) and out[0] == 0:
                log("shader or program unsuccessful")
            return out[0], b""
        elif op in (25, 26):
            name = "glGetAttribLocation" if op == 25 else "glGetUniformLocation"
            return self.fn(name, I, I, P)(a[0], data), b""
        elif op == 27:
            self.fn("glBindAttribLocation", None, I, I, P)(a[0], a[1], data)
        elif op in (28, 29):
            name = "glGetShaderInfoLog" if op == 28 else "glGetProgramInfoLog"
            out = c.create_string_buffer(min(65536, a[1]))
            n = I()
            self.fn(name, None, I, I, P, P)(a[0], len(out), c.byref(n), out)
            return n.value, out.raw
        elif op in (30, 31, 32):
            loc, count, width = a[:3]
            require(1 <= width <= 4 and count <= 4096)
            if op == 30:
                require(width >= 2 and len(data) == 4 * count * width * width)
                self.fn(f"glUniformMatrix{width}fv", None, I, I, I, P)(loc, count, a[3], data)
            else:
                require(len(data) == 4 * count * width)
                self.fn(f"glUniform{width}{'f' if op == 31 else 'i'}v", None, I, I, P)(loc, count, data)
        elif op == 33:
            return self.fn("glCheckFramebufferStatus", I, I)(a[0]), b""
        elif op == 34:
            out = (I * 3)()
            self.fn("glGetShaderPrecisionFormat", None, I, I, P, P)(a[0], a[1], out, c.byref(out, 8))
            return 0, bytes(out)
        return 0, b""

    def execute(self, op, a, data):
        if op == 1:
            return self.start(*a[:4]), b""
        if op == 2:
            self.close()
            return 1, b""
        if not self.ctx:
            raise ValueError("missing ES context")
        if op == 50:
            for code, args, body in unpack_batch(data):
                self.execute(code, args, body)
                self.commands += 1
            return 1, b""
        if op == 3:
            self.fn("glFinish", None)()
            self.frames += 1
            if self.first_frame is None:
                self.first_frame = time.monotonic()
            if self.frames <= 3 or self.frames % 100 == 0:
                log("frame", self.frames, "draws", self.draws, "seconds", round(time.monotonic() - self.first_frame, 3),
                    "requests", self.requests, "commands", self.commands)
            return 1, b""
        if op == 4:
            label = self.fn("glGetString", c.c_char_p, I)(a[0]) or b""
            return 1, label[:8191] + b"\0"
        if op == 5:
            return self.fn("glGetError", I)(), b""
        if op == 52:
            # ES client readback for the launcher preview, in GL row order.
            x, y, w, h, fmt, dtype, pack = a[:7]
            require(not data and w and h and x + w <= 800 and y + h <= 480)
            size = pixel_size(w, h, fmt, dtype, pack)
            dst = c.create_string_buffer(size)
            self.fn("glPixelStorei", None, I, I)(0x0d05, pack)
            self.fn("glReadPixels", None, I, I, I, I, I, I, P)(x, y, w, h, fmt, dtype, dst)
            self.fn("glPixelStorei", None, I, I)(0x0d05, 4)
            return 1, dst.raw
        if op in (6, 51):
            # A single, fixed-size read from our own offscreen color buffer.
            dst = c.create_string_buffer(800 * 480 * 4)
            self.fn("glReadPixels", None, I, I, I, I, I, I, P)(0, 0, 800, 480, 0x1908, 0x1401, dst)
            pixels = dst.raw
            if op == 6:
                return 1, pixels
            require(not data and a[0] in (1, 4))
            # Reuse only an exact match in the same context and format.
            current = (a[0], pixels)
            if self.previous == current:
                self.repeats += 1
                return 2, b""
            self.previous = current
            return 1, window_pixels(pixels, a[0])
        if op in (7, 8, 9):
            name = ("glGetIntegerv", "glGetFloatv", "glGetBooleanv")[op - 7]
            out = c.create_string_buffer(4096)
            self.fn(name, None, I, P)(a[0], out)
            if a[0] == 0x86a3:
                count = self.integer(0x86a2)
            elif a[0] == 0x8df8:
                count = self.integer(0x8df9)
            elif a[0] == 0x87ff:
                count = self.integer(0x87fe)
            elif a[0] in (0x0ba2, 0x0c10, 0x0c22, 0x0c23, 0x8005):
                count = 4
            else:
                count = 2 if a[0] in (0x0b70, 0x0d3a, 0x846d, 0x846e) else 1
            require(0 <= count <= 1024)
            return 0, out.raw[:count * (1 if op == 9 else 4)]
        if 10 <= op <= 16:
            return self.objects(op, a, data)
        if 20 <= op <= 34:
            return self.program(op, a, data)
        if 40 <= op <= 42:
            self.geometry(op, a, data)
            return 0, b""
        if op == 43:
            require(a[0] in (ARRAY, ELEMENT))
            self.buffer(a[0], a[1])
            return 0, b""
        if op == 44:
            require(a[0] < 16)
            self.fn("glEnableVertexAttribArray" if a[1] else "glDisableVertexAttribArray", None, I)(a[0])
            return 0, b""
        if 100 <= op < 100 + len(SCALARS):
            name, sig = SCALARS[op - 100]
            formats = tuple(F if t == "f" else I for t in sig)
            values = struct.unpack("<" + sig, struct.pack("<10I", *a)[:4 * len(sig)])
            self.fn("gl" + name, None, *formats)(*values)
            return 0, b""
        raise ValueError("unsupported graphics command")


def main():
    gpu = Renderer()
    try:
        while True:
            op, n, *args = HEADER.unpack(read(HEADER.size))
            if n > (BATCH_LIMIT if op == 50 else LIMIT):
                raise ValueError("oversize graphics transfer")
            result, output = gpu.execute(op, args, read(n))
            gpu.requests += 1
            gpu.commands += int(op != 50)
            gpu.returned += len(output)
            send(struct.pack("<II", result & 0xffffffff, len(output)))
            send(output)
    except (EOFError, BrokenPipeError, ConnectionResetError):
        # QEMU can reach its wall-clock limit in the middle of a transfer.
        pass
    finally:
        log("complete commands", gpu.commands, "draws", gpu.draws, "swaps", gpu.frames,
            "requests", gpu.requests, "returned", gpu.returned, "repeats", gpu.repeats)
        gpu.close()


if __name__ == "__main__":
    main()
