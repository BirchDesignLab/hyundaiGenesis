"""Trace the two E543 display callbacks without running Android or native code.

This deliberately small evaluator follows integer branches in the navigation
listener. It models the four configuration fields it needs, ignores logging,
and records a queued message instead of calling any platform services.
"""
import re

from firmware.dexdump import Dex, OPS


# Use the disassembler's mnemonics for integer/object results and log setup.
RESULT_OPS = {OPS[code][0] for code in (0x0a, 0x0c)}
LOG_SETUP = {OPS[code][0] for code in (0x1a, 0x22)}


def methods(lines, wanted):
    selected = {}
    active = None
    for text in lines:
        if text.startswith("  METHOD "):
            active = None
            for name in wanted:
                owner, method = name.split(".")
                if f"/{owner};->{method}(" in text:
                    if name in selected:
                        raise ValueError(f"ambiguous method {name}")
                    active = name
                    selected[active] = []
        elif active and re.match(r"^ +[0-9a-f]{4,}: ", text):
            selected[active].append(text.strip())
    if any(not selected.get(n) for n in wanted):
        raise ValueError("incomplete E543 method selection")
    return selected


def trace(body, *, auto, cached, loading, dim=None, light=None, tts=False):
    """Follow one listener event. cached is the last illumination mode (1 or 2)."""
    if (dim is None) == (light is None):
        raise ValueError("expected one display event")
    program = {}
    for line in body:
        addr, op = line.split(": ", 1)
        if int(addr, 16) in program:
            raise ValueError("duplicate display instruction")
        program[int(addr, 16)] = op.partition(" ")[::2]
    if 0 not in program:
        raise ValueError("missing callback entry")
    following = dict(zip(program, list(program)[1:]))
    # The listener argument is the last register of each E543 callback.
    regs = {"v5": dim} if dim is not None else {"v6": int(light)}
    result = message = None
    pc = 0
    for _ in range(128):
        op, args = program[pc]
        if op == "return-void":
            return bool(auto), cached, message
        nxt = following.get(pc)
        fields = args.split(", ")
        if op in ("const/4", "const/16"):
            regs[fields[0]] = int(fields[1])
        elif op == "move":
            regs[fields[0]] = regs[fields[1]]
        elif op in RESULT_OPS:
            regs[args] = result
        elif op == "packed-switch":
            tag, table = program[int(fields[1], 16)]
            values = [int(v) for v in re.findall(r"-?\d+", table)]
            if tag != "packed-switch-data" or not values:
                raise ValueError("invalid display-mode switch")
            index = regs[fields[0]] - values[0]
            if 0 <= index < len(values) - 1:
                nxt = pc + values[index + 1]
        elif op in ("if-eqz", "if-nez", "if-ne"):
            other = regs[fields[1]] if op == "if-ne" else 0
            if (regs[fields[0]] == other) == (op == "if-eqz"):
                nxt = int(fields[-1], 16)
        elif op.startswith("goto"):
            nxt = int(args, 16)
        elif op.startswith("invoke-"):
            params = args[1:args.index("}")].split(", ")
            method = args.split("->")[-1].partition("(")[0]
            result = None
            if method == "getNaviIlluminateNightMode":
                result = cached
            elif method == "setNaviIlluminateNightMode":
                cached = regs[params[0]]
            elif method == "isAutoSensor_State":
                result = int(auto)
            elif method == "setAutoSensor_State":
                auto = bool(regs[params[0]])
            elif method == "isLoading_State":
                result = int(loading)
            elif method == "getTTSServiceHandler":
                result = int(tts)
            elif method == "MessageQueueVROffer":
                if message is not None:
                    raise ValueError("unexpected extra display event")
                message = (regs[params[0]], regs[params[1]])
            elif method not in {"<init>", "append", "toString", "printLOG", "removeMessages", "sendEmptyMessage"}:
                raise ValueError(f"unrecognised display call {method}")
        elif op not in LOG_SETUP:
            raise ValueError(f"unrecognised display instruction {op}")
        if nxt not in program:
            raise ValueError("invalid branch in display callback")
        pc = nxt
    raise ValueError("display callback did not terminate")


def require_sites(code, checks):
    """Check named sites in this extraction. Offsets are method-relative code units."""
    for method, sites in checks.items():
        body = dict(line.split(": ", 1) for line in code[method])
        if not all(text in body.get(addr, "") for addr, text in sites.items()):
            raise ValueError(f"unexpected E543 code in {method}")


def verify_signal(framework):
    sites = {
        "SystemService.onEventInternal": {"026a": "onCarInfo"},
        "SystemService.onCarInfo": {"00cf": "setIllumination", "011c": "onIlluminateStatus"},
        "SystemService.setIllumination": {"0001": "if-eqz", "0003": ", 2", "0008": ", 1"},
        "VideoSetupServiceBase.addListener": {"0039": "onDimChanged", "004e": "onIlluminateStatusChanged",
                                              "0055": "onRheostatStatusChanged"},
        "VideoSetupServiceBase.onIlluminateStatus": {"001a": "onIlluminateStatusChanged"},
    }
    require_sites(methods(Dex(framework.read_bytes()).dump(), sites), sites)


def verify_navigation(system):
    dim = "NaviVideoSetupListener.onDimChanged"
    light = "NaviVideoSetupListener.onIlluminateStatusChanged"
    gl = "NaviGLThread."
    dispatch = gl + "proceedVREvent"
    initial = gl + "doFirstInitProcess"
    second = gl + "doSecodeInitProcess"
    cluster = gl + "checkDayNightState"
    sites = {
        "NaviConfig.<clinit>": {"0002": "v2, 1", "0048": "isNaviIlluminateNightMode"},
        dispatch: {"00be": ", 112", "00c0": "if-ne", "00c2": ", 112", "00c4": "getmParam1",
                   "00cc": "nativePostMessage", "00d3": ", 2", "00d4": "00df",
                   "00d6": ", 1", "00df": ", 0", "00d7": "setIsCurrentDayNight"},
        initial: {"0320": "isAutoSensor_State", "0324": "if-eqz", "0326": "getNaviIlluminateNightMode",
                  "032d": "mIsIlluminateBuffer", "032f": ", 112", "0339": "MessageQueueVROffer"},
        second: {"00d5": "isAutoSensor_State", "00d9": "if-eqz", "00db": "mIsIlluminateBuffer",
                 "00dd": "getNaviIlluminateNightMode", "00e1": "if-eq",
                 "00e3": ", 112", "00e9": "MessageQueueVROffer"},
        cluster: {"0022": "getIsCurrentDayNight", "0026": "responseNaviDayNightStatus"},
    }
    code = methods(Dex((system / "app/HKMC_Navi.odex").read_bytes()).dump(), [dim, light, *sites])
    require_sites(code, sites)
    verify_signal(system / "framework/com.windriver.odex")

    cases = 0
    modes = {}
    for loading in (False, True):
        for tts in (False, True):
            for stored in (1, 2):
                for mode in (0, 1, 2):
                    state, old, event = trace(code[dim], auto=mode != 0, cached=stored,
                                              loading=loading, dim=mode, tts=tts)
                    target = mode or stored
                    expected = None if not mode and loading else (112, target)
                    if state != (mode == 0) or old != stored or event != expected:
                        raise ValueError("display setting behaviour changed")
                    cases += 1
                    if event and not loading:
                        modes.setdefault(mode, {})[stored] = event[1]
                    for signal in (False, True):
                        after, cached, new = trace(code[light], auto=state, cached=old,
                                                   loading=loading, light=signal, tts=tts)
                        expected = (112, 1 + signal) if state and not loading else None
                        if after != state or cached != 1 + signal or new != expected:
                            raise ValueError("illumination behaviour changed")
                        cases += 1
    return {"message": 112, "modes": modes, "cases": cases}
