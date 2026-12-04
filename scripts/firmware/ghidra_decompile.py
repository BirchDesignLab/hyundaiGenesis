#!/usr/bin/env python3
"""Decompile ELF files or raw images with Ghidra (PyGhidra), headless. Static analysis only: nothing is run.

Writes, per input file, into --out:
  <name>.c    decompiled C for every function
  <name>.asm  disassembly listing per function, with references
  <name>.sym  imports, exports, defined strings

Needs Ghidra and a JDK on disk, and PyGhidra installed from Ghidra's bundled wheels:
  python -m venv <venv>
  <venv>/Scripts/python -m pip install --no-index \
      --find-links <ghidra>/Ghidra/Features/PyGhidra/pypkg/dist pyghidra

Run (inputs and outputs live under private/, never in the public tree):
  JAVA_HOME=<jdk> <venv>/Scripts/python -I scripts/firmware/ghidra_decompile.py \
      --ghidra <ghidra> --project private/firmware/work/ghidra/proj \
      --out private/firmware/work/ghidra  FILE [FILE...]

Raw image (no ELF header): give the processor and the vector table, e.g.
      --language V850:LE:32:default --vectors 0:800:10 image.bin
"""
import argparse
import os
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ghidra", required=True, help="Ghidra install dir")
    ap.add_argument("--project", required=True, help="dir for the Ghidra project")
    ap.add_argument("--out", required=True, help="dir for output text")
    ap.add_argument("--timeout", type=int, default=120, help="seconds per function")
    ap.add_argument("--language", help="force a language id, e.g. ARM:LE:32:v7")
    ap.add_argument("--func", action="append", default=[],
                    help="force a function at ADDR (hex); append :thumb or :arm. "
                         "For code only reached through a pointer, e.g. main()")
    ap.add_argument("--vectors", help="START:END:STEP (hex): seed disassembly at every slot in "
                                      "a vector table that is not 0xFF fill. For raw images")
    ap.add_argument("--base", help="hex load address for a raw image (sets the image base)")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()

    import pyghidra
    pyghidra.start(install_dir=Path(a.ghidra))
    say("ghidra started")

    from java.io import File
    from ghidra.app.decompiler import DecompInterface
    from ghidra.program.model.symbol import SourceType  # noqa: F401

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    proj = Path(a.project).resolve()
    proj.mkdir(parents=True, exist_ok=True)

    with pyghidra.open_project(str(proj), "teardown", create=True) as project:
        for f in a.files:
            src = Path(f).resolve()
            name = src.name
            root = project.getProjectData().getRootFolder()
            say(f"{name}: loading")
            if root.getFile(name) is None:
                loader = pyghidra.program_loader().project(project).source(File(str(src)))
                if a.language:
                    loader = loader.language(a.language)
                with loader.load() as res:
                    res.save(pyghidra.task_monitor())
            with pyghidra.program_context(project, "/" + name) as program:
                if a.base:
                    with pyghidra.transaction(program, "set base"):
                        space = program.getAddressFactory().getDefaultAddressSpace()
                        program.setImageBase(space.getAddress(int(a.base, 16)), True)
                say(f"{name}: analyzing")
                force_functions(program, a.func + vector_slots(program, a.vectors), pyghidra)
                log = analyze(program, pyghidra)
                program.save("analyzed", pyghidra.task_monitor())
                say(f"{name}: decompiling")
                dump(program, name, out, a.timeout, DecompInterface, pyghidra)
                print(f"{name}: {program.getLanguageID()} "
                      f"{program.getFunctionManager().getFunctionCount()} functions",
                      file=sys.stderr)
                if log:
                    (out / f"{name}.analysis.log").write_text(str(log), encoding="utf-8")


def analyze(program, pyghidra):
    """pyghidra.analyze() without the script bundle host, whose OSGi cache fails to
    start on some Windows setups and then hangs the process."""
    from ghidra.app.plugin.core.analysis import AutoAnalysisManager
    from ghidra.program.util import GhidraProgramUtilities
    monitor = pyghidra.task_monitor(1800)
    with pyghidra.transaction(program, "Analyze"):
        mgr = AutoAnalysisManager.getAnalysisManager(program)
        mgr.initializeOptions()
        mgr.reAnalyzeAll(None)
        mgr.startAnalysis(monitor, True)
        GhidraProgramUtilities.markProgramAnalyzed(program)
        return str(mgr.getMessageLog().toString())


def vector_slots(program, spec):
    """Addresses of the used slots of a vector table, as --func specs."""
    if not spec:
        return []
    start, end, step = (int(x, 16) for x in spec.split(":"))
    mem = program.getMemory()
    space = program.getAddressFactory().getDefaultAddressSpace()
    out = []
    for a in range(start, end, step):
        if (mem.getShort(space.getAddress(a)) & 0xFFFF) != 0xFFFF:
            out.append(f"{a:x}")
    return out


def force_functions(program, specs, pyghidra):
    if not specs:
        return
    from ghidra.app.cmd.disassemble import ArmDisassembleCommand, DisassembleCommand
    from ghidra.app.cmd.function import CreateFunctionCmd
    is_arm = str(program.getLanguage().getProcessor()).upper().startswith("ARM")
    space = program.getAddressFactory().getDefaultAddressSpace()
    with pyghidra.transaction(program, "force functions"):
        for spec in specs:
            addr_s, _, mode = spec.partition(":")
            addr = space.getAddress(int(addr_s, 16))
            if is_arm:
                ArmDisassembleCommand(addr, None, mode != "arm").applyTo(program)
            else:
                DisassembleCommand(addr, None, True).applyTo(program)
            CreateFunctionCmd(addr).applyTo(program)


def say(msg):
    print(msg, file=sys.stderr, flush=True)


def dump(program, name, out, timeout, DecompInterface, pyghidra):
    listing = program.getListing()
    fm = program.getFunctionManager()
    st = program.getSymbolTable()
    refm = program.getReferenceManager()

    with open(out / f"{name}.sym", "w", encoding="utf-8") as w:
        w.write("# imports\n")
        for s in st.getExternalSymbols():
            w.write(f"{s.getName()}\n")
        w.write("# functions\n")
        for fn in fm.getFunctions(True):
            kind = "thunk" if fn.isThunk() else "func"
            w.write(f"{fn.getEntryPoint()} {kind} {fn.getName()} size={fn.getBody().getNumAddresses()}\n")
        w.write("# strings\n")
        for d in listing.getDefinedData(True):
            if d.hasStringValue():
                refs = ",".join(str(r.getFromAddress()) for r in refm.getReferencesTo(d.getAddress()))
                w.write(f"{d.getAddress()} {d.getValue()!r} <- {refs}\n")

    with open(out / f"{name}.asm", "w", encoding="utf-8") as w:
        for fn in fm.getFunctions(True):
            w.write(f"\n; ===== {fn.getName()} @ {fn.getEntryPoint()}\n")
            for ins in listing.getInstructions(fn.getBody(), True):
                refs = " ".join(f"{r.getReferenceType()}:{r.getToAddress()}"
                                for r in ins.getReferencesFrom())
                w.write(f"{ins.getAddress()}  {ins}  {('; ' + refs) if refs else ''}\n")

    ifc = DecompInterface()
    ifc.openProgram(program)
    with open(out / f"{name}.c", "w", encoding="utf-8") as w:
        for fn in fm.getFunctions(True):
            r = ifc.decompileFunction(fn, timeout, pyghidra.task_monitor(timeout + 5))
            w.write(f"\n// ===== {fn.getName()} @ {fn.getEntryPoint()}\n")
            if r.decompileCompleted():
                w.write(str(r.getDecompiledFunction().getC()))
            else:
                w.write(f"// decompile failed: {r.getErrorMessage()}\n")
    ifc.dispose()


if __name__ == "__main__":
    code = 1
    try:
        main()
        code = 0
    except BaseException:
        import traceback
        traceback.print_exc()
    finally:
        sys.stderr.flush()
        os._exit(code)  # JVM threads would otherwise keep the process alive
