"""Synthetic checks only. No emulator, guest code, card or private inputs."""
import io
import json
from pathlib import Path
from types import SimpleNamespace
import struct
import sys
import tempfile
import unittest
import zlib
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gen4_vm
import gen4_compare_panels as panels
from gen4lab.vm import board, host, media, mesa, panel


class BoardTests(unittest.TestCase):
    def test_serial_pipe_keeps_partial_tail_and_refuses_overwrite(self):
        payload = b"\x00log\xff" * 30001
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "serial"
            with host.log_pipe(path) as target:
                # A pipe can accept a partial write.
                remaining = memoryview(payload)
                while remaining:
                    remaining = remaining[target.write(remaining):]
            self.assertEqual(path.read_bytes(), payload)
            with self.assertRaises(FileExistsError), host.log_pipe(path):
                self.fail("overwrote a capture")

    def test_panel_rejects_partial_frames_and_preserves_rgb_order(self):
        with self.assertRaises(ValueError):
            panel.png(bytes(panel.SIZE - 1))
        pixels = struct.pack("<HHH", 0xf800, 0x07e0, 0x001f)
        frame = pixels + bytes(panel.SIZE - 2 * len(pixels)) + pixels[::-1]
        image = panel.png(frame)
        self.assertEqual(struct.unpack_from(">II", image, 16), (800, 480))
        data = zlib.decompress(image[image.index(b"IDAT") + 4:])
        self.assertEqual(len(data), 480 * (800 * 3 + 1))
        self.assertEqual(data[:10], b"\x00\xff\x00\x00\x00\xff\x00\x00\x00\xff")
        rgb = panel.ppm(frame).split(b"\n", 3)[3]
        self.assertEqual(data, b"".join(b"\0" + rgb[i:i+2400] for i in range(0, len(rgb), 2400)))

    def test_screen_reserves_ram_and_uses_the_panel_geometry(self):
        dts = "/dts-v1/;\n/ { memory@40000000 {}; psci {}; };"
        screen = board.screen(dts)
        self.assertIn("/memreserve/ 0x7f800000 0x00800000;", screen)
        self.assertIn("stride = <1600>", screen)
        self.assertIn("height = <480>", screen)
        with self.assertRaises(ValueError):
            board.screen(screen)

    def test_board_only_changes_external_device_path(self):
        rest = "dev_mount udisk /mnt/udisk auto /example"
        config = "dev_mount extsd /mnt/extsd auto /old\n" + rest
        self.assertEqual(board.storage(config).decode(),
                         "dev_mount extsd /mnt/extsd auto " + board.VIRTUAL_SD + "\n" + rest + "\n")
        for bad in (rest, config + "\n" + config, config.replace("auto", "1")):
            with self.assertRaises(ValueError):
                board.storage(bad)

    def test_archive_has_no_replacement_system_file(self):
        driver = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        for config in (None, "dev_mount extsd /mnt/extsd auto /test"):
            sink = driver[:16] + b"\x02\0\x28\0"
            raw = board.additions(driver, sink, sink, sink, sink, config)
            files = {}
            cursor = 0
            while cursor < len(raw):
                self.assertEqual(raw[cursor:cursor + 6], b"070701")
                data_size = int(raw[cursor + 54:cursor + 62], 16)
                name_size = int(raw[cursor + 94:cursor + 102], 16)
                cursor += 110
                name = raw[cursor:cursor + name_size - 1].decode()
                cursor = (cursor + name_size + 3) & ~3
                self.assertNotIn(name, files)
                files[name] = raw[cursor:cursor + data_size]
                cursor = (cursor + data_size + 3) & ~3
            self.assertEqual(cursor, len(raw))
            self.assertEqual(name, "TRAILER!!!")
            self.assertFalse(any(n.startswith(("system/", "init.rc", "/")) for n in files))
            self.assertEqual(files["labhw/gralloc.virt.so"], driver)
            self.assertEqual(files["labcan"], sink)
            self.assertEqual(files["labspi"], sink)
            for service in (b"service submicomd /system/bin/submicomd",
                            b"service sxm65hd /system/bin/sxm65hd", b"service labspi /labspi"):
                self.assertIn(service, files["init.virt.rc"])
            self.assertEqual(files["labalarm"], sink)
            self.assertIn(b"service labalarm /labalarm\n    disabled\n    user system", files["init.virt.rc"])
            self.assertIn(b"service micomd /system/bin/micomd /dev/hvc0", files["init.virt.rc"])
            self.assertEqual("labvolume.sh" in files, bool(config))
            self.assertEqual(b"labvold.fstab" in files["init.virt.rc"], bool(config))

    def test_rejects_wrong_boot_images_and_invalid_members(self):
        for data in (b"", b"ANDROID!" + bytes(3000)):
            with self.assertRaises(ValueError):
                board.stock_ramdisk(data)
        with self.assertRaises(ValueError):
            board.additions(b"", b"", b"", b"", b"")
        for name in ("../init", "/etc/foo", "lab/../init"):
            with self.assertRaises(ValueError):
                board.entry(name, b"", 1)

    def test_guest_has_no_host_drive_or_network(self):
        args = list(map(str, host.command(Path("run"), None)))
        self.assertIn("--unshare-all", args)
        self.assertIn("--clearenv", args)
        self.assertNotIn("--bind", args)
        self.assertEqual(args[args.index("-nic") + 1], "none")
        self.assertEqual(args[args.index("-monitor") + 1], "none")
        self.assertIn("readonly=on", args[args.index("-drive") + 1])
        self.assertNotIn("/card.img", args)
        self.assertIn("null,id=micom", args)
        with self.assertRaises(ValueError):
            host.command(Path("run"), None, edited=True)
        with self.assertRaises(ValueError):
            host.command(Path("run"), Path(__file__))


class GraphicsTests(unittest.TestCase):
    def test_batch_order_bounds_and_synchronous_calls(self):
        def packet(op, body=b""):
            return mesa.HEADER.pack(op, len(body), *range(10)) + body

        data = packet(40, b"odd") + packet(44) + packet(41)
        self.assertEqual([(op, payload) for op, _, payload in mesa.unpack_batch(data)],
                         [(40, b"odd"), (44, b""), (41, b"")])
        for bad in (b"", data[:-1], packet(40, b"data")[:-1], packet(50, data),
                    packet(51), packet(52), packet(5), packet(9999), packet(40, bytes(mesa.BATCH_LIMIT))):
            with self.assertRaises(ValueError):
                list(mesa.unpack_batch(bad))
        for op, (name, _) in enumerate(mesa.SCALARS, 100):
            self.assertEqual(op in mesa.BATCHABLE, name not in ("Flush", "Finish"))

    def test_window_format_matches_the_guest_truncation_and_row_order(self):
        row = bytes(c for v in range(800) for c in (v % 256, (v * 5) % 256, (v * 7) % 256, 127))
        rgba = row + bytes(479 * 800 * 4)
        self.assertEqual(mesa.window_pixels(rgba, 1), bytes(479 * 800 * 4) + row)
        expected = b"".join(struct.pack("<H", ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))
                            for r, g, b, _ in struct.iter_unpack("4B", row))
        self.assertEqual(mesa.window_pixels(rgba, 4), bytes(479 * 800 * 2) + expected)
        for data, fmt in ((rgba[:-1], 4), (rgba, 3)):
            with self.assertRaises(ValueError):
                mesa.window_pixels(data, fmt)

    def test_same_frames_can_rule_out_three_control_palettes(self):
        stock = b"\xff" * panel.SIZE
        edited = b"\x00\xf8" + stock[2:]
        groups = [{"theme": name, "edits": [{"id": 1, "channel": 0, "before": "#ffffff",
                   "after": "#ff0000" if name == "SMARTBROWN" else "#000000"}]}
                  for name in panels.skins.THEMES]
        check = lambda items: panels.check_themes(stock, edited, {"themes": items}, (0, 0, 5, 1))
        self.assertEqual(check(groups), {"SIMPLEWHITE": 0, "SIMPLENIGHT": 0, "SIMPLEBROWN": 0, "SMARTBROWN": 1})
        for bad in (groups[:-1], groups + groups):
            with self.assertRaises(ValueError):
                check(bad)

    def test_only_count_same_position_color_changes_once_inside_crop(self):
        edits = [{"id": 1, "channel": 0, "before": "#ffffff", "after": "#ff0000"},
                 {"id": 2, "channel": 1, "before": "#fefefe", "after": "#fe0000"}]
        stock = b"\xff" * panel.SIZE
        edited = struct.pack("<HHH", 0xf800, 0xf800, 0x001f) + stock[6:]
        result = panels.compare(stock, edited, edits, (1, 0, 4, 1))
        self.assertEqual((result["pixels"], result["changed"], result["matched"]), (3, 2, 1))
        self.assertEqual(result["transitions"], [
            {"from565": "ffff", "to565": "f800", "count": 1, "destinationInStock": 0}])
        for box in ((-1, 0, 4, 1), (4, 0, 4, 1), (0, 0, 801, 480)):
            with self.assertRaises(ValueError):
                panels.compare(stock, edited, edits, box)
        with self.assertRaises(ValueError):
            panels.compare(stock[:-1], edited, edits, (0, 0, 4, 1))

    def test_capture_index_is_one_based_and_must_be_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "example.rgb565"
            raw.write_bytes(bytes(panel.SIZE) + b"x" * panel.SIZE + b"short")
            self.assertEqual(panels.frame(raw, 2), b"x" * panel.SIZE)
            for i in (0, 3, 4):
                with self.assertRaises(ValueError):
                    panels.frame(raw, i)

    def test_home_comparison_excludes_time_media_and_street_banner(self):
        stock = bytes(panel.SIZE)
        edited = bytearray(stock)
        for x, y in ((380, 33), (480, 210), (132, 412), (200, 201)):
            struct.pack_into("<H", edited, 2*(y*panel.WIDTH+x), 0xffff)
        edits = [dict(id=1, channel=0, before="#000000", after="#ffffff")]
        result = panels.compare(stock, edited, edits, panels.HOME_BOX)
        self.assertEqual((result["pixels"], result["changed"], result["matched"]), (131140, 1, 1))
        self.assertTrue(panels.plate(stock, edited, result, "SIMPLEWHITE")["home"])

    def test_viewer_embeds_only_local_captures_and_counts(self):
        raw = bytes(panel.SIZE)
        metrics = {"box": [80, 75, 800, 410], "matched": 5, "changed": 8, "pixels": 241200}
        page = panels.viewer(raw, raw, metrics, "SIMPLEWHITE")
        self.assertEqual(page.count("data:image/png;base64,"), 2)
        self.assertIn("241,200", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("{{", page)
        self.assertNotIn("https://", page)
        self.assertNotIn("http://", page)
        with self.assertRaises(ValueError):
            panels.viewer(raw, raw, metrics, "<script>")

    def test_drive_viewer_uses_known_stages_and_home_bounds(self):
        metrics = {"box": panels.HOME_BOX, "matched": 0, "changed": 0, "pixels": 131140}
        with patch.object(panel, "png", return_value=b"image"):
            rows = [panels.plate(b"", b"", metrics, "SIMPLENIGHT" if key == "lamps" else "SIMPLEWHITE", key)
                    for _, key in panels.vehicle.CAPTURES]
            self.assertEqual([row["label"] for row in rows],
                             ["Start", "East", "Stop", "Turn", "South", "Park", "Night", "Day"])
            self.assertEqual(panels.gallery(rows).count("data:image/png;base64,"), 16)
            with self.assertRaises(ValueError):
                panels.plate(b"", b"", metrics, "SIMPLEWHITE", "<script>")
            with self.assertRaises(ValueError):
                panels.plate(b"", b"", dict(metrics, box=[1, 2, 3, 4]), "SIMPLEWHITE", "east")

    def test_texture_sizes_and_transfer_guards(self):
        self.assertEqual(mesa.pixel_size(3, 2, 0x1907, 0x1401, 4), 21)
        self.assertEqual(mesa.pixel_size(7, 3, 0x1907, 0x8363, 1), 42)
        with self.assertRaises(ValueError):
            mesa.pixel_size(4096, 4096, 0x1908, 0x1401, 4)
        with self.assertRaises(ValueError):
            mesa.pixel_size(1, 1, 0x1908, 0x1401, 3)
        gpu = object.__new__(mesa.Renderer)
        gpu.ctx = 1
        with self.assertRaises(ValueError):
            gpu.execute(15, [0, 0, 0, 0, 4, 4, 0x1908, 0x1401, 4, 0], b"123")
        with self.assertRaises(ValueError):
            gpu.execute(42, [4, 3, 0x1403, 0, 0], b"123")

    def test_late_snapshot_keeps_first_frame_and_ignores_partial_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "run.log"
            raw = log.with_suffix(".rgb565")
            raw.write_bytes(bytes(panel.SIZE) + b"\xff" * panel.SIZE + b"tail")
            self.assertTrue(panel.save(log))
            self.assertNotEqual(log.with_suffix(".png").read_bytes(), log.with_suffix(".late.png").read_bytes())
            self.assertFalse(log.with_suffix(".final.png").exists())

    def test_opt_in_driver_and_isolated_worker(self):
        so = b"\x7fELF\x01\x01" + bytes(10) + b"\x03\0\x28\0"
        exe = so[:16] + b"\x02\0\x28\0"
        default = board.additions(so, exe, exe, exe, exe)
        self.assertNotIn(b"/labegl", default)
        self.assertIn(b"setprop debug.egl.hw 0", default)
        graphics = board.additions(so, exe, exe, exe, exe, gpu=so)
        self.assertIn(b"setprop debug.egl.hw 1", graphics)
        self.assertIn(b"labegl/libGLES_lab.so", graphics)
        self.assertIn(b"/stockegl/libGLES_android.so", graphics)
        self.assertIn(b"0 0 android\n0 1 lab\n", graphics)
        with self.assertRaises(ValueError):
            board.additions(so, exe, exe, exe, exe, gpu=exe)
        args = list(map(str, host.command(Path("run"), None, gpu_fd=8)))
        self.assertIn("socket,id=gpu,fd=8", args)
        self.assertFalse(any("listen=" in arg or "host=" in arg for arg in args))
        worker = list(map(str, host.mesa_command()))
        self.assertIn("--unshare-all", worker)
        self.assertIn("--clearenv", worker)
        self.assertIn("LIBGL_ALWAYS_SOFTWARE", worker)
        self.assertNotIn("--bind", worker)
        self.assertNotIn("/dev/dri", worker)
        self.assertFalse(any("system.img" in arg or "card.img" in arg for arg in worker))

    def test_fixed_scalar_table_and_unknown_commands(self):
        wrappers = list(mesa.scalar_wrappers())
        self.assertEqual(len(mesa.SCALARS), len(set(name for name, _ in mesa.SCALARS)))
        self.assertEqual(mesa.HEADER.size, 48)
        for n, (name, signature) in enumerate(mesa.SCALARS):
            self.assertLessEqual(len(signature), 10)
            self.assertLessEqual(set(signature), set("if"))
            self.assertIn("gl" + name + "(", wrappers[n])
            self.assertIn(f"(Call){{{n + 100},", wrappers[n])
        gpu = object.__new__(mesa.Renderer)
        gpu.ctx = 1
        with self.assertRaises(ValueError):
            gpu.execute(9999, [0]*10, b"")


class MediaTests(unittest.TestCase):
    def test_windows_full_readback_and_runner_cross_check(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / "test.ver"
            manifest.write_bytes(b"release")
            pack = SimpleNamespace(manifest=manifest, entries={"MAP": (3, zlib.crc32(b"abc"))})
            stop = manifest.with_name("stop")
            stream = io.BytesIO()
            with (patch.object(media, "VirtualCard") as factory,
                  patch.object(media, "card_stamp", return_value=[media.SIZE, 12]),
                  patch.object(media.time, "time", return_value=600.0)):
                card = factory.return_value
                card.files.return_value = [("test.ver", 1, 7), ("map", 2, 3)]
                card.read.return_value = b"release"
                card.extents.side_effect = lambda first, size: [(first, size)]
                card.blocks.side_effect = [[b"release"], [b"abc"]]
                media.send_readback(pack, stream, stop)
                self.assertEqual(card.blocks.call_count, 2)
                data = stream.getvalue()
                values = []
                with patch.object(media.time, "time", return_value=588.5):
                    offset, elapsed = media.receive_readback(pack, io.BytesIO(data), stop, values.append)
                self.assertEqual(offset, 11.5)
                self.assertGreaterEqual(elapsed, 0)
                self.assertEqual(values, [70, 99, 100])
                message = json.loads(data.splitlines()[-1])
                invalid = [data[:-1], data + b"x", b"99\n", data.replace(b"99\n", b"70\n")]
                for wrong in (dict(files={}), dict(card=[media.SIZE, 13]), dict(epoch=12.0),
                              dict(files=dict(message["files"], map=[3, 0])),
                              dict(files=dict(message["files"], extra=[0, 0]))):
                    invalid.append(b"99\n" + json.dumps(dict(message, **wrong)).encode() + b"\n")
                for sample in invalid:
                    values = []
                    with self.assertRaises(ValueError):
                        media.receive_readback(pack, io.BytesIO(sample), stop, values.append)
                    self.assertNotIn(100, values)
                card.read.return_value = b"changed"
                with self.assertRaisesRegex(ValueError, "manifest changed"):
                    media.receive_readback(pack, io.BytesIO(data), stop, values.append)
                stop.touch()
                with self.assertRaises(InterruptedError):
                    media.receive_readback(pack, io.BytesIO(data), stop, values.append)

    def test_progress_cannot_reach_completion_on_a_bad_card(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / "test.ver"
            manifest.write_bytes(b"release")
            pack = SimpleNamespace(manifest=manifest, entries={"map": (3, zlib.crc32(b"abc"))})
            for body in (b"abc", b"xyz"):
                with patch.object(media, "VirtualCard") as factory:
                    card = factory.return_value
                    card.files.return_value = [("test.ver", 1, 7), ("map", 2, 3)]
                    card.read.return_value = b"release"
                    card.blocks.side_effect = [[b"release"], [body]]
                    values = []
                    if body == b"abc":
                        media.verify(pack, progress=values.append)
                        self.assertEqual(values, [70, 99, 100])
                    else:
                        with self.assertRaisesRegex(ValueError, "read-back mismatch"):
                            media.verify(pack, progress=values.append)
                        self.assertEqual(values, [70, 99])

    def test_prefetched_blocks_keep_fragment_order_and_support_cancellation(self):
        card = object.__new__(media.VirtualCard)
        card.csize, card.data_off = 2, 0
        card.chain = lambda _: iter(range(21, 1, -1))
        source = bytes(range(40))
        with tempfile.TemporaryFile() as card.f, media.ThreadPoolExecutor(3) as pool:
            def read_at(fd, size, offset):
                self.assertEqual(fd, card.f.fileno())
                return source[offset:offset + size]

            with patch.object(media.os, "pread", read_at, create=True):
                result = list(card.blocks(21, 39, pool))
                self.assertEqual(result, [source[i:i+2] for i in range(38, 0, -2)] + [source[:1]])
                with self.assertRaises(InterruptedError):
                    list(card.blocks(21, 39, pool, Path.cwd()))

    def test_mbr_is_for_a_single_32gb_virtual_file(self):
        mbr = media.mbr()
        self.assertEqual(len(mbr), 512)
        first, count = struct.unpack_from("<II", mbr, 454)
        self.assertEqual(first, 2048)
        self.assertEqual((first + count) * 512, 32_000_000_000)
        self.assertEqual(mbr[510:], b"\x55\xaa")

    def test_read_back_contiguous_and_fragmented_clusters(self):
        card = object.__new__(media.VirtualCard)
        card.table = struct.pack("<6I", 0, 0, 3, 5, 0, 0xfffffff)
        card.clusters, card.csize, card.data_off = 4, 2, 0
        card._read = lambda p, n: b"abcd--ef"[p:p+n]
        self.assertEqual(list(card.blocks(2, 5)), [b"abcd", b"e"])
        for wrong in (4, 7):
            with self.assertRaises(ValueError):
                list(card.blocks(2, wrong))
        card.table = struct.pack("<6I", 0, 0, 3, 2, 8, 0)
        for start in (2, 4, 5):
            with self.assertRaises(ValueError):
                list(card.chain(start))

    def test_builder_refuses_existing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "stock.img"
            path.write_bytes(b"existing")
            with patch.object(media, "CARD", path), self.assertRaises(FileExistsError):
                media.build(None)
            self.assertEqual(path.read_bytes(), b"existing")


class ObservationTests(unittest.TestCase):
    def test_alarm_and_phone_evidence_are_independent(self):
        raw = (b"LAB_ALARM_DEVICE\nLAB_ALARM_OPEN\nLAB_ALARM_SET\n"
               b"Broadcasting: Intent { act=android.intent.action.PHONE_START\n")
        result = gen4_vm.observations(raw)
        self.assertTrue(result["alarmDevice"] and result["alarmOpened"] and result["alarmSet"])
        self.assertFalse(result["alarmFired"] or result["minuteTicks"])
        self.assertTrue(result["phoneStartRequested"])
        self.assertFalse(result["phonePublished"] or result["phoneIdle"])
        raw += (b"LAB_ALARM_FIRED\nPhoneInterfaceManager publish: com.android.phone.PhoneInterfaceManager\n"
                b"BT PHONE STATE - IDLE\nBLUELINK PHONE STATE - IDLE\n"
                b"PowerOffService\0BroadcastReceiver action: android.intent.action.TIME_TICK\n")
        result = gen4_vm.observations(raw)
        self.assertTrue(result["alarmFired"] and result["minuteTicks"] == 1)
        self.assertTrue(result["phonePublished"] and result["bluetoothPhoneIdle"] and result["phoneIdle"])

    def test_phone_state_and_alarm_warnings_are_distinct_from_carplay_volume(self):
        raw = (b"MZ_VLS_SERVICE\x00java.lang.NullPointerException\n at VLSService.phoneStateCheck_Start()\n"
               b"AlarmManager\x00Failed to open alarm driver. Falling back to a handler.")
        result = gen4_vm.observations(raw)
        self.assertTrue(result["phoneStateException"] and result["alarmDriverFallback"])
        self.assertFalse(result["audioVolumeException"])

    def test_live_gate_and_controller_stages_are_independent(self):
        raw = b"LAB_TTY_HELLO\nFUNC : CPU_BOOT_MODE(0x3)\nLAB_DESKTOP_ON\nLAB_BOOT_TIMEOUT"
        result = gen4_vm.observations(raw)
        self.assertTrue(result["ttyGreeting"] and result["desktopPowered"] and result["bootWaitExpired"])
        self.assertEqual(result["bootModeRequests"], 1)
        self.assertFalse(result["supplyReceived"] or result["bootReady"] or result["launcherRequested"])

    def test_replies_do_not_prove_consumption_or_hide_errors(self):
        raw = b"LAB_DESKTOP_REPLY\n" + 4 * b"LAB_VOLUME_REPLY\n"
        result = gen4_vm.observations(raw)
        self.assertTrue(result["desktopReplied"])
        self.assertFalse(result["lastPowerReceived"])
        self.assertEqual(result["volumeReplies"], 4)
        self.assertEqual(result["volumeLevelsReceived"], [])
        result = gen4_vm.observations(raw + b"FUNC : MICOM_LAST_PWR_ON(0x15)\n"
                                      b"handleCarPlayRingVolume = 10\nmCarPlayNaviVolume = 10\n"
                                      b"IMicomAudioService$Stub$Proxy.getCarPlayRingVolume(")
        self.assertTrue(result["lastPowerReceived"])
        self.assertEqual(result["volumeLevelsReceived"], ["Navi", "Ring"])
        self.assertTrue(result["audioVolumeException"])

    def test_report_startup_timeouts_even_after_success(self):
        raw = (b"Timeout of broadcast\nTimeout of broadcast\nTimeout executing service\n"
               b"Launch timeout has expired\nActivity idle timeout\nActivity pause timeout\n"
               b"ANR in app\nBoot=1\nLabEGL posted first frame")
        result = gen4_vm.observations(raw)
        self.assertTrue(result["framePosted"] and result["appNotResponding"])
        self.assertEqual(result["broadcastTimeouts"], 2)
        for key in ("serviceTimeouts", "launchTimeouts", "idleTimeouts", "pauseTimeouts"):
            self.assertEqual(result[key], 1)

    def test_audio_retry_never_turns_a_failed_start_into_a_clean_one(self):
        failures = (b"IMicomAudioService$Stub$Proxy.getCarPlayRingVolume(\n"
                    b"mCarPlayRingVolume = 10\n"
                    b"IMicomAudioService$Stub$Proxy.getCarPlayTTSVolume(\n")
        retry = b"mCarPlayTelephonyVolume = 10\nhandleCarPlayTTSVolume = 10\nmCarPlayNaviVolume = 10\n"
        result = gen4_vm.observations(failures + retry)
        self.assertEqual(result["volumeExceptions"], ["Ring", "TTS"])
        self.assertEqual(result["levelsAfterLastException"], ["Telephony", "TTS", "Navi"])
        result = gen4_vm.observations(failures + retry + b"handleCarPlayRingVolume = 10\n")
        self.assertEqual(result["levelsAfterLastException"], ["Telephony", "TTS", "Navi", "Ring"])
        self.assertTrue(result["audioVolumeException"])

    def test_transmitting_a_boot_reply_is_not_controller_readiness(self):
        raw = (b"MicomD socket create: 19 (type:RW)\nLAB_CAN_CLIENT\nLAB_TTY_CONNECTED\n"
               b"SystemService FUNC : CPU_BOOT_MODE(0x3)\nLAB_COLD_REPLY\n")
        result = gen4_vm.observations(raw)
        for key in ("micomSocket", "canClientConnected", "ttyConnected", "bootModeRequested", "bootModeReplied"):
            self.assertTrue(result[key])
        self.assertFalse(result["bootModeReceived"] or result["micomInitialized"])
        result = gen4_vm.observations(raw + b"SystemService FUNC : MICOM_BOOT_MODE(0x13)\n")
        self.assertTrue(result["bootModeReceived"])
        self.assertFalse(result["micomInitialized"])

    def test_manager_readiness_is_separate_from_a_controller_connection(self):
        log = (b"Dipo service is now ready.\nLAB_RESUMED\nModeManagerService System Ready\n"
               b"MicomService Packet Runner Thread started\nBoot=1\nMicomService connection setup error")
        observed = gen4_vm.observations(log)
        for field in ("dipoReady", "powerResumed", "modeManagerReady", "micomThreadStarted", "bootCompleted"):
            self.assertTrue(observed[field])
        self.assertFalse(observed["micomInitialized"])
        self.assertFalse(observed["displayModeException"])
        self.assertTrue(gen4_vm.observations(log + b"\nMicomService Micom initialized")["micomInitialized"])

    def test_probe_and_preboot_do_not_count_as_loader(self):
        raw = (b"ActivityManager Start proc com.mnsoft.navi for broadcast\nLAB_MEDIA_READ\n"
               + gen4_vm.resources.NAV.encode() + b"\nLAB_MEDIA_END\nLAB_LAUNCH\n"
               b"Trying to load lib /data/data/com.mnsoft.navi/BIN/libredEngine3D.so")
        observed = gen4_vm.observations(raw)
        self.assertTrue(observed["shellReadVersion"] and observed["navigationProcess"])
        self.assertFalse(observed["activityCreated"] or observed["g45VersionCompared"])
        self.assertEqual(observed["librariesAdded"], [])

    def test_crashes_and_loads_can_coexist(self):
        raw = (b"Added shared lib /data/data/com.mnsoft.navi/BIN/libredEngine3D.so\n"
               b"FATAL EXCEPTION IN SYSTEM PROCESS: MicomService\n"
               b"pid: 20, tid: 22  >>> com.mnsoft.navi <<<\nLAB_DONE")
        observed = gen4_vm.observations(raw)
        self.assertEqual(observed["librariesAdded"], ["libredEngine3D"])
        self.assertTrue(observed["micomCrash"] and observed["navigationCrash"])

    def test_os_restart_is_detected_without_native_crash_marker(self):
        raw = (b"ActivityManager Process com.mnsoft.navi (pid 79) has died.\n"
               b"LabEGL posted first frame\nLAB_LATE\nLAB_REOPEN\n")
        result = gen4_vm.observations(raw)
        self.assertTrue(result["navigationExited"] and result["framePosted"] and result["lateProbeFinished"])
        self.assertTrue(result["launcherRetried"])
        self.assertFalse(result["navigationCrash"] or result["finalProbeFinished"])

    def test_sector_overlap_and_positive_control(self):
        def event(device, sector, length):
            return f"virtio_blk_handle_read vdev {device} req 0x1 sector {sector} nsectors {length}\n"
        spans = {"theme": (5120, bytes(513), b"")}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.reads"
            def count(trace):
                path.write_text(trace, encoding="ascii")
                return gen4_vm.read_counts(path, spans, 1024)["overlaps"]
            self.assertIsNone(count(""))
            sides = event("A", 10, 1) + event("B", 9, 1) + event("B", 12, 1)
            self.assertIsNone(count(sides))
            valid = sides + event("B", 2, 1)
            self.assertEqual(count(valid), {"theme": 0})
            self.assertEqual(count(valid + event("B", 9, 2) + event("B", 11, 1)), {"theme": 2})
            self.assertIsNone(count(valid + event("A", 2, 1)))
            self.assertIsNone(count(valid + "virtio_blk_handle_read truncated"))

    def test_shared_control_sector_requires_independent_disk_size_evidence(self):
        def event(device, sector, length=1):
            return f"virtio_blk_handle_read vdev {device} req x sector {sector} nsectors {length}\n"

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.reads"
            def read(trace):
                path.write_text(trace, encoding="ascii")
                return gen4_vm.read_counts(path, {"theme": (5120, bytes(512), b"")}, 1024)

            limit = gen4_vm.compatibility.IMAGE_SIZE // 512
            both = event("A", 2) + event("B", 2) + event("B", 10)
            self.assertIsNone(read(both + event("A", limit - 1))["overlaps"])
            result = read(both + event("B", limit))
            self.assertEqual(result["overlaps"], {"theme": 1})
            self.assertEqual(result["devicesReadingControl"], 2)
            self.assertTrue(result["pastSystemDisk"])
            self.assertEqual(read(both + event("A", limit))["overlaps"], {"theme": 0})
            for invalid in (both + event("A", limit) + event("B", limit),
                            event("A", 2) + event("B", limit),
                            both + event("A", media.SIZE // 512),
                            both + event("A", limit, 0)):
                self.assertIsNone(read(invalid)["overlaps"])

    def test_prefetch_can_touch_a_skin_but_miss_all_of_its_edits(self):
        trace = (b"virtio_blk_handle_read vdev A req x sector 2 nsectors 2\n"
                 b"virtio_blk_handle_read vdev B req x sector 10 nsectors 1\n")
        header = b"virtio_blk_handle_read vdev B req x sector 12 nsectors 1\n"
        change = b"virtio_blk_handle_read vdev B req x sector 13 nsectors 1\n"
        spans = {"day": (12*512, bytes(521), bytes(520) + b"X")}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe.reads"
            path.write_bytes(trace + header + header)
            result = gen4_vm.read_counts(path, spans, 10*512)
            self.assertEqual(result["overlaps"]["day"], 2)
            self.assertEqual(result["coverage"]["day"], {
                "fileBytes": 521, "bytesRead": 512, "editedBytes": 1, "editedBytesRead": 0})
            path.write_bytes(trace + header + change + change)
            result = gen4_vm.read_counts(path, spans, 10*512)
            self.assertEqual(result["coverage"]["day"]["bytesRead"], 521)
            self.assertEqual(result["coverage"]["day"]["editedBytesRead"], 1)

    def test_sector_counts_do_not_double_count_and_order_is_preserved(self):
        control = b"virtio_blk_handle_read vdev A req x sector 2 nsectors 2\n"
        payload = b"virtio_blk_handle_read vdev A req y sector 3 nsectors 10\n"
        other = b"virtio_blk_handle_read vdev B req z sector 30 nsectors 1\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace"
            path.write_bytes(control + payload + other)
            first = gen4_vm.read_counts(path, {}, 1024)
            self.assertEqual(first["distinctSectors"], 11)
            self.assertEqual(first["highestSector"], 12)
            path.write_bytes(other + payload + control)
            second = gen4_vm.read_counts(path, {}, 1024)
            self.assertNotEqual(first["requestOrderSha256"], second["requestOrderSha256"])
