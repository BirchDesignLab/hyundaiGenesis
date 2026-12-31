"""Typed RGB edits to isolated Gen4 data files. No updater or media writer."""
import base64
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile

from firmware import skn_dump


FORMAT = "gen4-rgb/1"
THEMES = ("SIMPLEWHITE", "SIMPLENIGHT", "SIMPLEBROWN", "SMARTBROWN")
SKIN_DIR = "Data/Nation/NA/Res/SKIN"


def digest(data):
    return sha256(data).hexdigest()


def filename(theme):
    if theme not in THEMES:
        raise ValueError("unsupported theme")
    return f"VIT_NA_STD4_THEME_{theme}_7200.skn"


@dataclass(frozen=True)
class Style:
    kind: int
    index: int
    offset: int
    key_at: int
    slot: int
    count: int

    def field(self, channel):
        offsets = skn_dump.RGBA_OFFSETS.get(self.kind, ())
        if type(channel) is not int or not 0 <= channel < len(offsets):
            raise ValueError("invalid colour slot")
        return self.offset + offsets[channel]


class Skin:
    def __init__(self, theme, data):
        self.name = filename(theme)
        self.theme = theme
        self.data = data
        self.sha = digest(data)
        _, counts, keys, tables, _ = skn_dump.parse(data)
        if data[8:10] != b"\x01\x0e":
            raise ValueError("unsupported skin version")
        self.styles = [None] * sum(counts)
        self.key_count = len(keys)
        seen = set()
        for kind, at, body, ids in keys:
            if (kind, body) in seen:
                raise ValueError("ambiguous key body")
            seen.add((kind, body))
            first = sum(counts[:kind])
            for slot, ident in enumerate(ids):
                if self.styles[ident] is not None:
                    raise ValueError("shared style reference outside the 7200 profile")
                start, stride, _ = tables[kind]
                index = ident - first
                self.styles[ident] = Style(kind, index, start + index * stride, at, slot, len(ids))
        if not self.styles or None in self.styles:
            raise ValueError("missing style references")

    def identity(self, style):
        """Match by full key body, type, reference count and slot, never by row."""
        p = style.key_at + 2
        return style.kind, self.data[p:p + 28], style.count, style.slot

    def web(self, identities):
        rows = []
        for s in self.styles:
            match = identities.setdefault(self.identity(s), len(identities))
            rows.append([s.kind, s.index, s.offset, s.key_at, s.slot, match])
        return {"name": self.theme, "file": self.name, "sha256": self.sha, "keys": self.key_count,
                "bytes": base64.b64encode(self.data).decode("ascii"), "rows": rows}


def require_fields(item, expected):
    if not isinstance(item, dict) or item.keys() != set(expected.split()):
        raise ValueError(f"expected exactly these fields: {expected}")


def read_recipe(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("repeated JSON property")
        return obj
    if path.stat().st_size > 2_000_000:
        raise ValueError("recipe exceeds 2 MB")
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def rgb(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError("expected a six-digit RGB colour")
    return bytes.fromhex(value[1:])


def compile_theme(source, group):
    """Resolve destinations from the pristine file and audit all changed bytes."""
    if group["sha256"] != source.sha:
        raise ValueError(f"{source.theme} source hash differs")
    edits = group["edits"]
    if not isinstance(edits, list) or not edits:
        raise ValueError("expected a non-empty edit list")
    buf = bytearray(source.data)
    fields = {}
    for edit in edits:
        require_fields(edit, "id channel before after")
        ident = edit["id"]
        if type(ident) is not int or not 0 <= ident < len(source.styles):
            raise ValueError("invalid global style ID")
        style = source.styles[ident]
        at = style.field(edit["channel"])
        if at in fields:
            raise ValueError("duplicate RGB destination")
        before, after = rgb(edit["before"]), rgb(edit["after"])
        if source.data[at:at + 3] != before or before == after:
            raise ValueError(f"stale or empty change at 0x{at:x}")
        fields[at] = before
        buf[at:at + 3] = after

    output = bytes(buf)
    reparsed = Skin(source.theme, output)
    if reparsed.styles != source.styles or len(source.data) != len(output):
        raise ValueError("layout changed")
    changed = [i for i, (a, b) in enumerate(zip(source.data, output)) if a != b]
    for at, original in fields.items():
        buf[at:at + 3] = original
    if bytes(buf) != source.data:
        raise ValueError("changes outside the RGB fields")
    return output, {"file": source.name, "original": source.sha, "result": reparsed.sha,
                    "size": len(output), "rgbOffsets": sorted(fields), "changedBytes": changed,
                    "restored": digest(buf)}


def compile_recipe(skins, recipe):
    require_fields(recipe, "format themes")
    groups = recipe["themes"]
    if recipe["format"] != FORMAT or not isinstance(groups, list) or not groups:
        raise ValueError("unsupported or empty recipe")
    outputs, records = {}, []
    for group in groups:
        require_fields(group, "theme sha256 edits")
        name = group["theme"]
        if name not in THEMES or name not in skins or filename(name) in outputs:
            raise ValueError("unknown or repeated theme")
        data, record = compile_theme(skins[name], group)
        outputs[record["file"]] = data
        records.append(record)
    return outputs, records


def encode(obj):
    return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode("utf-8")


def experiment(root, skins, recipe, *, check=False):
    """Create one immutable experiment or independently rebuild and compare it."""
    files, records = compile_recipe(skins, recipe)
    files["recipe.json"] = encode(recipe)
    files["receipt.json"] = encode({"format": FORMAT, "files": records})
    dest = Path(root) / "experiments" / digest(files["recipe.json"])[:16]
    if not check and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.parent.resolve().parent != Path(root).resolve():
            raise ValueError("experiments directory must be inside the studio folder")
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            staged = Path(temp) / "bundle"
            staged.mkdir()
            for name, content in files.items():
                part = staged / name
                with part.open("xb") as out:
                    out.write(content)
                if part.read_bytes() != content:
                    raise OSError(f"read-back failed for {name}")
            if staged.resolve().parent.parent != dest.parent.resolve() or dest.exists():
                raise ValueError("experiment destination changed")
            staged.rename(dest)
    if not dest.is_dir() or {p.name for p in dest.iterdir()} != files.keys():
        raise ValueError(f"absent or incomplete experiment: {dest}")
    for name, content in files.items():
        if (dest / name).read_bytes() != content:
            raise ValueError(f"experiment differs from the rebuilt {name}")
    return dest, records
