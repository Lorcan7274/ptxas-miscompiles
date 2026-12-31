#!/usr/bin/env python3
"""exhaust: run a generated kernel on every 32-bit input and compare ptxas -O3 with -O0.

cxxfuzz tries 256 inputs per kernel, so it cannot see a bug that needs one input in a million. Here all
eight kernel inputs are computed from one 32-bit number x, and the kernel runs for every x. Each GPU
thread covers 256 values of x and stores one checksum of the results; where the checksums of two builds
differ, that block is run again one x per thread to get the inputs and outputs.

    python3 exhaust.py --minutes 60 --out runs/exhaust

All builds use -fmad=false, so a fused multiply-add is never the difference. A difference is checked on
the host: inputs whose run is undefined in C++ are dropped, and the rest are SEVERE when the run met only
ordinary numbers. Differences explained by a bug cxxfuzz already knows are set aside like there.
"""
import argparse, csv, ctypes, json, os, random, re, shutil, struct, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import cxxgen as G
import cxxfuzz as F

PER, THREADS = 256, 1 << 20            # values of x per thread, threads per launch
WEIGHTS = {"bits": 6, "float": 0.3, "transc": 0, "double": 1, "int64": 3, "longloop": 0}

WRAP = r"""
DEV void feed(unsigned x, unsigned* in) {
    in[0] = f2bits((float)(int)(x >> 16) * 0.5f - 1000.0f); in[1] = f2bits((float)(x & 255u) + 0.5f);
    in[2] = f2bits((float)(int)((x >> 8) & 1023u) - 512.0f); in[3] = f2bits(1.0f + (float)(x & 15u));
    in[4] = x; in[5] = x * 0x9E3779B1u; in[6] = x ^ (x >> 15); in[7] = x >> 3;
}
#ifdef __CUDACC__
extern "C" __global__ void k0(unsigned base, unsigned per, unsigned* sums, unsigned* dump) {
    unsigned t = blockIdx.x * blockDim.x + threadIdx.x, acc = 0;
    for (unsigned j = 0; j < per; j++) {
        unsigned x = base + t * per + j, in[8], out[8], h = x;
        feed(x, in); body0(in, out);
        for (int q = 0; q < 8; q++) {
            unsigned w = out[q];
            if (q < 4 && (w & 0x7fffffffu) > 0x7f800000u) w = 0x7fc00000u;      // any NaN counts as the same NaN
            h = (h ^ w) * 16777619u;
            if (dump) dump[t * 8 + q] = w;
        }
        acc += h;
    }
    sums[t] = acc;
}
#else
extern "C" int run1(unsigned x, unsigned* in, unsigned* out) { special = 0; feed(x, in); body0(in, out); return special; }
#endif
"""


class Gpu:
    def __init__(self):
        import ptxdiff
        self.g = ptxdiff.Gpu(); self.g.open(PER * 8 * 4, THREADS * 4); self.c = self.g.c

    def load(self, cubin):
        mod, fn = ctypes.c_void_p(), ctypes.c_void_p()
        if self.c.cuModuleLoadData(ctypes.byref(mod), cubin) != 0: return None
        if self.c.cuModuleGetFunction(ctypes.byref(fn), mod, b"k0") != 0: self.c.cuModuleUnload(mod); return None
        return mod, fn

    def launch(self, fn, base, per, threads, dump):
        """Returns the checksums (bytes), or the outputs of `threads` values of x when dump is set; None after a fault."""
        g, c = self.g, self.c
        a, b, s, d = ctypes.c_uint32(base), ctypes.c_uint32(per), ctypes.c_uint64(g.dout.value), ctypes.c_uint64(g.din.value if dump else 0)
        args = (ctypes.c_void_p * 4)(*[ctypes.addressof(v) for v in (a, b, s, d)])
        r = c.cuLaunchKernel(fn, threads // 256, 1, 1, 256, 1, 1, 0, None, args, None) or c.cuCtxSynchronize()
        if r != 0: g.reset(); return None
        n = threads * 8 * 4 if dump else threads * 4; buf = ctypes.create_string_buffer(n)
        g.ck(c.cuMemcpyDtoH_v2(buf, g.din if dump else g.dout, n), "DtoH"); return buf.raw


def host(src, tmp):
    cu, so = os.path.join(tmp, "h.cpp"), os.path.join(tmp, f"h{time.time_ns()}.so"); open(cu, "w").write(src)
    if subprocess.run(["g++", "-x", "c++", "-O0", "-fwrapv", "-ffp-contract=off", "-shared", "-fPIC", "-w", cu, "-o", so], capture_output=True).returncode: return None
    return ctypes.CDLL(so)


def one(gpu, P, tmp, seed, i, a):
    """One kernel. Returns (verdict, detail dict)."""
    rng = random.Random(f"{seed}/ex/{i}"); body = G.gen(rng, {**WEIGHTS, **(json.loads(a.weights) if a.weights else {})})
    fe = [x for x in F.frontends() if x[0][:1] != ("clang",)]      # not Clang: its undefined kernels can loop for ever, and 2^32 inputs cannot be checked first
    flags = list(rng.choices([f for f, w in fe], [w for f, w in fe])[0])
    src = f"// exhaust seed {seed} kernel {i}" + f", {F.fe_name(flags)}" + G.PRELUDE + G.body_text(0, body) + WRAP
    ptx, err = F.nvcc_ptx(src, tmp, flags)
    if ptx is None: return "gen-error", {"err": err}
    if F.reads_undefined(ptx): return "undefined", {}
    cfgs = [(P["new"], 0, 0), (P["new"], 3, 0)] + ([(P["old"], 3, 0)] if P["old"] else [])
    loaded = []
    def fns(text):
        out = {}
        for c in cfgs:
            st, img = F.assemble(text, c, tmp); f = gpu.load(img) if img else None
            if f: out[c] = f; loaded.append(f[0])
        return out
    try: return check(gpu, tmp, a, src, ptx, flags, cfgs, fns)
    except Fault:
        loaded.clear(); return "gpu-fault", {}          # the context was reset: the modules went with it
    finally:
        for m in loaded: gpu.c.cuModuleUnload(m)


class Fault(Exception): pass


def check(gpu, tmp, a, src, ptx, flags, cfgs, fns):
    def launch(fn, base, per, threads, dump):
        r = gpu.launch(fn, base, per, threads, dump)
        if r is None: raise Fault()
        return r
    mods = fns(ptx); ref = cfgs[0]
    if ref not in mods or len(mods) < 2: return "nobuild", {}
    t = time.time(); launch(mods[ref][1], 0, PER, THREADS, False)
    probe = time.time() - t; launches = (1 << a.bits) // (PER * THREADS)
    if probe * launches * len(mods) > a.budget: return "slow", {"probe_s": round(probe, 3)}
    apx = F.approx(ptx); close = lambda x, y: all(p == q or (i < 4 and (p ^ q) < 0x80000000 and abs(p - q) <= 64) for i, (p, q) in enumerate(zip(x, y)))
    lib = None; rows = []; differing = set(); examined = 0; kinds = {"undefined": 0, "approx": 0, "rerun-agreed": 0}
    pick = []; seen = 0; rng = random.Random(0)           # up to 256 differing blocks, drawn evenly from the whole range
    for L in range(launches):
        base = L * PER * THREADS; sums = {c: launch(m[1], base, PER, THREADS, False) for c, m in mods.items()}
        for c in cfgs[1:]:
            if c not in sums or sums[c] == sums[ref]: continue
            r0v, r1v = memoryview(sums[ref]).cast("I"), memoryview(sums[c]).cast("I")
            for t in range(THREADS):
                if r0v[t] == r1v[t]: continue
                differing.add(L * THREADS + t); seen += 1
                if len(pick) < 256: pick.append((L, t, c))
                elif rng.randrange(seen) < 256: pick[rng.randrange(256)] = (L, t, c)
    for L, t, c in sorted(pick):
        if len(rows) >= 16: break
        examined += 1; b2 = (L * PER * THREADS + t * PER) & 0xFFFFFFFF
        r0, r1 = launch(mods[ref][1], b2, 1, PER, True), launch(mods[c][1], b2, 1, PER, True); hit = False
        for j in range(PER):
            w, g_ = struct.unpack_from("<8I", r0, j * 32), struct.unpack_from("<8I", r1, j * 32)
            if w == g_: continue
            hit = True
            if lib is None:
                lib = host(src, tmp)
                if lib is None: return "host-failed", {"blocks": len(differing), "src": src, "ptx": ptx, "rows": []}
            hin, hout = (ctypes.c_uint32 * 8)(), (ctypes.c_uint32 * 8)(); fl = lib.run1(ctypes.c_uint32(b2 + j), hin, hout)
            if fl & 2: kinds["undefined"] += 1; continue
            if len(rows) < 16: rows.append({"x": b2 + j, "build": F.cname(c), "cfg": c, "special": bool(fl & 1), "in": list(hin), "want": list(w), "got": list(g_), "host": list(hout)})
        if not hit: kinds["rerun-agreed"] += 1
    blocks = len(differing)
    if not blocks: return "same", {"probe_s": round(probe, 3)}
    d = {"blocks": blocks, "examined": examined, **kinds, "nvcc_flags": " ".join(flags)}
    if not rows:
        if kinds["rerun-agreed"]: return "unexamined", {**d, "src": src, "ptx": ptx, "rows": []}     # keep it for a look by hand
        if examined < blocks: return "undefined-sampled", d      # 256 blocks from all over the range, every differing row undefined in C++
        return ("approx" if kinds["approx"] and not kinds["undefined"] else "undefined"), d
    sev = "SEVERE" if any(not r["special"] for r in rows) else "special"
    # a known bug: every block that gave a row agrees once the PTX is rewritten to hide it
    who = {r["cfg"][0] for r in rows}; ver = lambda v: tuple(int(n) for n in re.findall(r"\d+", v)); name = None
    for kn, rule, since in F.KNOWN:
        if since and any(ver(v) < since for v in who): continue
        new = F._rewrite(ptx, rule)
        if new == ptx: continue
        m2 = fns(new)
        if ref not in m2 or any(r["cfg"] not in m2 for r in rows): continue
        if all(launch(m2[ref][1], b2, 1, PER, True) == launch(m2[c][1], b2, 1, PER, True) for b2, c in {(r["x"] & ~(PER - 1), r["cfg"]) for r in rows}): name = kn; break
    if not name and who == {F.platform()["old"]}: sev += "-older"       # the newest release is right on every input
    for r in rows: del r["cfg"]
    share = blocks * 1.0 / ((1 << a.bits) // PER)
    return (f"known-{name}" if name else sev), {**d, "share_of_blocks": share, "rare": share < 1e-3, "rows": rows, "src": src, "ptx": ptx}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=30, help="0 = run until stopped"); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(HERE, "runs", "exhaust")); ap.add_argument("--count", type=int, default=0)
    ap.add_argument("--bits", type=int, default=32, help="inputs per kernel = 2^bits (28 to 32)")
    ap.add_argument("--budget", type=float, default=90, help="skip a kernel whose full run would take longer than this many seconds")
    ap.add_argument("--weights", help="JSON overriding the generator weights")
    a = ap.parse_args(); a.bits = max(28, min(32, a.bits)); P = F.platform(); os.makedirs(os.path.join(a.out, "findings"), exist_ok=True)
    logp = os.path.join(a.out, "log.csv"); new = not os.path.exists(logp); done = -1
    if not new: done = max([int(r["kernel"]) for r in csv.DictReader(open(logp)) if r["seed"] == str(a.seed)] or [-1])
    logf = open(logp, "a", newline=""); log = csv.writer(logf)
    if new: log.writerow(["utc", "seed", "kernel", "verdict", "seconds", "blocks", "detail"])
    gpu = Gpu(); tmp = tempfile.mkdtemp(prefix="exhaust-"); t0 = time.time(); i = done + 1; n = 0; tally = {}
    try:
        while (not a.minutes or time.time() - t0 < a.minutes * 60) and (not a.count or n < a.count):
            t = time.time()
            try: v, d = one(gpu, P, tmp, a.seed, i, a)
            except Exception as e: v, d = "error", {"err": f"{type(e).__name__}: {e}"}
            if "rows" in d:
                dd = os.path.join(a.out, "findings", f"{v}-seed{a.seed}-k{i}"); os.makedirs(dd, exist_ok=True)
                open(os.path.join(dd, "kernel.cu"), "w").write(d.pop("src")); open(os.path.join(dd, "kernel.ptx"), "w").write(d.pop("ptx"))
                json.dump(d, open(os.path.join(dd, "info.json"), "w"), indent=1)
            log.writerow([time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), a.seed, i, v, f"{time.time() - t:.1f}", d.get("blocks", 0),
                          json.dumps({k: d[k] for k in d if k not in ("rows",)})[:300]]); logf.flush()
            tally[v] = tally.get(v, 0) + 1; i += 1; n += 1
            open(os.path.join(a.out, "STATUS.md"), "w").write(
                f"# exhaust status\n\nUpdated {time.strftime('%Y-%m-%d %H:%M:%S')}. {n} kernels in {(time.time() - t0) / 60:.1f} min, 2^{a.bits} inputs each for the ones marked same.\n\n"
                + "\n".join(f"- {k}: {c}" for k, c in sorted(tally.items())) + "\n\nsame: every input agreed. slow: skipped, over the time budget. unexamined: differences that were not all looked at; check by hand. Findings are in findings/.\n")
    finally: shutil.rmtree(tmp, ignore_errors=True)
    print(open(os.path.join(a.out, "STATUS.md")).read())


if __name__ == "__main__": main()
