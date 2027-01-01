#!/usr/bin/env python3
"""cxxfuzz: look for ptxas miscompiles that ordinary CUDA C++ would hit on ordinary numbers.

usage:
  cxxfuzz.py [--minutes 600 | --minutes 0 (run until stopped)] [--seed 1] [--out runs/NAME] [--jobs N]
  cxxfuzz.py --selfcheck          a known bug must be reported and classed as "special"
  cxxfuzz.py --platform           print the GPU, nvcc and ptxas releases that would be used

Each module holds --kernels random C++ kernels (cxxgen.py). nvcc turns it into PTX once, at its default
flags. That one PTX file is assembled by several ptxas builds and every kernel is run on the GPU:

    reference   newest ptxas  -O0 -fmad=false
    default     newest and older ptxas  -O3                 (what nvcc and the driver run)
    strict      newest and older ptxas  -O3 -fmad=false;  older ptxas -O0 -fmad=false

All builds get the same PTX. The only freedom ptxas has is to fuse a multiply and an add that carry no
rounding modifier into one FMA in a default build, which may change a result. So a kernel is a hit when a
strict build differs from the reference, or when a default build differs and the kernel's PTX has no
multiply whose result reaches such an add (nothing can be fused, so nothing excuses the difference).
A default build that differs where fusing is possible is counted and not looked at further.
The source of a hit is then built for the host with g++, where every float result is checked, to learn
which inputs ran without a NaN, an infinity, a subnormal or a -0.0:

    SEVERE    wrong on an input whose whole run was ordinary numbers
    special   wrong only on runs that met one of those values

Hits are reduced by deleting statements, grouped into findings/<bucket>/ and given a standalone repro.cu.
Output in --out: log.csv, STATUS.md, findings/. A run continues after the last module in log.csv.
"""
import glob, argparse, collections, csv, ctypes, json, multiprocessing, os, random, re, shutil, signal, struct, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import cxxgen as G

NIN, NOUT = G.NIN, G.NOUT
MARK = 0xA5A5A5A5
EXAMPLES = 5                    # sources kept per bucket
# nvcc writes different PTX for the same source depending on the target and on how far its own optimiser goes;
# other front ends (NVRTC, Numba, CUDA.jl) hand ptxas code that is less cleaned up than nvcc's default.
FRONTENDS = [((), 8), (("-arch=sm_89",), 3), (("-arch=sm_75",), 2), (("-Xcicc", "-O2"), 2), (("-Xcicc", "-O1"), 2), (("-Xcicc", "-O0"), 3),
             (("clang", "-O2"), 4), (("clang", "-O1"), 1)]          # "clang" first: Clang writes the PTX instead of nvcc; left out when there is no clang
MAX_PTX = 3 << 20                  # a module unrolled past this is skipped: ptxas needs minutes and gigabytes for it
NVCC_TIMEOUT = 45               # seconds for one module; nvcc normally needs under one
REDUCE_SPECIAL = 30             # "special" hits reduced per session; later ones are only counted
LOG_COLS = ["utc", "elapsed_s", "seed", "module", "kernel", "verdict", "bucket", "bad_cases", "wrong_builds", "detail"]
SPECIAL_F = [0x80000000, 0x00000001, 0x807FFFFF, 0x7F800000, 0xFF800000, 0x7FC00000, 0xFFC00000, 0x7F7FFFFF, 0x00800000]


# ---------------------------------------------------------------- platform
def platform():
    """GPU architecture, nvcc and ptxas builds; detected once and handed to child processes in the environment."""
    if "CXXFUZZ_PLATFORM" not in os.environ:
        import platform_info
        d = platform_info.detect(); nvcc = shutil.which("nvcc")
        if not nvcc: sys.exit("cxxfuzz: nvcc not found in PATH")
        new, old = d["new"], d["old"]
        cfgs = [(new, 0, 0), (new, 3, 1), (new, 3, 0)] + ([(old, 3, 1), (old, 3, 0), (old, 0, 0)] if old else [])
        os.environ["CXXFUZZ_PLATFORM"] = json.dumps({
            "gpu": platform_info.gpu_arch(), "nvcc": nvcc, "new": new, "old": old, "paths": {v: d["releases"][v] for v in d["arch_of"]},
            "arch_of": d["arch_of"], "configs": cfgs, "cuda": os.path.dirname(os.path.dirname(os.path.realpath(nvcc))), **find_clang(),
            "nvcc_version": re.search(r"V[\d.]+", subprocess.run([nvcc, "--version"], capture_output=True, text=True).stdout)[0]})
    p = json.loads(os.environ["CXXFUZZ_PLATFORM"]); p["configs"] = [tuple(c) for c in p["configs"]]
    return p


def find_clang():
    """The newest clang that can write PTX, or none."""
    cands = sorted(glob.glob("/usr/lib/llvm-*/bin/clang"), key=lambda x: int(re.search(r"llvm-(\d+)", x)[1]), reverse=True) + [shutil.which("clang") or ""]
    for c in filter(None, cands):
        try: v = re.search(r"version ([\d.]+)", subprocess.run([c, "--version"], capture_output=True, text=True, timeout=20).stdout)
        except Exception: continue
        if v: return {"clang": c, "clang_version": v[1]}
    return {"clang": None, "clang_version": None}


def frontends():
    return [(f, w) for f, w in FRONTENDS if f[:1] != ("clang",) or platform()["clang"]]


def fe_name(flags):
    """The compiler and flags that wrote a module's PTX, for reports."""
    P = platform(); flags = list(flags)
    if flags[:1] == ["clang"]: return f"clang {P['clang_version']} {' '.join(flags[1:])}".strip()
    return f"nvcc {P['nvcc_version']} {' '.join(flags)}".strip()


def cname(c): return f"{c[0]} -O{c[1]}" + ("" if c[2] else " -fmad=false")


# ---------------------------------------------------------------- build
def _limits():
    # a compiler that outlives its worker still stops: CPU seconds and address space are capped for it and its children
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (4 * NVCC_TIMEOUT, 4 * NVCC_TIMEOUT)); resource.setrlimit(resource.RLIMIT_AS, (12 << 30, 12 << 30))


def nvcc_ptx(src, tmp, extra=()):
    """C++ -> PTX with nvcc at its default flags. Returns (ptx text or None, first error line)."""
    P = platform(); cu, ptx = os.path.join(tmp, "m.cu"), os.path.join(tmp, "m.ptx"); open(cu, "w").write(src)
    own = [x for x in extra if x.startswith("-arch=")]; extra = [x for x in extra if x not in own]
    clang = extra[:1] == ["clang"] or extra[:1] == ("clang",); extra = list(extra)[1:] if clang else list(extra)
    if clang and not P["clang"]: return None, "no clang"
    for arch in [own[-1][6:]] if own else dict.fromkeys([P["gpu"], P["gpu"][:-1] + "0"]):
        cmd = ([P["clang"], "-w", "-x", "cuda", "--cuda-device-only", f"--cuda-path={P['cuda']}", f"--cuda-gpu-arch={arch}", *extra, "-S", cu, "-o", ptx] if clang
               else [P["nvcc"], "-w", f"-arch={arch}", *extra, "-ptx", cu, "-o", ptx])
        # the compiler in its own process group: on a timeout the processes behind it have to go too
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, preexec_fn=_limits)
        try: so, se = p.communicate(timeout=NVCC_TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL); p.communicate(); return None, "nvcc timeout"
        r = subprocess.CompletedProcess(p.args, p.returncode, so, se)
        if r.returncode == 0: return open(ptx).read(), ""
        if "arch" not in (r.stderr + r.stdout).lower(): break
    msg = [l for l in (r.stderr + r.stdout).splitlines() if "error" in l.lower()]
    return None, (msg[0] if msg else "nvcc failed")[:300]


def assemble(ptx, cfg, tmp, timeout=60):
    """One PTX text through one ptxas build. Returns (status, cubin bytes or None)."""
    P = platform(); rel, level, fmad = cfg; arch, ver = P["arch_of"][rel]
    src, out = os.path.join(tmp, f"a{level}{fmad}.ptx"), os.path.join(tmp, f"a{level}{fmad}.cubin")
    text = re.sub(r"^\.target\s+\S+", f".target {arch}", ptx, count=1, flags=re.M)
    for v in (None, "9.2", "9.0", "8.7", ver):          # an older release may not know the .version nvcc wrote
        open(src, "w").write(re.sub(r"^\.version\s+\S+", f".version {v}", text, count=1, flags=re.M) if v else text)
        try: r = subprocess.run([P["paths"][rel], f"-arch={arch}", f"-O{level}"] + ([] if fmad else ["-fmad=false"]) + [src, "-o", out],
                                capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired: return "TIMEOUT", None
        if r.returncode == 0: return "ok", open(out, "rb").read()
        if r.returncode < 0: return f"CRASH({-r.returncode})", None
        if "version" not in (r.stdout + r.stderr).lower(): break
    # releases before 13.1 reject volatile on local memory. Only this thread sees that memory, so dropping it keeps the meaning.
    if "'.volatile' cannot be applied to '.local'" in r.stdout + r.stderr and ".volatile.local." in ptx:
        return assemble(ptx.replace(".volatile.local.", ".local."), cfg, tmp, timeout)
    return "n/a: " + ((r.stdout + r.stderr).strip().splitlines() or [""])[0][:160], None


def build(src, tmp, configs=None, extra=()):
    ptx, err = nvcc_ptx(src, tmp, extra)
    if ptx is None: return {"ptx": None, "err": err, "cubins": {}, "status": {}}
    if len(ptx) > MAX_PTX: return {"ptx": None, "err": f"PTX too large ({len(ptx) >> 20} MB)", "cubins": {}, "status": {}}
    res = {c: assemble(ptx, c, tmp) for c in (configs or platform()["configs"])}
    return {"ptx": ptx, "err": "", "cubins": {c: b for c, (s, b) in res.items() if b}, "status": {c: s for c, (s, b) in res.items()}}


def host_flags(src, cases, nk, tmp):
    """Build the module for the host and run it. Returns per kernel a bytes of flags (1 = the run was not ordinary, 2 = it was undefined in C++), or None."""
    cu, so = os.path.join(tmp, "h.cpp"), os.path.join(tmp, f"h{time.time_ns()}.so"); open(cu, "w").write(src)
    r = subprocess.run(["g++", "-x", "c++", "-O0", "-fwrapv", "-ffp-contract=off", "-shared", "-fPIC", "-w", cu, "-o", so], capture_output=True, text=True)
    if r.returncode: return None
    lib = ctypes.CDLL(so); n = len(cases); inbuf = pack(cases); out = ctypes.create_string_buffer(n * NOUT * 4); res = []
    for k in range(nk):
        fl = ctypes.create_string_buffer(n); lib.run(k, inbuf, out, n, fl); res.append(fl.raw)
    dl = ctypes.CDLL(None).dlclose; dl.argtypes = [ctypes.c_void_p]; dl(lib._handle); os.unlink(so)
    return res


def defined_everywhere(src, cases, nk, tmp):
    """Per kernel: no input is undefined in C++. Clang may turn undefined code into a loop that never ends, so its kernels are checked before they run."""
    fl = host_flags(src, cases, nk, tmp)
    return [bool(fl) and not any(x & 2 for x in fl[k]) for k in range(nk)]


# ---------------------------------------------------------------- inputs
def f32(x): return struct.unpack("<I", struct.pack("<f", x))[0]


def constants(src):
    """The integer constants written in the kernels of a module."""
    body = src.split(G.PRELUDE)[-1]
    return sorted({int(m, 0) & 0xFFFFFFFF for m in re.findall(r"(?<![\w.])(0x[0-9a-fA-F]+|[1-9]\d*)(?:u|ull|ll)?(?![\w.])", body)})


def make_cases(rng, n, specials=0.0, consts=()):
    """n input vectors of ordinary numbers: 4 floats, 2 ints, 2 unsigned. `specials` is the chance of a special float.
    A quarter of the integers sit on or next to one of `consts`, where a compare or a mask in the kernel changes its answer."""
    def near():
        c = rng.choice(consts); return rng.choice([c, c, c + 1, c - 1, -c, ~c, c * 2, c >> 1, c | 0x80000000]) & 0xFFFFFFFF
    def fl():
        if rng.random() < specials: return rng.choice(SPECIAL_F)
        k = rng.random()
        if k < 0.05: return 0
        if k < 0.35: return f32(float(rng.choice([1, 2, 3, 4, 5, 7, 8, 10, 16, 100, 255, 1000, -1, -2, -3, -10])))
        if k < 0.60: return f32(rng.choice([0.5, 0.25, 0.1, 1.5, -0.75, 3.14159274, 2.71828175, 1e-3, 1e3, 12345.678, 0.333333343, -0.01, 6.5]))
        if k < 0.80: return f32(rng.uniform(-10, 10))
        return f32(rng.choice([-1, 1]) * 10 ** rng.uniform(-4, 5))
    def it():
        if consts and rng.random() < 0.25: return near()
        k = rng.random()
        if k < 0.40: return rng.randint(0, 16)
        if k < 0.55: return rng.randint(-16, -1) & 0xFFFFFFFF
        if k < 0.70: return rng.randint(0, 1000)
        if k < 0.80: return rng.randint(0, 65535)
        if k < 0.95: return rng.getrandbits(32)
        return rng.choice([0x7FFFFFFF, 0x80000000, 0xFFFFFFFF])
    def un():
        if consts and rng.random() < 0.25: return near()
        k = rng.random()
        if k < 0.45: return rng.randint(0, 16)
        if k < 0.60: return rng.randint(0, 1000)
        if k < 0.70: return rng.randint(0, 65535)
        if k < 0.90: return rng.getrandbits(32)
        return rng.choice([0xFFFFFFFF, 0x80000000])
    return [(fl(), fl(), fl(), fl(), it(), it(), un(), un()) for _ in range(n)]


def pack(cases): return b"".join(struct.pack(f"<{NIN}I", *c) for c in cases)


# ---------------------------------------------------------------- GPU
class Runner:
    def __init__(self, ncases):
        import ptxdiff
        self.g = ptxdiff.Gpu(); self.n = ncases; self.g.open(ncases * NIN * 4, ncases * NOUT * 4)

    def run(self, cubin, nk, cases):
        """Every kernel k0..k(nk-1) of one cubin on all cases. Returns a list: per kernel the output tuples, or a status string."""
        g, c = self.g, self.g.c; n = len(cases); mod = ctypes.c_void_p()
        if c.cuModuleLoadData(ctypes.byref(mod), cubin) != 0: return ["n/a"] * nk
        g.ck(c.cuMemcpyHtoD_v2(g.din, pack(cases), n * NIN * 4), "HtoD"); out = []
        for k in range(nk):
            fn = ctypes.c_void_p()
            if c.cuModuleGetFunction(ctypes.byref(fn), mod, f"k{k}".encode()) != 0: out.append("n/a"); continue
            g.ck(c.cuMemcpyHtoD_v2(g.dout, struct.pack("<I", MARK) * (n * NOUT), n * NOUT * 4), "HtoD")
            a, b, cnt = ctypes.c_uint64(g.din.value), ctypes.c_uint64(g.dout.value), ctypes.c_int(n)
            args = (ctypes.c_void_p * 3)(ctypes.addressof(a), ctypes.addressof(b), ctypes.addressof(cnt))
            r = c.cuLaunchKernel(fn, (n + 63) // 64, 1, 1, 64, 1, 1, 0, None, args, None) or c.cuCtxSynchronize()
            if r != 0:
                g.reset(); return out + ["FAULT"] * (nk - k)          # the context is gone, and the module with it
            buf = ctypes.create_string_buffer(n * NOUT * 4); g.ck(c.cuMemcpyDtoH_v2(buf, g.dout, n * NOUT * 4), "DtoH")
            out.append([struct.unpack_from(f"<{NOUT}I", buf.raw, t * NOUT * 4) for t in range(n)])
        c.cuModuleUnload(mod)
        return out


def isnan(w): return (w & 0x7FFFFFFF) > 0x7F800000


def loose_same(a, b):
    """Equal, or different only in the bits of a NaN in a float word."""
    return all(x == y or (G.OUT_KINDS[i] == "f" and isnan(x) and isnan(y)) for i, (x, y) in enumerate(zip(a, b)))


def compare(outs, configs):
    """outs: {cfg: per-case tuples or status}. Returns ({cfg: [cases that differ from the reference build]}, {cfg: status})."""
    ref = outs.get(configs[0]); bad, status = {}, {c: o for c, o in outs.items() if isinstance(o, str)}
    if not isinstance(ref, list): return {}, status
    for c in configs[1:]:
        o = outs.get(c)
        if not isinstance(o, list): continue
        d = [t for t in range(len(ref)) if o[t] != ref[t]]
        if d: bad[c] = d
    return bad, status


PASS_THROUGH = ("neg", "mov", "abs", "selp", "min", "max", "copysign")   # ptxas can see a product through these


PART = r"(?m)^(?=\.(?:visible |weak )?\.?(?:entry|func)\b)"
CALL = re.compile(r"\bcall(?:\.uni)?\s+(?:\([^)]*\)\s*,)?\s*([\w$.]+)")


def functions(ptx):
    """{name: text} for every kernel and function defined in the PTX."""
    out = {}
    for part in re.split(PART, ptx):
        m = re.match(r"\.(?:visible |weak )?\.?(?:entry|func)\s+(?:\([^)]*\)\s*)?([\w$.]+)", part)
        if m and ("{" in part or m[1] not in out): out[m[1]] = part
    return out


def reach(funcs, name):
    """The text of a function and of everything it calls, or None when it calls something not defined here."""
    seen, todo = [], [name]
    while todo:
        n = todo.pop()
        if n in seen: continue
        if n not in funcs: return None
        seen.append(n); todo += CALL.findall(funcs[n])
    return [funcs[n] for n in seen]


def kernels(ptx):
    f = functions(ptx)
    return [(int(n[1:]), f[n], reach(f, n)) for n in f if re.fullmatch(r"k\d+", n)]


def fusable(ptx):
    """{kernel index: True when ptxas may fuse a multiply into an add or subtract there}.
    ptxas may only fuse instructions that carry no rounding modifier. A kernel is fusable when the result of
    such a multiply can reach such an add or sub, directly or through PASS_THROUGH, on any path (loops
    included: the order of the lines is ignored). Values passed to a function go through memory, so a kernel
    that calls one is fusable when it and its callees hold such a multiply and such an add anywhere."""
    out = {}
    for k, own, all_ in kernels(ptx):
        if all_ is None: out[k] = True; continue
        if len(all_) > 1:
            t = "\n".join(all_); out[k] = bool(re.search(r"^\s*(?:@!?%\w+\s+)?mul\.f(?:32|64)\s", t, flags=re.M) and re.search(r"^\s*(?:@!?%\w+\s+)?(?:add|sub)\.f(?:32|64)\s", t, flags=re.M)); continue
        ins = []
        for line in own.splitlines():
            t = re.match(r"\s*(?:@!?%\w+\s+)?([\w.]+)\s+(.*?);", line)
            if t: ins.append((t[1], [a.strip() for a in t[2].split(",")]))
        taint = {a[0] for op, a in ins if op in ("mul.f32", "mul.f64")}
        grew = True
        while grew:
            grew = False
            for op, a in ins:
                if op.split(".")[0] in PASS_THROUGH and a[0] not in taint and any(x in taint for x in a[1:]):
                    taint.add(a[0]); grew = True
        out[k] = any(op in ("add.f32", "add.f64", "sub.f32", "sub.f64") and any(x in taint for x in a[1:]) for op, a in ins)
    return out


def drop_fused(bad, fus):
    """Remove the default builds whose difference fusing could explain. Returns how many were removed."""
    n = 0
    for c in [c for c in bad if c[2]]:
        twin = (c[0], c[1], 0)
        if twin in bad and set(bad[c]) <= set(bad[twin]): continue          # the strict build is wrong on the same inputs
        if fus: del bad[c]; n += 1
    return n


def approx(ptx):
    """Indices of the kernels that use an .approx instruction, in their own code or in a function they call.
    ptxas computes those at compile time when the operand is a constant, and the last bits differ from the hardware's."""
    return {k for k, own, all_ in kernels(ptx) if all_ is None or any(".approx" in t for t in all_)}


def drop_approx(bad, outs, ref, ulps=64):
    """Forget the cases where only float results differ, each by a few last bits; a build left with none is not wrong."""
    def close(a, b): return all(x == y or (G.OUT_KINDS[i] == "f" and (x ^ y) < 0x80000000 and abs(x - y) <= ulps) for i, (x, y) in enumerate(zip(a, b)))
    for c in list(bad):
        bad[c] = [t for t in bad[c] if not close(outs[c][t], ref[t])]
        if not bad[c]: del bad[c]


# ---- known bugs: an equivalent rewrite of the PTX that hides one bug's trigger. A hit that goes away under it is that bug.
INS = re.compile(r"^(\s*)(?:@!?%\w+\s+)?([\w.]+)\s+(.*?);\s*$")


def _rewrite(ptx, rule):
    """Apply rule(op, args, defs, indent, n) -> replacement lines or None to every instruction of every kernel."""
    out = []; n = 0
    for part in re.split(r"(?m)^(?=\.(?:visible |weak )?\.?(?:entry|func)\b)", ptx):
        lines = part.split("\n"); defs = {}; ins = []; src = {}
        for l in lines:
            m = INS.match(l)
            if m:
                a = [x.strip().strip("{} ") for x in m[3].split(",")]; nd = m[3].count(",", 0, m[3].find("}")) + 1 if m[3].lstrip().startswith("{") else 1
                for x in a[:nd]: defs.setdefault(x, []).append(m[2]); src.setdefault(x, []).append((m[2], a[nd:]))
                ins += [(m[2], [x] + a[nd:]) for x in a[:nd]]
        # registers that hold a product, or something computed from one without another multiply
        prod = {a[0] for op, a in ins if op.startswith(("mul.lo", "mad.lo", "mul.wide"))}; grew = True
        while grew:
            grew = False
            for op, a in ins:
                if op.split(".")[0] in ("shl", "shr", "add", "sub", "mov", "xor", "or", "and", "not", "neg", "cvt") and a[0] not in prod and any(x in prod for x in a[1:]): prod.add(a[0]); grew = True
        defs["products"] = prod; defs["sources"] = src
        res = []
        for l in lines:
            m = INS.match(l); new = None
            if m and not l.lstrip().startswith("@"): new = rule(m[2], [a.strip() for a in m[3].split(",")], defs, m[1], n)
            if new: n += 1; res += new
            else: res.append(l)
        part = "\n".join(res)
        if part != "\n".join(lines): part = part.replace("\n{\n", f"\n{{\n\t.reg .b32 %kfa<{2 * n + 2}>; .reg .b64 %kfb<{2 * n + 2}>; .reg .f32 %kfc<{n + 1}>; .reg .b16 %kfs<{n + 1}>;\n", 1)
        out.append(part)
    return "".join(out)


REG = r"%(?:rd|rs|r|fd|f|p)\d+"


def reads_undefined(ptx):
    """Indices of the kernels that can read a register before anything wrote it: nvcc emits that for C++ undefined behaviour.
    A register counts as written at a point when every path from the start of the kernel writes it."""
    out = set()
    for k, own, _ in kernels(ptx):
        tables = {m[1]: re.findall(r"\$[\w$.]+", m[2]) for m in re.finditer(r"([\w$.]+):\s*\.branchtargets\s+([^;]*);", own)}
        text = re.sub(r"[\w$.]+:\s*\.branchtargets\s+[^;]*;", "", own)
        blocks = [[None, [], None]]                      # label, [(reads, writes)], successors (None = falls through)
        for l in text.split("\n"):
            lab = re.match(r"\s*([\w$.]+):", l)
            if lab: blocks.append([lab[1], [], None]); l = l[lab.end():]
            if re.match(r"\s*(?:ret|exit|trap)\b", l): blocks[-1][2] = []; blocks.append([None, [], None]); continue
            m = INS.match(l)
            if not m: continue
            op, args = m[2], m[3]; guard = re.findall(r"%p\d+", l[:m.start(2)])
            if op.startswith(("st.", "bra", "brx", "prefetch")): reads, writes = re.findall(REG, args), []
            elif args.lstrip().startswith("{"): cl = args.find("}"); writes, reads = re.findall(REG, args[:cl]), re.findall(REG, args[cl:])
            else:
                first, _, rest = args.partition(","); writes = re.findall(REG, first)
                reads = re.findall(REG, re.sub(r"\{[^}]*\}", "", rest) if op.startswith("mov.") else rest)   # nvcc packs a half it never set and drops it again
            blocks[-1][1].append((reads + guard, writes))
            if op.startswith("bra"):
                tgt = re.findall(r"\$?[\w$.]+", args)[-1]; blocks[-1][2] = [tgt] if not guard else [tgt, None]; blocks.append([None, [], None])
            elif op.startswith("brx"):
                blocks[-1][2] = tables.get(re.findall(r"\$[\w$.]+", args)[-1], []); blocks.append([None, [], None])
        idx = {b[0]: i for i, b in enumerate(blocks) if b[0]}; n = len(blocks); preds = [[] for _ in range(n)]; succs = [[] for _ in range(n)]
        for i, b in enumerate(blocks):
            for t in ([None] if b[2] is None else b[2]):
                j = i + 1 if t is None else idx.get(t)
                if j is not None and j < n: preds[j].append(i); succs[i].append(j)
        bit = {}                                         # register -> one bit; a set of registers is an int
        for b in blocks:
            for rd, wr in b[1]:
                for r in wr: bit.setdefault(r, 1 << len(bit))
        full = (1 << len(bit)) - 1; gen = [0] * n
        for i, b in enumerate(blocks):
            for rd, wr in b[1]:
                for r in wr: gen[i] |= bit[r]
        inn = [0] + [full] * (n - 1); work = collections.deque(range(1, n)); queued = [True] * n
        while work:
            i = work.popleft(); queued[i] = False
            if not preds[i]: continue
            new = full
            for q in preds[i]: new &= inn[q] | gen[q]
            if new != inn[i]:
                inn[i] = new
                for j in succs[i]:
                    if j and not queued[j]: queued[j] = True; work.append(j)
        live = {0}; todo = [0]
        while todo:
            for j in succs[todo.pop()]:
                if j not in live: live.add(j); todo.append(j)
        for i in live:
            cur = inn[i]
            for rd, wr in blocks[i][1]:
                if any(not cur & bit.get(r, 0) for r in rd): out.add(k); break
                for r in wr: cur |= bit[r]
            if k in out: break
    return out


def _hide_mul_or(op, a, defs, ind, n):
    # mul-or: an `or` on something computed from a product becomes an add. a | b written as ~(~a & ~b) is not folded.
    if op not in ("or.b32", "or.b64") or len(a) != 3 or not (a[1] in defs["products"] or a[2] in defs["products"]): return None
    bits = 32 if op.endswith("32") else 64; t = "%kfa" if bits == 32 else "%kfb"; x, y = f"{t}{2 * n}", f"{t}{2 * n + 1}"
    if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", a[2]): second = f"{ind}mov.b{bits} {y}, {~int(a[2], 0) & ((1 << bits) - 1)};"
    else: second = f"{ind}not.b{bits} {y}, {a[2]};"
    return [f"{ind}not.b{bits} {x}, {a[1]};", second, f"{ind}and.b{bits} {x}, {x}, {y};", f"{ind}not.b{bits} {a[0]}, {x};"]


def _hide_mul_and(op, a, defs, ind, n):
    # the same release also folds an `and` with a constant on something computed from a product. a & C written as ~(~a | ~C) is not folded.
    if op not in ("and.b32", "and.b64") or len(a) != 3 or a[1] not in defs["products"] or not re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", a[2]): return None
    bits = 32 if op.endswith("32") else 64; t = "%kfa" if bits == 32 else "%kfb"; x = f"{t}{2 * n}"
    return [f"{ind}not.b{bits} {x}, {a[1]};", f"{ind}or.b{bits} {x}, {x}, {~int(a[2], 0) & ((1 << bits) - 1)};", f"{ind}not.b{bits} {a[0]}, {x};"]


def _hide_mul_bits(op, a, defs, ind, n):
    # the other forms of the same regression (loops, shifts) all need a 32-bit mul.lo or mad.lo. A widening multiply, truncated, is not affected.
    if op not in ("mul.lo.s32", "mul.lo.u32", "mad.lo.s32", "mad.lo.u32"): return None
    out = [f"{ind}mul.wide.u32 %kfb{2 * n}, {a[1]}, {a[2]};"]
    if op.startswith("mul"): return out + [f"{ind}cvt.u32.u64 {a[0]}, %kfb{2 * n};"]
    return out + [f"{ind}cvt.u32.u64 %kfa{2 * n}, %kfb{2 * n};", f"{ind}add.s32 {a[0]}, %kfa{2 * n}, {a[3]};"]


def _hide_cvt_round_trip(op, a, defs, ind, n):
    # cvt-round-trip: u32 -> f32 -> u32 is folded into the conversion before it. abs of a value that is never negative breaks the chain.
    if not re.fullmatch(r"cvt\.r\w+\.f32\.u32", op): return None
    return [f"{ind}{op} %kfc{n}, {a[1]};", f"{ind}abs.f32 {a[0]}, %kfc{n};"]


def _hide_neg_abs(op, a, defs, ind, n):
    # neg-abs-compare: -abs(x) compared with a negative constant is folded to false. ~abs(x) + 1 is not.
    if op != "neg.s32" or defs.get(a[1]) != ["abs.s32"]: return None
    return [f"{ind}not.b32 %kfa{2 * n}, {a[1]};", f"{ind}add.s32 {a[0]}, %kfa{2 * n}, 1;"]


def _hide_unpack(op, a, defs, ind, n):
    # unpack-hi-loop: the high half of a 64-bit product taken with mov.b64 {lo, hi}, shifted and subtracted in a loop. A shift and a cvt are not affected.
    if op != "mov.b64" or len(a) != 3 or not a[0].startswith("{"): return None
    lo, hi, src = a[0].strip("{ "), a[1].strip("} "), a[2]; out = []
    if lo != "_": out.append(f"{ind}cvt.u32.u64 {lo}, {src};")
    if hi != "_": out += [f"{ind}shr.u64 %kfb{2 * n}, {src}, 32;", f"{ind}cvt.u32.u64 {hi}, %kfb{2 * n};"]
    return out


def _hide_unpack16(op, a, defs, ind, n):
    # narrow-load-unpack: mov.b32 {lo, hi} of a register filled by an 8- or 16-bit load gives the low half as the high half.
    if op in ("bfe.s32", "bfe.u32") and len(a) == 4 and a[2].isdigit() and a[3].isdigit() and defs.get(a[1]) and any(re.fullmatch(r"ld\..*\.[sub](8|16)", x) for x in defs[a[1]]):
        pos, ln = int(a[2]), int(a[3])      # the same after a bit-field extract: done with two shifts
        if 0 < ln and pos + ln <= 32: return [f"{ind}shl.b32 %kfa{2 * n}, {a[1]}, {32 - pos - ln};", f"{ind}shr.{op[4]}32 {a[0]}, %kfa{2 * n}, {32 - ln};"]
    if op in ("shr.u32", "shr.s32") and len(a) == 3 and a[2].isdigit() and int(a[2]) >= 8 and defs.get(a[1]) and any(re.fullmatch(r"ld\..*\.[sub](8|16)", x) for x in defs[a[1]]):
        # the same with a plain shift, when the register is a narrow load on one path only
        return [f"{ind}mov.u32 %kfa{2 * n + 1}, %tid.y;", f"{ind}xor.b32 %kfa{2 * n}, {a[1]}, %kfa{2 * n + 1};", f"{ind}{op} {a[0]}, %kfa{2 * n}, {a[2]};"]
    if op in ("shr.u16", "shr.s16") and len(a) == 3:
        # and in 16-bit registers: a byte load, cvt.s16.s8, then shr.u16 loses the sign-extended upper byte
        return [f"{ind}mov.u32 %kfa{2 * n}, %tid.y;", f"{ind}cvt.u16.u32 %kfs{n}, %kfa{2 * n};", f"{ind}xor.b16 %kfs{n}, {a[1]}, %kfs{n};", f"{ind}{op} {a[0]}, %kfs{n}, {a[2]};"]
    if op != "mov.b32" or len(a) != 3 or not a[0].startswith("{"): return None
    lo, hi, src = a[0].strip("{ "), a[1].strip("} "), a[2]; out = []
    if lo != "_": out.append(f"{ind}cvt.u16.u32 {lo}, {src};")
    # the xor with %tid.y (0 here, unknown to ptxas) is needed: a plain shr of the loaded register is wrong the same way
    if hi != "_": out += [f"{ind}mov.u32 %kfa{2 * n + 1}, %tid.y;", f"{ind}xor.b32 %kfa{2 * n}, {src}, %kfa{2 * n + 1};", f"{ind}shr.u32 %kfa{2 * n}, %kfa{2 * n}, 16;", f"{ind}cvt.u16.u32 {hi}, %kfa{2 * n};"]
    return out


def _hide_shl32_or(op, a, defs, ind, n):
    # shl32-or: w = (w << 32) | y on one side of a branch, then w >> 32, gives y. An add in place of the or is correct.
    if op == "mov.b64" and len(a) == 3 and a[1].startswith("{"):      # the same written as a pack {lo, hi}
        lo, hi = a[1].strip("{ "), a[2].strip("} ")
        return [f"{ind}cvt.u64.u32 %kfb{2 * n}, {hi};", f"{ind}shl.b64 %kfb{2 * n}, %kfb{2 * n}, 32;", f"{ind}cvt.u64.u32 %kfb{2 * n + 1}, {lo};", f"{ind}add.s64 {a[0]}, %kfb{2 * n}, %kfb{2 * n + 1};"]
    if op != "or.b64" or len(a) != 3 or not any(defs.get(x) and all(d == "shl.b64" for d in defs[x]) for x in a[1:]): return None
    return [f"{ind}add.s64 {a[0]}, {a[1]}, {a[2]};"]


def _hide_call_square(op, a, defs, ind, n):
    # call-twice-product (same-address-product/ in this repository): two values computed the same way are taken to be equal, so their
    # product is treated as a square (never negative) in a default build. A multiply with a rounding mode is not.
    if op not in ("mul.f32", "mul.f64") or len(a) != 3 or a[1] == a[2]: return None
    src = defs["sources"]
    def origin(x):                                       # through moves between float and integer registers
        for _ in range(4):
            d = src.get(x, [])
            if len(d) != 1 or not d[0][0].startswith("mov.") or len(d[0][1]) != 1 or d[0][1][0] not in src: break
            x = d[0][1][0]
        return x
    x, y = origin(a[1]), origin(a[2])
    ld = lambda x, pre: bool(defs.get(x)) and all(d.startswith(pre) for d in defs[x])
    loads = ld(x, "ld.") and ld(y, "ld.")                # two call results, or two loads of one address with a store between
    one = ld(x, "ld.local") or ld(y, "ld.local") or ld(x, "ld.volatile.local") or ld(y, "ld.volatile.local")     # Clang keeps the first value in a register
    # the same instruction twice, with an operand that is assigned again in between
    again = x != y and len(src.get(x, [])) == 1 and src[x] == src.get(y) and any(len(src.get(z, [])) > 1 for z in src[x][0][1])
    if not (loads or one or again): return None
    return [f"{ind}mul.rn.{op[4:]} {a[0]}, {a[1]}, {a[2]};"]


def _hide_byte_select(op, a, defs, ind, n):
    # byte-after-select: a byte taken with prmt and tested as a 16-bit value is read after a select has overwritten its register. shr and and are correct.
    if op != "prmt.b32" or len(a) != 4 or a[2] != "0" or not re.fullmatch(r"0x777[0-3]U?", a[3]): return None
    return [f"{ind}shr.u32 %kfa{2 * n}, {a[1]}, {8 * int(a[3][5])};", f"{ind}and.b32 {a[0]}, %kfa{2 * n}, 255;"]


def _hide_approx(op, a, defs, ind, n):
    # not a bug: ptxas computes an .approx instruction on a constant at compile time and the last bits differ from the hardware's.
    # xor with %tid.y (0 in every launch here, unknown to ptxas) makes the operand a run-time value.
    if ".approx" not in op or not op.endswith(".f32") or len(a) not in (2, 3): return None
    out = [f"{ind}mov.u32 %kfa{2 * n + 1}, %tid.y;", f"{ind}mov.f32 %kfa{2 * n}, {a[1]};", f"{ind}xor.b32 %kfa{2 * n}, %kfa{2 * n}, %kfa{2 * n + 1};"]
    if len(a) == 2: return out + [f"{ind}{op} {a[0]}, %kfa{2 * n};"]
    return out + [f"{ind}mov.f32 %kfc{n}, {a[2]};", f"{ind}xor.b32 %kfc{n}, %kfc{n}, %kfa{2 * n + 1};", f"{ind}{op} {a[0]}, %kfa{2 * n}, %kfc{n};"]


def _hide_bfe_s8(op, a, defs, ind, n):
    # bfe-s8-unsigned: bfe.s32 of an 8-bit field and then an unsigned conversion (cvt.rn.f32.u32, cvt.u64.u32) is treated as signed.
    # Clang writes this for (unsigned)(signed char)(x >> 8); nvcc does not. Two shifts are correct.
    if op != "bfe.s32" or len(a) != 4 or not (a[2].isdigit() and a[3].isdigit()) or int(a[3]) != 8 or int(a[2]) > 24: return None
    return [f"{ind}shl.b32 %kfa{2 * n}, {a[1]}, {24 - int(a[2])};", f"{ind}shr.s32 {a[0]}, %kfa{2 * n}, 24;"]


def _hide_abs16(op, a, defs, ind, n):
    # abs16-zext: abs.s16 of -32768 and then a zero-extension gives a negative value at -O1 and above. Clang writes abs.s16; nvcc does not.
    if op != "abs.s16" or len(a) != 2: return None
    return [f"{ind}cvt.s32.s16 %kfa{2 * n}, {a[1]};", f"{ind}abs.s32 %kfa{2 * n}, %kfa{2 * n};", f"{ind}cvt.u16.u32 {a[0]}, %kfa{2 * n};"]


def _hide_const_arg(op, a, defs, ind, n):
    # const-fold (constant-folding/ in this repository): float arithmetic on constants is folded with a different rounding at -O1 and above.
    # Reached when a call with constant arguments is inlined; the same xor makes the argument a run-time value.
    if re.fullmatch(r"(add|sub|mul)(\.rn)?\.f32", op) and len(a) == 3:
        # the same for arithmetic written with a constant operand (nvcc leaves rintf(constant) + constant to ptxas)
        k = [i for i in (1, 2) if re.fullmatch(r"0f[0-9A-Fa-f]{8}", a[i])]
        if len(k) != 1: return None
        b = list(a); b[k[0]] = f"%kfa{2 * n}"
        return [f"{ind}mov.u32 %kfa{2 * n + 1}, %tid.y;", f"{ind}mov.b32 %kfa{2 * n}, {a[k[0]]};", f"{ind}xor.b32 %kfa{2 * n}, %kfa{2 * n}, %kfa{2 * n + 1};", f"{ind}{op} {b[0]}, {b[1]}, {b[2]};"]
    if op not in ("st.param.f32", "st.param.b32") or len(a) != 2 or not re.fullmatch(r"0f[0-9A-Fa-f]{8}|-?\d+", a[1]): return None
    return [f"{ind}mov.u32 %kfa{2 * n + 1}, %tid.y;", f"{ind}mov.b32 %kfa{2 * n}, {a[1]};", f"{ind}xor.b32 %kfa{2 * n}, %kfa{2 * n}, %kfa{2 * n + 1};", f"{ind}{op} {a[0]}, %kfa{2 * n};"]


BROAD = ("mul-bits", "cvt-round-trip", "const-fold")       # rules that rewrite every multiply or conversion

# (name, rule, first release with the bug or None for all): a regression does not explain a hit that an earlier release shows too
MUL_SINCE = (13, 4, 59)
KNOWN = [("mul-or", _hide_mul_or, MUL_SINCE), ("mul-and", _hide_mul_and, MUL_SINCE), ("mul-bits", _hide_mul_bits, MUL_SINCE),
         ("cvt-round-trip", _hide_cvt_round_trip, None), ("neg-abs-compare", _hide_neg_abs, None), ("unpack-hi-loop", _hide_unpack, None), ("narrow-load-unpack", _hide_unpack16, None), ("call-twice-product", _hide_call_square, None), ("shl32-or", _hide_shl32_or, None), ("abs16-zext", _hide_abs16, None), ("bfe-s8-unsigned", _hide_bfe_s8, None), ("byte-after-select", _hide_byte_select, None),
         ("approx-fold", _hide_approx, None), ("const-fold", _hide_const_arg, None)]


def known_rules(releases):
    """(name, rule) of the bugs that can explain a hit in all these releases."""
    ver = lambda v: tuple(int(x) for x in re.findall(r"\d+", v))
    return [(n, r) for n, r, since in KNOWN if not (since and any(ver(v) < since for v in releases))]


def drop_undefined(bad, flags):
    """Forget the cases whose run was undefined in C++ (flag 2); a build left with none is not wrong."""
    for c in list(bad):
        bad[c] = [t for t in bad[c] if not flags[t] & 2]
        if not bad[c]: del bad[c]


def severity(bad, outs, ref, flags):
    """SEVERE: a wrong case whose run was all ordinary numbers. payload: only NaN bits differ. Otherwise special."""
    if any(not flags[t] and not loose_same(outs[c][t], ref[t]) for c, d in bad.items() for t in d): return "SEVERE"
    if all(loose_same(outs[c][t], ref[t]) for c, d in bad.items() for t in d): return "payload"
    return "special"


# ---------------------------------------------------------------- worker
def work(job):
    seed, idx, opts = job
    tmp = tempfile.mkdtemp(prefix="cxxfuzz-w-")
    try:
        bodies = [G.gen(random.Random(f"{seed}/cxx/{idx}/{k}"), opts["weights"]) for k in range(opts["kernels"])]
        flags = list(opts["nvcc_flags"])
        if opts["frontends"]: fe = frontends(); fr = random.Random(f"{seed}/fe/{idx}"); flags += fr.choices([f for f, w in fe], [w for f, w in fe])[0]
        src = G.module(bodies, f"// cxxfuzz seed {seed} module {idx}, {fe_name(flags)}")
        cases = make_cases(random.Random(f"{seed}/cases/{idx}"), opts["cases"], opts["specials"], constants(src))
        if flags[:1] == ["clang"]:
            ok = defined_everywhere(src, cases, len(bodies), tmp); bodies = [b if o else [] for b, o in zip(bodies, ok)]
            src = G.module(bodies, f"// cxxfuzz seed {seed} module {idx}, {fe_name(flags)}; {ok.count(False)} kernels emptied (undefined in C++ on some input)")
        return {"idx": idx, "bodies": bodies, "src": src, "cases": cases, "flags": flags, "build": build(src, tmp, extra=flags)}
    except Exception as e:
        return {"idx": idx, "bodies": [], "src": "", "cases": [], "flags": [], "build": {"ptx": None, "err": f"{type(e).__name__}: {e}", "cubins": {}, "status": {}}}
    finally: shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- reduction
def variants(body):
    """Smaller bodies: one node deleted, a block replaced by its contents, an else dropped; outermost first."""
    for i, n in enumerate(body):
        yield body[:i] + body[i + 1:]
    for i, n in enumerate(body):
        pre, post = body[:i], body[i + 1:]
        if n[0] == "b":
            yield pre + n[2] + post
            for v in variants(n[2]): yield pre + [("b", n[1], v, n[3])] + post
        elif n[0] == "if":
            yield pre + n[2] + post
            if n[3]:
                yield pre + [("if", n[1], n[2], [])] + post
                yield pre + n[3] + post
            for v in variants(n[2]): yield pre + [("if", n[1], v, n[3])] + post
            for v in variants(n[3]): yield pre + [("if", n[1], n[2], v)] + post


def reduce(body, interesting, budget):
    tests = 0; changed = True
    while changed and tests < budget:
        changed = False
        for v in variants(body):
            if tests >= budget: break
            tests += 1
            if interesting(v): body = v; changed = True; break
    return body, tests


def signature(body):
    text = "\n".join(G.emit(body))
    toks = set(re.findall(r"\b[a-z_0-9]+(?=\()", text)) | set(re.findall(r"\b(?:for|while|switch|double|long|fa|ia)\b", text))
    toks |= {{"<<": "shl", ">>": "shr", "/": "div", "%": "rem", "?": "sel"}[o] for o in re.findall(r"<<|>>|[/%?]", text)}
    toks -= {"if", "while", "for", "switch"} - set(re.findall(r"\b(?:for|while|switch)\b", text))
    return "+".join(sorted(toks)) or "plain"


STANDALONE = r"""// Found by cxxfuzz (seed %(seed)s, module %(idx)s, kernel %(k)s). Same PTX, different results:
//   %(wrong)s
// against ptxas -O0. Input: 4 floats, 2 ints, 2 unsigned, as bit patterns. "want" is what -O0 gives.
//   %(cc)s repro.cu -o repro && ./repro
//   %(cc0)s repro.cu -o repro0 && ./repro0
#include <cstdio>
%(prelude)s
%(body)s
__global__ void k(const unsigned* in, unsigned* out) { body0(in, out); }

int main() {
    unsigned in[8] = {%(in)s};
    unsigned want[8] = {%(want)s};
    unsigned got[8], *din, *dout;
    cudaMalloc(&din, sizeof in); cudaMalloc(&dout, sizeof got);
    cudaMemcpy(din, in, sizeof in, cudaMemcpyHostToDevice);
    k<<<1, 1>>>(din, dout);
    cudaError_t e = cudaGetLastError();
    if (e == cudaSuccess) e = cudaMemcpy(got, dout, sizeof got, cudaMemcpyDeviceToHost);
    if (e != cudaSuccess) { printf("CUDA error: %%s\n", cudaGetErrorString(e)); return 2; }
    int bad = 0;
    for (int i = 0; i < 8; i++) {
        printf("out[%%d] = %%08x  want %%08x%%s\n", i, got[i], want[i], got[i] == want[i] ? "" : "  <-- differs");
        bad += got[i] != want[i];
    }
    printf("%%s\n", bad ? "FAIL" : "PASS");
    return bad != 0;
}
"""


# ---------------------------------------------------------------- the fuzzer
class Fuzzer:
    def __init__(self, a):
        self.a = a; self.out = a.out; self.P = platform(); self.cfgs = self.P["configs"]
        os.makedirs(os.path.join(self.out, "findings"), exist_ok=True); os.makedirs(os.path.join(self.out, "run"), exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="cxxfuzz-"); self.t0 = time.time()
        self.logpath = os.path.join(self.out, "log.csv"); new = not os.path.exists(self.logpath)
        self.logf = open(self.logpath, "a", newline=""); self.log = csv.writer(self.logf)
        if new: self.log.writerow(LOG_COLS); self.logf.flush()
        self.kernels = 0; self.modules = 0; self.reduced_special = 0; self.triage_s = 0.0
        self.fus_seen = [0, 0]                       # kernels ptxas may fuse in, kernels
        self.ord_seen = [0, 0]                       # ordinary cases, cases, in the modules sampled for the status
        self.opts = {"kernels": a.kernels, "cases": a.cases, "specials": a.specials, "weights": {**G.PROFILES.get(a.profile, {}), **(json.loads(a.weights) if a.weights else {})},
                     "nvcc_flags": a.nvcc_flags.split() if a.nvcc_flags else [], "frontends": a.frontends == "mix"}
        self.gpu = Runner(a.cases)

    def beat(self, what):
        with open(os.path.join(self.out, "run", "heartbeat"), "w") as f: f.write(what)

    def row(self, idx, k, verdict, bucket="", bad=0, wrong="", detail=""):
        self.log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), f"{time.time() - self.t0:.1f}", self.a.seed, idx, k, verdict, bucket, bad, wrong, detail[:300]])
        self.logf.flush()

    def run_all(self, b, nk, cases):
        """{cfg: [per kernel: tuples or status]} for every build that assembled."""
        return {c: self.gpu.run(img, nk, cases) for c, img in b["cubins"].items()}

    def evaluate(self, body, cases, configs, nvflags=None):
        """One kernel alone: (severity or None, {cfg: bad cases}, outs, flags, src, ptx)."""
        nvf = self.opts["nvcc_flags"] if nvflags is None else nvflags; src = G.module([body])
        if list(nvf)[:1] == ["clang"] and not defined_everywhere(src, cases, 1, self.tmp)[0]: return None, {}, {}, None, src, None
        b = build(src, self.tmp, configs, nvf)
        if b["ptx"] is None or configs[0] not in b["cubins"]: return None, {}, {}, None, src, None
        res = self.run_all(b, 1, cases); outs = {c: r[0] for c, r in res.items()}
        bad, status = compare(outs, configs); drop_fused(bad, fusable(b["ptx"]).get(0, True))
        if not bad or reads_undefined(b["ptx"]): return None, {}, outs, None, src, b["ptx"]
        fl = host_flags(src, cases, 1, self.tmp)
        flags = fl[0] if fl else b"\1" * len(cases); drop_undefined(bad, flags)
        if not bad: return None, {}, outs, flags, src, b["ptx"]
        return severity(bad, outs, outs[configs[0]], flags), bad, outs, flags, src, b["ptx"]

    def known(self, ptx, cases, configs, cfg, flags, releases=()):
        """Name of the known bug that explains this single-kernel hit, or None. releases: every release with a wrong optimised build."""
        ok = known_rules(releases)
        # last: two known bugs in one kernel. Only the rules that rewrite one exact pattern, so a new bug is not hidden with them.
        narrow = [(n_, r_) for n_, r_ in ok if n_ not in BROAD and _rewrite(ptx, r_) != ptx]
        if len(narrow) > 1:
            ok.append(("+".join(n_ for n_, _ in narrow), lambda *x: next((o for o in (r_(*x) for _, r_ in narrow) if o is not None), None)))
        for name, rule in ok:
            new = _rewrite(ptx, rule)
            if new == ptx: continue
            imgs = {c: assemble(new, c, self.tmp)[1] for c in configs}
            if not all(imgs.values()): continue
            outs = {c: self.gpu.run(img, 1, cases)[0] for c, img in imgs.items()}
            bad, _ = compare(outs, configs); drop_fused(bad, fusable(new).get(0, True))
            if flags: drop_undefined(bad, flags)
            if cfg not in bad and isinstance(outs[configs[0]], list) and isinstance(outs[cfg], list): return name
        return None

    def module_known(self, r, k, cfg, flags, rule):
        """A kernel that is wrong only inside its module: is it correct once the rule has rewritten the module (the cause is in a function shared with other kernels)?"""
        ptx = r["build"]["ptx"]; new = _rewrite(ptx, rule); configs = [self.cfgs[0], cfg]; nk = len(r["bodies"])
        if new == ptx: return False
        imgs = {c: assemble(new, c, self.tmp)[1] for c in configs}
        if not all(imgs.values()): return False
        outs = {c: self.gpu.run(img, nk, r["cases"]) for c, img in imgs.items()}
        if not all(isinstance(o, list) and isinstance(o[k], list) for o in outs.values()): return False
        outs = {c: o[k] for c, o in outs.items()}; bad, _ = compare(outs, configs); drop_fused(bad, fusable(new).get(k, True))
        if flags: drop_undefined(bad, flags)
        return cfg not in bad

    def handle(self, r):
        idx = r["idx"]; self.beat(f"module {idx}"); b = r["build"]; nk = len(r["bodies"]); cases = r["cases"]
        if b["ptx"] is None:
            if b["err"] == "nvcc timeout" and r["src"]:      # nvcc itself hung on this source: not a ptxas bug, but worth keeping
                self.save_raw("NVCC-TIMEOUT", r, {"nvcc": self.P["nvcc_version"], "seconds": NVCC_TIMEOUT}); return self.row(idx, "", "nvcc-timeout", "NVCC-TIMEOUT")
            return self.row(idx, "", "gen-error", detail=b["err"])
        open(os.path.join(self.out, "run", "current.cu"), "w").write(r["src"])
        broken = {c: s for c, s in b["status"].items() if s != "ok" and not s.startswith("n/a")}
        if broken:
            self.save_raw("PTXAS-" + ("CRASH" if any("CRASH" in s for s in broken.values()) else "TIMEOUT"), r, {"status": {cname(c): s for c, s in broken.items()}})
            self.row(idx, "", "ptxas-failed", "PTXAS", wrong=" ".join(cname(c) for c in broken), detail=str(sorted(set(broken.values()))))
        skipped = {c: s for c, s in b["status"].items() if s.startswith("n/a")}
        if skipped: self.row(idx, "", "not-compared", wrong=" ".join(cname(c) for c in skipped), detail=str(sorted(set(skipped.values()))))
        if self.cfgs[0] not in b["cubins"]: return self.row(idx, "", "nobuild", detail=str(b["status"].get(self.cfgs[0])))
        res = self.run_all(b, nk, cases); self.modules += 1; self.kernels += nk; flags = None; hits = 0; fmad = 0; undef = 0; fus = fusable(b["ptx"]); unset = reads_undefined(b["ptx"]); apx = approx(b["ptx"]); self.fus_seen[0] += sum(fus.values()); self.fus_seen[1] += nk
        if idx % 20 == 0:                      # sample: how many runs are ordinary
            flags = host_flags(r["src"], cases, nk, self.tmp)
            if flags: self.ord_seen[0] += sum(f.count(0) for f in flags); self.ord_seen[1] += nk * len(cases)
        for k in range(nk):
            outs = {c: res[c][k] for c in res}
            bad, status = compare(outs, self.cfgs)
            if "FAULT" in status.values():
                self.save_raw("GPU-FAULT", r, {"kernel": k, "status": {cname(c): s for c, s in status.items()}}); hits += 1
                self.row(idx, k, "gpu-fault", "GPU-FAULT", wrong=" ".join(cname(c) for c, s in status.items() if s == "FAULT")); break
            if bad: fmad += bool(drop_fused(bad, fus.get(k, True)))
            if not bad or k in unset: continue
            if flags is None: flags = host_flags(r["src"], cases, nk, self.tmp)
            fl = flags[k] if flags else b"\1" * len(cases); drop_undefined(bad, fl)
            if not bad: undef += 1; continue
            sev = severity(bad, outs, outs[self.cfgs[0]], fl)
            if sev == "payload": self.row(idx, k, "payload", "nan-payload", sum(map(len, bad.values())), " ".join(cname(c) for c in bad)); continue
            hits += 1; t = time.time()
            try: bucket, detail = self.triage(r, k, sev, bad, outs, fl)
            except Exception as e: bucket, detail = "TRIAGE-ERROR", f"{type(e).__name__}: {e}"; self.save_raw(bucket, r, {"kernel": k, "error": detail})
            self.triage_s += time.time() - t
            self.row(idx, k, "known" if bucket.startswith("known-") else "hit", bucket, max(map(len, bad.values())), " ".join(cname(c) for c in bad), detail)
        self.row(idx, "", "module", bad=hits, detail=f"kernels={nk} fused={fmad} undefined={undef}")

    # ---- triage
    def triage(self, r, k, sev, bad, outs, flags):
        P = self.P; cases = r["cases"]; body = r["bodies"][k]; ref_cfg = self.cfgs[0]
        cfg = min(bad, key=lambda c: (c[0] != P["new"], not c[2], -c[1]))        # prefer the newest release's default build
        configs = [ref_cfg, cfg] + ([(cfg[0], cfg[1], 0)] if cfg[2] else [])
        who = {c[0] for c in bad if c[1] > 0}
        other = next((c for c in sorted(bad, key=lambda c: (c[2], -c[1])) if c[0] != cfg[0] and c[1] > 0), None)   # a second release that is wrong too
        if other: configs.append(other)
        nvf = r["flags"]; s0, bad0, outs0, fl0, src0, ptx0 = self.evaluate(body, cases, configs, nvf)
        info = {"nvcc_flags": " ".join(nvf), "seed": self.a.seed, "module": r["idx"], "kernel": k, "severity": sev, "wrong_builds": {cname(c): len(d) for c, d in bad.items()},
                "nvcc": P["nvcc_version"], "gpu": P["gpu"], "reproduces_alone": s0 == sev}
        if s0 is not None and cfg in bad0: sev = s0          # judged on the builds of this triage only
        if s0 != sev:
            # only wrong next to the other kernels of its module: keep the whole module
            rules = [] if self.a.no_known else known_rules(who)
            for name, rule in sorted(rules, key=lambda x: x[0] not in ("approx-fold", "const-fold")):
                if name in BROAD and name != "const-fold": continue
                if self.module_known(r, k, cfg, flags, rule):
                    bucket = "known-" + name; self.save_raw(bucket, r, info); return bucket, f"inside its module only; correct when the module is rewritten to hide {name}"
            bucket = f"{sev}-only-inside-module"; self.save_raw(bucket, r, info); return bucket, "does not reproduce as a single kernel"
        name = None if self.a.no_known else self.known(ptx0, cases, configs, cfg, fl0, who)
        if name:
            bucket = f"known-{name}"; self.save_raw(bucket, r, info); return bucket, f"correct when the PTX is rewritten to hide {name}"
        want_reduce = not self.a.no_reduce and (sev == "SEVERE" or self.reduced_special < REDUCE_SPECIAL)
        kmin, tests = body, 0
        if want_reduce:
            if sev != "SEVERE": self.reduced_special += 1
            def interesting(v):
                self.beat(f"module {r['idx']}")
                s, b, *_ = self.evaluate(v, cases, configs, nvf)
                return s == sev and cfg in b and (other is None or other in b)
            kmin, tests = reduce(body, interesting, self.a.reduce_budget)
        s1, bad1, outs1, fl1, src1, ptx1 = self.evaluate(kmin, cases, configs, nvf)
        name = None if self.a.no_known or not ptx1 or not s1 else self.known(ptx1, cases, configs, cfg, fl1, {c[0] for c in bad1 if c[1] > 0})
        if name:        # reduction slid onto a known bug
            bucket = f"known-{name}"; self.save_raw(bucket, r, info); return bucket, f"after reduction: correct when the PTX is rewritten to hide {name}"
        info["reduce_tests"] = tests
        where = "O0-of-older-release" if not who else "both-releases" if len(who) > 1 else "newest" if P["new"] in who else "older"
        if who and all(c[2] for c in bad if c[1] > 0): where += "-default-build-only"
        bucket = (f"{sev}-{where}-{signature(kmin)}" if want_reduce else f"{sev}-unreduced-{where}")[:110]
        self.save(bucket, r, k, info, kmin, src1, ptx1, cfg, bad1.get(cfg, []), outs1, fl1, cases)
        return bucket, f"primary={cname(cfg)} reduce_tests={tests}" + (f" nvcc={' '.join(nvf)}" if nvf else "")

    def save_raw(self, bucket, r, info):
        d = os.path.join(self.out, "findings", re.sub(r"[^\w.+-]", "_", bucket), "examples"); os.makedirs(d, exist_ok=True)
        if len(os.listdir(d)) >= 2 * EXAMPLES: return
        tag = f"seed{self.a.seed}-m{r['idx']}"
        open(os.path.join(d, tag + ".cu"), "w").write(r["src"]); json.dump(info, open(os.path.join(d, tag + ".json"), "w"), indent=1, default=str)
        json.dump(r["cases"], open(os.path.join(d, tag + ".cases.json"), "w"))

    def save(self, bucket, r, k, info, kmin, src, ptx, cfg, badcases, outs, flags, cases):
        d = os.path.join(self.out, "findings", re.sub(r"[^\w.+-]", "_", bucket)); ex = os.path.join(d, "examples"); os.makedirs(ex, exist_ok=True)
        tag = f"seed{self.a.seed}-m{r['idx']}-k{k}"
        if len(os.listdir(ex)) < 3 * EXAMPLES:
            open(os.path.join(ex, tag + ".original.cu"), "w").write(G.module([r["bodies"][k]])); open(os.path.join(ex, tag + ".reduced.cu"), "w").write(src)
            json.dump(info, open(os.path.join(ex, tag + ".json"), "w"), indent=1, default=str)
        if os.path.exists(os.path.join(d, "repro.cu")) or not badcases: return
        ref = outs[self.cfgs[0]]; ordinary = [t for t in badcases if not flags[t]]; t = (ordinary or badcases)[0]
        h = lambda ws: ", ".join(f"0x{w:08x}" for w in ws)
        body = G.body_text(0, kmin).replace("DEV void", "__device__ void", 1)
        prelude = re.sub(r"#ifdef __CUDACC__\n(.*?)#else\n.*?#endif\n", r"\1", G.PRELUDE, flags=re.S)
        # the same flags the module was built with: nvcc_ptx targets the GPU unless the front end names an -arch
        fl = list(r["flags"]); own = [x for x in fl if x.startswith("-arch=")]; arch = own[-1][6:] if own else self.P["gpu"]
        if fl[:1] == ["clang"]:
            cc = [self.P["clang"], "-x", "cuda", f"--cuda-path={self.P['cuda']}", f"--cuda-gpu-arch={arch}", *fl[1:]]; o0 = ["-Xcuda-ptxas", "-O0"]
            link = [f"-L{self.P['cuda']}/lib64", "-lcudart", "-lstdc++", "-lm"]
        else:
            cc = [self.P["nvcc"], f"-arch={arch}", *[x for x in fl if x not in own]]; o0 = ["-Xptxas", "-O0"]; link = []
        show = lambda c: " ".join([os.path.basename(c[0])] + c[1:])
        open(os.path.join(d, "repro.cu"), "w").write(STANDALONE % {"cc": show(cc + link), "cc0": show(cc + o0 + link), "seed": self.a.seed, "idx": r["idx"], "k": k, "wrong": cname(cfg), "prelude": prelude,
                                                                   "body": body, "in": h(cases[t]), "want": h(ref[t])})
        open(os.path.join(d, "kernel.ptx"), "w").write(ptx or "")
        lines = [f"bucket: {bucket}", f"found: seed {self.a.seed} module {r['idx']} kernel {k}; {fe_name(r['flags'])}, GPU {self.P['gpu']}", "",
                 f"{cname(cfg)}: {len(badcases)} of {len(cases)} inputs differ from {cname(self.cfgs[0])}; {len(ordinary)} of them ran on ordinary numbers only", ""]
        for u in (ordinary or badcases)[:8]:
            lines += [f"in   [{h(cases[u])}]{'' if not flags[u] else '   (this run met a NaN, infinity, subnormal or -0.0)'}", f"want [{h(ref[u])}]", f"got  [{h(outs[cfg][u])}]", ""]
        # the standalone program goes through the installed nvcc and its own ptxas
        st = {}
        for name, extra in (("default", []), ("-Xptxas -O0", o0)):
            exe = os.path.join(self.tmp, "repro")
            b = subprocess.run([cc[0], "-w", *cc[1:], *extra, os.path.join(d, "repro.cu"), "-o", exe, *link], capture_output=True, text=True)
            if b.returncode: st[name] = "did not link (clang-linker-wrapper is missing)" if "linker" in b.stderr and cc[0] == self.P["clang"] else "did not build"; continue
            try: st[name] = (subprocess.run([exe], capture_output=True, text=True, timeout=60).stdout.strip().splitlines() or ["no output"])[-1]
            except Exception as e: st[name] = type(e).__name__
        lines += [f"repro.cu with {show(cc)}: -> {st['default']};  with ptxas -O0 -> {st['-Xptxas -O0']}",
                  "(FAIL and PASS at -O0 is a self-contained reproducer. Anything else: assemble kernel.ptx with the ptxas named above.)"]
        open(os.path.join(d, "table.txt"), "w").write("\n".join(lines) + "\n")
        info["standalone"] = st; json.dump(info, open(os.path.join(d, "info.json"), "w"), indent=1, default=str)
        try:
            import ptxdiff
            for c in (self.cfgs[0], cfg):
                s, img = assemble(ptx, c, self.tmp); path = os.path.join(self.tmp, "s.cubin")
                if img: open(path, "wb").write(img); open(os.path.join(d, f"sass.O{c[1]}.txt"), "w").write(f"// ptxas {cname(c)}\n" + ptxdiff.sass(path) + "\n")
        except Exception: pass

    # ---- status and main loop
    def status(self):
        rows = list(csv.DictReader(open(self.logpath))); b = collections.Counter(r["bucket"] for r in rows if r["verdict"] == "hit")
        v = collections.Counter(r["verdict"] for r in rows); el = time.time() - self.t0; first = {}
        for r in rows:
            if r["verdict"] == "hit" and r["bucket"] not in first: first[r["bucket"]] = r
        kn = collections.Counter(r["bucket"][6:] for r in rows if r["verdict"] == "known")
        fm = sum(int(m[1]) for r in rows if r["verdict"] == "module" for m in [re.search(r"fused=(\d+)", r["detail"])] if m)
        P = self.P
        L = ["# cxxfuzz status", "", f"Updated {time.strftime('%Y-%m-%d %H:%M:%S')}.", "",
             f"- GPU {P['gpu']}, nvcc {P['nvcc_version']}, ptxas {P['new']}" + (f" and {P['old']}" if P["old"] else ""),
             f"- modules in log.csv (all sessions): {v['module']}",
             f"- this session: {self.kernels} kernels x {self.a.cases} inputs in {el / 60:.1f} min = {self.kernels / max(el, 1) * 60:.0f} kernels per minute ({self.triage_s / max(el, 1) * 100:.0f}% of the time in triage)",
             f"- runs on ordinary numbers only (sampled): {100 * self.ord_seen[0] / max(self.ord_seen[1], 1):.0f}%",
             f"- kernels where ptxas may fuse a multiply-add, so only the strict builds are judged: {100 * self.fus_seen[0] / max(self.fus_seen[1], 1):.0f}%",
             f"- other rows: nvcc-timeout {v['nvcc-timeout']} (sources in findings/NVCC-TIMEOUT), gen-error {v['gen-error']}, nobuild {v['nobuild']}, ptxas-failed {v['ptxas-failed']}, not-compared {v['not-compared']} (a release could not assemble the module), gpu-fault {v['gpu-fault']}, nan-payload {v['payload']}, kernels whose default build differs where fusing is possible {fm}", "",
             "- hits explained by a bug already in this repository, not listed below: " + (", ".join(f"{k} {n}" for k, n in sorted(kn.items())) or "none"), "",
             "| bucket | hits | first hit (module, kernel) |", "|---|---|---|"]
        for k, n in sorted(b.items(), key=lambda x: (not x[0].startswith("SEVERE"), -x[1])): L.append(f"| {k} | {n} | {first[k]['module']}, {first[k]['kernel']} |")
        L += ["", "SEVERE: wrong on an input whose whole run was ordinary numbers. Look at these first.",
              "special: wrong only on runs that met a NaN, an infinity, a subnormal or a -0.0."]
        open(os.path.join(self.out, "STATUS.md"), "w").write("\n".join(L) + "\n")

    def loop(self):
        a = self.a; done = -1
        for r in csv.DictReader(open(self.logpath)):
            if r["seed"] == str(a.seed) and r["module"].isdigit(): done = max(done, int(r["module"]))
        idx = done + 1; deadline = self.t0 + a.minutes * 60 if a.minutes else float("inf"); last = idx + a.count if a.count else None
        with ProcessPoolExecutor(a.jobs, mp_context=multiprocessing.get_context("forkserver")) as ex:
            pending = collections.deque(); next_status = time.time() + 60
            try:
                while True:
                    while len(pending) < 2 * a.jobs and time.time() < deadline and (last is None or idx < last):
                        pending.append(ex.submit(work, (a.seed, idx, self.opts))); idx += 1
                    if not pending: break
                    self.handle(pending.popleft().result())
                    if time.time() > next_status: self.status(); next_status = time.time() + 60
                    if time.time() > deadline:
                        for f in pending: f.cancel()
                        break
            finally:
                self.status(); shutil.rmtree(self.tmp, ignore_errors=True)


def selfcheck(a):
    """The NaN-compare fold (NVIDIA bug 7347323) must be found, and must be classed as special, not SEVERE."""
    a.cases = 64; f = Fuzzer(a)
    body = [("s", "f0 = CK(f0 * f0);"), ("if", "(!(f0 >= 0.0f))", [("s", "f0 = 0.0f;")], [])]
    cases = make_cases(random.Random(1), 63) + [(0x7FC00000, 0, 0, 0, 0, 0, 0, 0)]
    sev, bad, outs, flags, src, ptx = f.evaluate(body, cases, f.cfgs)
    print(f"known bug: severity={sev}, wrong builds: {', '.join(cname(c) + ' (' + str(len(d)) + ' cases)' for c, d in bad.items()) or 'none'}")
    ok = sev == "special" and bad and all(d == [63] for d in bad.values())
    clean = [("s", "f1 = CK(f0 * f1 + f2);"), ("s", "i0 = (i0 * 3) ^ (int)(u0 >> 2);")]
    sev2, bad2, *_ = f.evaluate(clean, cases, f.cfgs)
    print(f"plain kernel: {'no difference' if sev2 is None else 'DIFFERS: ' + str(sev2)}")
    fl = host_flags(G.module([clean]), cases, 1, f.tmp)
    print(f"host: {fl[0].count(0)} of {len(cases)} runs ordinary (the NaN case must not be: {'ok' if fl[0][63] else 'WRONG'})")
    ok = ok and sev2 is None and fl[0][63] == 1 and fl[0].count(0) > 32
    # the known-bug filter: each bug is named, a variant that is a different expression is not
    tests = [("mul-or", [("s", "u0 = ((u0 | 3u) * (u1 | 3u)) | 3u;")]), ("cvt-round-trip", [("s", "u0 = (unsigned)(float)(unsigned)ceilf(CK(fabsf(f0)));")]), (None, body)]
    for want, b in tests:
        cfgs = [f.cfgs[0], f.cfgs[1], (f.cfgs[1][0], f.cfgs[1][1], 0)]
        s3, bad3, o3, fl3, src3, ptx3 = f.evaluate(b, cases, cfgs)
        got = f.known(ptx3, cases, cfgs, cfgs[1], fl3) if s3 else "no difference"
        print(f"known-bug filter: {want}: {'ok' if got == want else 'WRONG, got ' + str(got)}"); ok = ok and got == want
    print("selfcheck", "passed" if ok else "FAILED"); return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=30, help="0 = run until stopped"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(HERE, "runs", "default")); ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--kernels", type=int, default=16, help="kernels per module"); ap.add_argument("--cases", type=int, default=256, help="inputs per kernel")
    ap.add_argument("--specials", type=float, default=0.0, help="chance that a float input is a NaN, infinity, subnormal or -0.0")
    ap.add_argument("--profile", choices=sorted(G.PROFILES), help="a preset of weights: bits = integer expressions with known bits")
    ap.add_argument("--weights", help='JSON overriding cxxgen.WEIGHTS, e.g. \'{"transc": 4, "for": 8}\''); ap.add_argument("--nvcc-flags", default="", help='extra nvcc flags, e.g. "--use_fast_math"')
    ap.add_argument("--frontends", choices=["mix", "default"], default="mix", help="mix: each module is compiled with one of several nvcc targets and front-end optimisation levels")
    ap.add_argument("--count", type=int, default=0, help="run exactly this many modules"); ap.add_argument("--no-reduce", action="store_true"); ap.add_argument("--no-known", action="store_true", help="do not set aside hits that a known bug explains"); ap.add_argument("--reduce-budget", type=int, default=250)
    ap.add_argument("--selfcheck", action="store_true"); ap.add_argument("--platform", action="store_true"); ap.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(); a.out = os.path.abspath(a.out)
    P = platform()
    if a.platform:
        print(f"GPU {P['gpu']}; nvcc {P['nvcc_version']} ({P['nvcc']})")
        for c in P["configs"]: print(f"  ptxas {cname(c):28} {P['paths'][c[0]]}  target {P['arch_of'][c[0]][0]}")
        return
    if a.selfcheck: a.out = tempfile.mkdtemp(prefix="cxxfuzz-selfcheck-"); sys.exit(selfcheck(a))
    if a.child: Fuzzer(a).loop(); return
    # supervisor: restart the worker loop if a miscompiled kernel hangs the GPU or kills the process
    os.makedirs(os.path.join(a.out, "run"), exist_ok=True); hb = os.path.join(a.out, "run", "heartbeat")
    end = time.time() + a.minutes * 60 if a.minutes else float("inf"); child = None
    def stop(*_):
        if child and child.poll() is None: child.terminate()
        sys.exit(130)
    signal.signal(signal.SIGINT, stop); signal.signal(signal.SIGTERM, stop)
    stuck = 0
    while stuck < 5:                       # give up after five restarts in a row that made no progress
        left = (end - time.time()) / 60
        if left <= 0: break
        argv = [sys.executable, os.path.abspath(__file__), "--child"] + [x for x in sys.argv[1:] if x != "--child"]
        if a.minutes and not a.count: argv += ["--minutes", f"{left:.3f}"]
        open(hb, "w").write("start"); child = subprocess.Popen(argv)
        while child.poll() is None:
            time.sleep(2)
            if time.time() - os.path.getmtime(hb) > 300:
                what = open(hb).read(); child.kill(); child.wait(); m = re.search(r"\d+", what)
                cur = os.path.join(a.out, "run", "current.cu")
                if m and os.path.exists(cur):
                    d = os.path.join(a.out, "findings", "HANG", "examples"); os.makedirs(d, exist_ok=True)
                    if len(os.listdir(d)) < 10: shutil.copy(cur, os.path.join(d, f"seed{a.seed}-m{m[0]}.cu"))
                with open(os.path.join(a.out, "log.csv"), "a", newline="") as f:
                    csv.writer(f).writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "", a.seed, m[0] if m else "", "", "hang", "HANG", 0, "", "no progress for 300 s; worker killed"])
                print(f"cxxfuzz: no progress for 300 s at '{what}', restarting", file=sys.stderr); break
        if child.returncode == 0 or a.count: break
        stuck = 0 if re.search(r"\d", open(hb).read()) else stuck + 1
        if child.returncode not in (None, -9):
            what = open(hb).read(); m = re.search(r"\d+", what)
            with open(os.path.join(a.out, "log.csv"), "a", newline="") as f:
                csv.writer(f).writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), "", a.seed, m[0] if m else "", "", "worker-died", "WORKER-DIED", 0, "", f"exit status {child.returncode}"])
    st = os.path.join(a.out, "STATUS.md")
    print(open(st).read() if os.path.exists(st) else "no status written")


if __name__ == "__main__": main()
