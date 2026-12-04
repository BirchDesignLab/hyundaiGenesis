#!/usr/bin/env python3
"""Summarise text manifest dumps (output of axml_dump.py) into one block per app.

  python -I scripts/firmware/manifest_summary.py DUMP_DIR [--tsv]

DUMP_DIR holds <Name>.txt files, one axml_dump.py output each. Prints, per app:
package, sharedUserId, process, persistent, uses-library, permissions it defines,
and every component with its intent-filter actions/categories, provider
authorities and permission. Reads text only. Output quotes vendor names, so
keep it in private/.
"""
import os
import re
import sys

TAG = re.compile(r"^( *)<([\w.-]+) ?(.*)>$")
ATTR = re.compile(r"([\w:]+)=(\S*)")
COMP = ("activity", "activity-alias", "service", "receiver", "provider")


def parse(path):
    app = {"comps": [], "libs": [], "perm_def": [], "attrs": {}, "app_attrs": {}}
    cur = None
    filt = None
    for line in open(path, encoding="utf-8", errors="replace"):
        m = TAG.match(line.rstrip("\n"))
        if not m:
            continue
        ind, tag, rest = len(m.group(1)) // 2, m.group(2), m.group(3)
        a = dict(ATTR.findall(rest))
        if tag == "manifest":
            app["attrs"] = a
        elif tag == "application":
            app["app_attrs"] = a
        elif tag == "uses-library":
            app["libs"].append(a.get("name", "?") + ("" if a.get("required", "true") == "true" else "(opt)"))
        elif tag == "permission":
            app["perm_def"].append(a.get("name", "?") + "/" + a.get("protectionLevel", "0"))
        elif tag in COMP:
            cur = {"tag": tag, "a": a, "filters": []}
            app["comps"].append(cur)
            filt = None
        elif tag == "intent-filter" and cur is not None:
            filt = {"action": [], "category": [], "data": [], "priority": a.get("priority")}
            cur["filters"].append(filt)
        elif tag in ("action", "category") and filt is not None:
            filt[tag].append(a.get("name", "?"))
        elif tag == "data" and filt is not None:
            filt["data"].append(",".join("%s=%s" % kv for kv in a.items()))
    return app


def main():
    d = sys.argv[1]
    for f in sorted(os.listdir(d)):
        if not f.endswith(".txt"):
            continue
        app = parse(os.path.join(d, f))
        m, ap = app["attrs"], app["app_attrs"]
        pkg = m.get("package", "?")
        print("== %s  pkg=%s  uid=%s  proc=%s  persistent=%s  appclass=%s" % (
            f[:-4], pkg, m.get("sharedUserId", "-"), ap.get("process", m.get("process", "-")),
            ap.get("persistent", "false"), ap.get("name", "-")))
        if app["libs"]:
            print("   libs:", " ".join(app["libs"]))
        if app["perm_def"]:
            print("   defines:", " ".join(app["perm_def"]))
        for c in app["comps"]:
            a = c["a"]
            extra = []
            for k in ("process", "exported", "permission", "authorities", "enabled", "launchMode", "targetActivity"):
                if k in a:
                    extra.append("%s=%s" % (k, a[k]))
            print("   %-8s %s %s" % (c["tag"][:8], a.get("name", "?"), " ".join(extra)))
            for fl in c["filters"]:
                s = "A:" + ",".join(fl["action"])
                if fl["category"]:
                    s += " C:" + ",".join(x.replace("android.intent.category.", "") for x in fl["category"])
                if fl["data"]:
                    s += " D:" + ";".join(fl["data"])
                if fl["priority"]:
                    s += " prio=" + fl["priority"]
                print("            " + s)


if __name__ == "__main__":
    main()
