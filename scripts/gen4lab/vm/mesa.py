"""Separate, networkless Mesa process for the optional virtual graphics device."""
import ctypes as c
import os
import struct
import sys


I, P, F = c.c_int, c.c_void_p, c.c_float
HEADER = struct.Struct("<12I")
LIMIT = 16 * 1024 * 1024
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
    ("BindBuffer", "ii"), ("BindFramebuffer", "ii"), ("BindRenderbuffer", "ii"),
    ("RenderbufferStorage", "iiii"), ("FramebufferRenderbuffer", "iiii"),
    ("FramebufferTexture2D", "iiiii"), ("EnableVertexAttribArray", "i"),
    ("DisableVertexAttribArray", "i"), ("DepthRangef", "ff"),
    ("BlendEquationSeparate", "ii"), ("SampleCoverage", "fi"),
    ("VertexAttrib4f", "iffff"), ("CopyTexSubImage2D", "iiiiiiii"),
)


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

    def execute(self, op, a, data):
        if op == 1:
            return self.start(*a[:4]), b""
        if op == 2:
            self.close()
            return 1, b""
        if not self.ctx:
            raise ValueError("missing ES context")
        if op == 3:
            self.fn("glFinish", None)()
            self.frames += 1
            if self.frames <= 3 or self.frames % 100 == 0:
                log("frame", self.frames)
            return 1, b""
        if op == 4:
            label = self.fn("glGetString", c.c_char_p, I)(a[0]) or b""
            return 1, label[:8191] + b"\0"
        if op == 5:
            return self.fn("glGetError", I)(), b""
        if op == 6:
            # A single, fixed-size read from our own offscreen color buffer.
            dst = c.create_string_buffer(800 * 480 * 4)
            self.fn("glReadPixels", None, I, I, I, I, I, I, P)(0, 0, 800, 480, 0x1908, 0x1401, dst)
            return 1, dst.raw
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
            if n > LIMIT:
                raise ValueError("oversize graphics transfer")
            result, output = gpu.execute(op, args, read(n))
            send(struct.pack("<II", result & 0xffffffff, len(output)))
            send(output)
    except EOFError:
        pass
    finally:
        gpu.close()


if __name__ == "__main__":
    main()
