"""Measure what the E543 system renderer actually loads in emulated ARM RAM."""
import struct
import zipfile

from firmware import skn_dump, verify_update
from gen4lab import arm_style as arm, compatibility, resources
from gen4lab.features import read_groups, resolve
from gen4lab.scene import ROAD_CODES
from gen4lab.skins import SKIN_DIR, Skin, digest, experiment, read_recipe


# Matched byte-for-byte against the file from a separate ext4 extraction.
SYSTEM_RENDERER = (248328192, 1572528)
LIBRARY = "libredEngine3D.so"
DIRECTORY = "/mnt/extsd/" + SKIN_DIR + "/"
IMAGE_PATH = DIRECTORY + resources.IMAGE


def renderer_bytes(pack):
    name = "update/system/update.zip"
    error = verify_update.check_file(pack.files[name], *pack.entries[name])
    if error:
        raise ValueError(f"{name}: {error}")
    app, props = compatibility.system_files(pack.files[name])
    compatibility.check_target(props, pack.read("update/update.ini"), pack.read("update/version.ini"),
                               pack.read("update/version.000"))
    compatibility.check_loader(app)
    offset, size = SYSTEM_RENDERER
    with zipfile.ZipFile(pack.files[name]) as package, package.open("system.img") as image:
        image.seek(offset)
        data = image.read(size)
    if len(data) != size or not data.startswith(b"\x7fELF\x01\x01") or LIBRARY.encode() not in data:
        raise ValueError("unrecognized E543 renderer")
    return data


def inspect_tables(vm, skin):
    """Check both the native key-to-object links and every populated style payload."""
    count = vm.word(arm.OBJECT + 0xA7C, 2)
    total = vm.word(arm.OBJECT + 0xA7E, 2)
    if (count, total) != (skin.key_count, len(skin.styles)):
        raise ValueError(f"native counts disagree: {count} keys, {total} styles")
    table = vm.word(arm.OBJECT + 0xA80)
    objects = vm.word(arm.OBJECT + 0xA84)
    heap = vm.get(arm.HEAP, vm.heap - arm.HEAP)

    def block(ptr, size):
        pos = ptr - arm.HEAP
        if vm.allocations.get(ptr) != size or pos < 0 or pos + size > len(heap):
            raise ValueError("unexpected native table allocation")
        return heap[pos:pos + size]

    keys = block(table, count * 20)
    entries = struct.unpack(f"<{total}I", block(objects, total * 4))
    if len(set(entries)) != total:
        raise ValueError("aliased style objects")
    loaded = []
    for style, ptr in zip(skin.styles, entries):
        size = vm.allocations.get(ptr)
        if size not in (24, 28, 32):
            raise ValueError(f"unexpected style object size {size}")
        obj = block(ptr, size)
        kind, body = struct.unpack_from("<II", obj, 12)
        size = skn_dump.STYLE_SIZE[style.kind]
        raw = block(body, size)
        if kind != style.kind or raw != skin.data[style.offset:style.offset + size]:
            raise ValueError(f"native style {len(loaded)} differs from the input")
        loaded.append(raw)

    expected = sorted(skn_dump.parse(skin.data)[2], key=lambda row: int.from_bytes(row[2][:4], "little"))
    for i, (_, _, body, ids) in enumerate(expected):
        key = keys[20 * i:20 * (i + 1)]
        refs = int.from_bytes(key[4:8], "little")
        pointers = struct.unpack(f"<{len(ids)}I", block(refs, 4 * len(ids)))
        if (key[:4] != body[:4] or key[12:14] != body[4:6] or key[14:16] != body[20:22]
                or pointers != tuple(entries[index] for index in ids)):
            raise ValueError(f"native key {i} differs from input")
    return entries, loaded


def road_queries(vm, skin, entries):
    """Supply draw levels in place of the vehicle's display controller."""
    groups = read_groups(skin)
    vm.put(arm.OBJECT + 0xA94, struct.pack("<H", 18))
    vm.put(arm.OBJECT + 0xA90, struct.pack("<I", arm.OPTIONS + 0x1058))
    results = []
    for level in range(1, 18):
        vm.put(arm.OPTIONS + 0x1058, struct.pack("<H", level))
        for code in ROAD_CODES:
            variant = resolve(groups[2, code], level)
            if not variant.low <= level <= variant.high:
                continue
            query = (code << 16) | (2 << 8)
            key = vm.call(arm.LOOKUP, arm.OBJECT, query | 1)
            ident = variant.ids[0]
            if not key or vm.word(key) != (query | variant.number):
                raise ValueError(f"unexpected key for road {code} at level {level}")
            obj = vm.call(arm.FIRST_STYLE, key)
            if obj != entries[ident]:
                raise ValueError(f"unexpected style for road {code} at level {level}")
            data = vm.word(obj + 16)
            pen, shadow = ("#" + vm.get(data + delta, 3).hex().upper() for delta in (4, 16))
            results.append(dict(code=code, level=level, id=ident, pen=pen, shadow=shadow))
    return results


def run_case(program, skin, texture, *, missing=False):
    """Recreate fresh guest memory and expose only the two data files being tested."""
    path = DIRECTORY + skin.name
    files = {IMAGE_PATH: texture}
    if not missing:
        files[path] = skin.data
    with arm.StyleMachine(program, path, files) as vm:
        vm.call(arm.INIT_RESOURCE, arm.RESOURCE)
        vm.call(arm.INIT_TEXTURE, arm.RESOURCE)
        vm.call(arm.CTOR, arm.OBJECT)
        vm.call(arm.INIT, arm.OBJECT, arm.RESOURCE)
        header = vm.call(arm.CHECK, arm.OBJECT, arm.PATH, 0)
        if missing:
            direct = vm.call(arm.LOAD, arm.OBJECT, arm.PATH)
            if header or direct or vm.word(arm.OBJECT + 0xA7C, 2) or vm.opened != [path, path]:
                raise ValueError("failed missing-file control")
            return dict(header=header, reader=direct, opened=vm.opened)
        if header != 1 or vm.positions != {path: 0x260} or vm.handles:
            raise ValueError("native header check failed")
        outer = vm.call(arm.LOAD_THEME, arm.OBJECT, arm.PATH)
        flag = vm.word(arm.OBJECT + 0xA76, 1)
        if flag != 1 or outer != 1 or vm.positions.get(path) != len(skin.data):
            raise ValueError("native theme reader did not consume the complete skin")
        texture_obj = vm.word(arm.RESOURCE + 0x10)
        count = vm.word(texture_obj + 0x34)
        pointer = vm.word(texture_obj + 0x30)
        end = 16 + 64 * count
        if (vm.opened != [path, path, IMAGE_PATH] or vm.positions.get(IMAGE_PATH) != end
                or not count or count != int.from_bytes(texture[:4], "little")
                or vm.get(pointer, count * 64) != texture[16:end]):
            raise ValueError("native texture directory differs from stock")
        entries, loaded = inspect_tables(vm, skin)
        queries = road_queries(vm, skin, entries)
        return dict(header=header, wrapper=outer, reader=flag, opened=vm.opened,
                    bytesRead=vm.positions, keys=skin.key_count, styles=len(loaded),
                    textureEntries=count, queryCount=len(queries), queries=queries,
                    inputSha256=skin.sha, loadedStyleSha256=digest(b"".join(loaded))), loaded


def compare(skin, before, after, record):
    first, old = before
    second, new = after
    if len(old) != len(new) or len(old) != len(skin.styles):
        raise ValueError("different loaded style counts")
    changed = []
    for style, x, y in zip(skin.styles, old, new):
        if len(x) != len(y):
            raise ValueError("loaded style changed length")
        changed.extend(style.offset + i for i, (a, b) in enumerate(zip(x, y)) if a != b)
    if sorted(changed) != sorted(record["changedBytes"]):
        raise ValueError("native changes differ from the experiment receipt")
    def key(row):
        return row["code"], row["level"], row["id"]
    if list(map(key, first["queries"])) != list(map(key, second["queries"])):
        raise ValueError("different native road selections")
    changed_queries = sum(a != b for a, b in zip(first["queries"], second["queries"]))
    return dict(stock=first, edited=second, changedBytes=len(changed), changedQueries=changed_queries)


def run(pack, root, recipe_path, ghidra):
    import pyghidra
    import jpype

    stock = pack.skins()
    recipe = read_recipe(recipe_path)
    path, records = experiment(root, stock, recipe, check=True)
    texture = pack.read(f"{SKIN_DIR}/{resources.IMAGE}")
    nav = pack.read("BIN/G45/Navi_Version_New.txt").decode("ascii").strip()
    resources.inspect(nav, texture, stock)
    system = renderer_bytes(pack)
    print(f"Emulating {LIBRARY} from E543 system.img with {nav} data. G45 code is not running.", flush=True)
    pyghidra.start(install_dir=ghidra)
    from ghidra.app.util.bin import ByteArrayProvider

    raw = jpype.JArray(jpype.JByte)(system)
    provider = ByteArrayProvider(LIBRARY, raw)
    loader = pyghidra.program_loader().source(provider).name(LIBRARY)
    report = dict(software=compatibility.VERSION, renderer="system/lib/" + LIBRARY,
                  rendererSha256=digest(system), navigationData=nav, g45Executed=False,
                  experiment=path.name, themes={})
    with loader.load() as result:
        program = result.getPrimaryDomainObject()
        report["missing"] = run_case(program, next(iter(stock.values())), texture, missing=True)
        print("Missing skin rejected by both native checks.", flush=True)
        for row in records:
            original = next(s for s in stock.values() if s.name == row["file"])
            edited = Skin(original.theme, (path / original.name).read_bytes())
            if edited.sha != row["result"]:
                raise ValueError("experiment changed during verification")
            before = run_case(program, original, texture)
            after = run_case(program, edited, texture)
            trial = compare(original, before, after, row)
            report["themes"][original.theme] = trial
            print(f"{original.theme}: {before[0]['styles']} styles, {before[0]['textureEntries']} textures,"
                  f" {trial['changedBytes']} changed bytes, {trial['changedQueries']}/{before[0]['queryCount']}"
                  " road lookups changed.", flush=True)
    return report
