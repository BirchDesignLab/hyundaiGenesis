"""Optional Linux integration check. Uses local Mesa and Bubblewrap, no Android files."""
import os
from pathlib import Path
import socket
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gen4lab.vm import host, mesa


class SoftwareGraphics(unittest.TestCase):
    def test_indexed_triangle(self):
        # The same format, dimensions and MSAA settings as configuration 12.
        with (tempfile.TemporaryDirectory(dir=host.LAB) as tmp,
              host.graphics(Path(tmp) / "test.log", True) as fd,
              socket.fromfd(fd, socket.AF_UNIX, socket.SOCK_STREAM) as peer,
              peer.makefile("rb") as stream):
            peer.settimeout(25)

            def packet(op, *args, data=b""):
                header = mesa.HEADER.pack(op, len(data), *args, *([0] * (10 - len(args))))
                return header + data

            def call(op, *args, data=b""):
                peer.sendall(packet(op, *args, data=data))
                result, size = struct.unpack("<II", stream.read(8))
                self.assertLessEqual(size, mesa.LIMIT)
                if not size:
                    return result
                body = stream.read(size)
                self.assertEqual(len(body), size)
                return body

            def scalar(name, *args):
                op = next(i for i, pair in enumerate(mesa.SCALARS, 100) if pair[0] == name)
                return call(op, *args)

            self.assertEqual(call(1, 0, 24, 0, 4), 1)
            program = call(21)
            for kind, source in (
                (0x8b31, b"attribute vec2 pos;void main(){gl_Position=vec4(pos,0.,1.);}"),
                (0x8b30, b"void main(){gl_FragColor=vec4(0.,1.,0.,1.);}"),
            ):
                shader = call(20, kind)
                call(22, shader, data=source)
                scalar("CompileShader", shader)
                self.assertEqual(call(23, shader, 0x8b81), 1)
                scalar("AttachShader", program, shader)
            call(27, program, 0, data=b"pos")
            scalar("LinkProgram", program)
            self.assertEqual(call(24, program, 0x8b82), 1)
            scalar("UseProgram", program)
            scalar("ClearColor", 0, 0, 0, 0x3f800000)
            scalar("Clear", 0x4000)
            draw = (packet(40, 0, 2, 0x1406, 0, 0, 0, 0, data=struct.pack("<6f", -1, -1, 1, -1, 0, 1))
                    + packet(44, 0, 1)
                    + packet(42, 4, 3, 0x1403, 0, 0, data=struct.pack("<3H", 0, 1, 2)))
            self.assertEqual(call(50, data=draw), 1)
            call(3)
            pixels = call(6)
            self.assertEqual(len(pixels), 800 * 480 * 4)
            self.assertEqual(call(5), 0)
            # Fully covered interior pixels, allowing for antialiased edges.
            green = bytes((0, 255, 0, 255))
            self.assertTrue(190000 < pixels.count(green) < 193000)
            center = 4 * (240*800 + 400)
            self.assertEqual(pixels[center:center + 4], green)
            self.assertEqual(call(52, 400, 240, 1, 1, 0x1908, 0x1401, 4), green)
            self.assertEqual(call(5), 0)
            self.assertEqual(pixels[-4:], bytes((0, 0, 0, 255)))
            self.assertEqual(call(51, 4), mesa.window_pixels(pixels, 4))
            self.assertEqual(call(51, 4), 2)
            self.assertEqual(call(51, 1), mesa.window_pixels(pixels, 1))
            self.assertEqual(call(51, 1), 2)
            scalar("Clear", 0x4000)
            self.assertEqual(call(51, 4), bytes(800 * 480 * 2))
            call(2)


if __name__ == "__main__":
    if sys.platform != "linux" or os.geteuid() == 0:
        raise SystemExit("Run as an ordinary Linux user with the local VM tools.")
    unittest.main()
