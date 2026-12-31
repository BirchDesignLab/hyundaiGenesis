"""Decode the 7200 key space. Rendering evidence comes from the E543 system copy.

Every feature is identified by (type, unsigned feature code). Style IDs, slots,
level variants and the renderer's incoming road classes are separate things.
"""
from collections import defaultdict
from dataclasses import dataclass
import struct

from firmware import skn_dump


TYPES = {
    0: "Buildings", 1: "Base map", 2: "Roads", 3: "Road facilities",
    4: "Symbols", 5: "Traffic", 6: "Street map", 7: "Text",
    9: "Guidance", 12: "Water",
}


@dataclass(frozen=True)
class Variant:
    number: int
    low: int
    high: int
    ids: tuple


def read_groups(skin):
    families = defaultdict(list)
    for kind, _, body, ids in skn_dump.parse(skin.data)[2]:
        number, tag, code, count = struct.unpack_from("<BBHH", body)
        low, high = body[20:22]
        if tag != kind or kind not in TYPES or not number or count != len(ids) or not ids or low > high:
            raise ValueError(f"invalid 7200 feature key {kind}/{code:04X}")
        families[kind, code].append(Variant(number, low, high, ids))
    for key, variants in families.items():
        variants.sort(key=lambda v: v.number)
        last = -1
        for expected, variant in enumerate(variants, 1):
            if variant.number != expected:
                raise ValueError(f"missing or duplicate variant for {key}")
        for variant in sorted(variants, key=lambda v: v.low):
            if variant.low <= last:
                raise ValueError(f"overlapping draw levels for {key}")
            last = variant.high
    return dict(families)


def resolve(variants, level):
    """Model the E543 lookup for a complete family. Visibility is decided elsewhere."""
    return next((v for v in variants if v.low <= level <= v.high), variants[0])


def road_class(incoming):
    """North American DetermineRoadClass on the E543 background-road path."""
    if incoming in (4, 5, 6):
        return 5
    return 8 if incoming == 7 else incoming


def feature_id(kind, code):
    return f"{kind}/{code:04X}"


def describe(kind, code):
    """One entry per family. An E543 lookup can apply to only some slots."""
    key = kind, code
    if key in SITES:
        label, source, note = SITES[key]
        return label, "E543 lookup", source, note
    if kind == 2:
        if code in range(9):
            inputs = [str(i) for i in range(9) if road_class(i) == code]
            note = ("Incoming classes " + ", ".join(inputs) + " select this key." if len(inputs) > 1 else
                    "Incoming class " + inputs[0] + " retains this key." if inputs else
                    f"Incoming class {code} uses key {road_class(code):04X} on this path. Other uses remain possible.")
            return (f"Road class {code}", "E543 lookup", "DetermineRoadClass → CM3DBgRoad::Add",
                    note + " Real-world road category unknown.")
        return ("Road " + f"{code:04X}", "Type only", "CM3DBgRoad",
                "Special-purpose key. Excluded from the road preset.")
    if kind == 1 and 0x17 <= code <= 0x1e:
        return ("Road input", "E543 lookup", "CRedController_NA::IsRoad",
                f"Block code 0x{code:04X} yields road class {code-0x17} in the classifier. "
                "The road path can use a type 2 style instead of this base-map field.")
    if kind == 0 and 0x2000 <= code <= 0x2004:
        return "Default building", "E543 lookup", "CM3DPatBld::SetDefaultStyle", "Individual surfaces unresolved."
    if kind == 4 and 0xA000 <= code <= 0xA00F:
        return "Junction symbol", "E543 lookup", "SetJCTTheme", "This symbol is separate from the WebP scenes."
    if kind == 5 and 0 <= code <= 5:
        label = ("Traffic group 0", "Gray traffic", "Red traffic", "Amber traffic", "Green traffic", "White traffic")[code]
        source = "CM3DBgTMC::ResetTexture"
        if 1 <= code <= 4:
            source += " · CM3DBgTraffic::SetTexture"
        return (label, "E543 lookup", source,
                "TMC requests groups 0–5. The regular traffic path requests 1–4. "
                "Colors refer to Simple White. Traffic conditions and thresholds are unresolved.")
    if kind == 9 and 0x10 <= code <= 0x13:
        option = (1, 0, 3, 2)[code-0x10]
        return (f"Route option {option}", "E543 lookup", "CRouteStatus::GetRouteStyleKey",
                "Forward segments use slots 0 or 1 depending on a flag. Other slots need separate evidence.")
    if kind == 9 and 0x15 <= code <= 0x18:
        return "Route segment", "E543 lookup", "CRouteStatus::SetRouteStyle", "Segment state unresolved."
    if kind == 7 and code in (2, 4, 5, *range(7, 19), 901, 999, 1000, 0x835, *range(0x899, 0x89e), 0x961):
        return ("Name style", "E543 lookup", "CRedController_NA::GetNameStyleKey",
                "The North American label classifier can return this code. The place category is unresolved.")
    if kind == 1 and code in (0x6110, 0x6120, 0x6130, 0x6210, 0x6220, 0x6221, 0x6310, 0x6360):
        return ("Blue area candidate", "Palette", "G45 preview comparison",
                "These base-map keys share blue tones. A separate type 12 path draws water.")
    if kind == 1 and code in (0x7120, 0x7130, 0x7210):
        return ("Green area candidate", "Palette", "G45 preview comparison",
                "These keys share the same green across all three daytime palettes. Land use is unresolved.")
    return TYPES[kind], "Type only", "", "The renderer identifies a style family. Its individual role remains open."


SITES = {
    (0, 0x2110): ("Building fallback", "CM3DPatBld::SetPatBldkey", "Used if the requested building key is missing."),
    (0, 0x2111): ("Roof background", "CM3DPatBld::SetRoofBgData", "Roof background for patterned buildings."),
    (1, 0x0999): ("Clear color", "PreDraw → GetClearColor", "The North American controller returns this blue key to clear the scene."),
    (1, 0x1410): ("Alternate base", "CM3DPaneLayer::DrawBaseMap", "Explicit alternate background branch."),
    (1, 0x1411): ("Map background", "DrawBaseMap → GetBlockBGcode", "North American background lookup. Six draw-level variants."),
    (1, 0x0010): ("Empty parcel", "GetEmptyParcelStyle", "One of two empty-parcel choices, alongside 1411."),
    (4, 1): ("Sky", "CM3DBgSky::ResetStyle", "Sky resource group."),
    (4, 3): ("Fog", "CM3DBgFog::ResetStyle", "Fog resource group."),
    (4, 0x0B): ("Road symbol A", "CM3DRoadSymbol::Add", "One of two road symbol lookups."),
    (4, 0x0C): ("Road symbol B", "CM3DRoadSymbol::Add", "One of two road symbol lookups."),
    (4, 0x12): ("Subway entrance", "CM3DSubwayGate::SetTexture", "Entrance texture."),
    (4, 0x100): ("Start marker", "CM3DPaneLayer::DrawStartSymbol", "Start-of-route symbol."),
    (4, 0x101): ("Waypoint A", "CM3DPaneLayer::SetWaypointSymbol", "One of two waypoint groups."),
    (4, 0x102): ("Destination marker", "CM3DPaneLayer::DrawGoalSymbol", "End-of-route symbol."),
    (4, 0x104): ("Waypoint B", "CM3DPaneLayer::SetWaypointSymbol", "One of two waypoint groups."),
    (7, 1): ("Default label", "CNameData::GetDefaultFontStyle", "Default text style for names."),
    (7, 0x2000): ("Symbol text A", "CExtSymbol::SetSymbolText", "Text associated with an external symbol."),
    (7, 0x2001): ("Symbol text B", "CExtSymbol::SetSymbolText", "Text associated with an external symbol."),
    (7, 0x2100): ("Road names", "CM3DBgRoadNameMgr::GetFontStyle", "The standard and split road-name managers request this key."),
    (9, 0x14): ("Passed route", "CRouteStatus::GetColorByType", "Slot 0 supplies the normal passed-segment colors. Another condition selects 0102."),
    (9, 0x19): ("Route arrow", "CRouteArrow::MakeSetting", "Guidance arrow settings."),
    (9, 0x102): ("Route alternate", "CRouteStatus::SetRouteStyle", "Alternative to the normal passed-segment style under a separate flag."),
    (12, 0x6110): ("Water surface", "CM3DBgWater::Draw_Class", "The water draw path reads this style's color when a texture is unavailable."),
    (12, 0x6120): ("Water resource", "CM3DBgWater::Add", "Second water lookup. Its exact use is unresolved."),
}


def catalog(groups):
    result = {}
    for (kind, code), variants in groups.items():
        result[feature_id(kind, code)] = [[v.number, v.low, v.high, list(v.ids)] for v in variants]
    return result


def dictionary(groups):
    return {feature_id(*key): describe(*key) for key in sorted(groups)}
