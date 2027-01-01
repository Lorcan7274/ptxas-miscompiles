#!/usr/bin/env python3
"""Tests of the oracle: every bug it has found must still be found and named, and every false alarm it once
raised must stay quiet. Needs the GPU. About two minutes.

  python3 tests.py            all tests
  python3 tests.py unpack     only the tests whose name contains "unpack"
"""
import argparse, os, random, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cxxgen as G
import cxxfuzz as F

NAN = 0x7FC00000
MEM = ("unsigned mw[16]; short ms[16]; unsigned char mb[32]; for (int q = 0; q < 32; q++) { mw[q & 15] = in[q & 7] * 2654435761u + (unsigned)q; "
       "ms[q & 15] = (short)(in[(q + 3) & 7] >> (q & 7)); mb[q] = (unsigned char)(in[(q + 5) & 7] >> (q & 24)); }")
FOLD = "for (int q = 0; q < 16; q++) { u1 = (u1 ^ mw[q]) * 16777619u + (unsigned)(int)ms[q]; i1 = (int)((unsigned)i1 * 31u + mb[q] + mb[q + 16]); }"
O0 = ["-Xcicc", "-O0"]

# (name, statements, nvcc flags, expected verdict). clean: no build differs. special: differs only on runs with a NaN, infinity,
# subnormal or -0.0. known:<rule>: differs on ordinary numbers and that rule explains it. new: differs and no rule explains it.
SOURCE = [
    # bugs
    ("nan-compare", "f0 = CK(f0 * f0); if (!(f0 >= 0.0f)) f0 = 0.0f;", [], "special"),
    ("mul-or", "u0 = ((u0 | 3u) * (u1 | 3u)) | 3u;", [], "known:mul-or"),
    ("mul-and", 'unsigned long long wt15 = ((((((unsigned long long)(u0) % ((unsigned long long)(0xffffu) | 1ull)) & 5ull) | 65536ull) + (((unsigned long long)(8u) * (unsigned long long)(u1)) >> 4)) & 31ull); u0 = ((unsigned)(((unsigned long long)((unsigned)(unsigned char)((7u + u0))) * (unsigned long long)(((((u1 * 8u + 65536u) * 31u) - 5u) << 24))) >> 32) | 31u); for (int k26 = 0; k26 < 10; k26++) { i1 = (10 ^ k26); switch ((1000u) & 3u) { case 0: for (int k28 = 0; k28 < ((1000 & 3) + 1); k28++) { i0 = (int)((((unsigned)(short)(((i0 >= k28) ? u0 : u0)) * (((((u1 * u0 + (u1 * 8u + 31u))) & 5u) == 5u ? u0 : u0) | 65536u)) ^ 5u)); } i1 = ((int)((unsigned)(5) - (unsigned)(i0)) & (65535 % ((i1 & 255) + 1))); } } switch (((unsigned)(wt15)) & 3u) { default: int c31 = 0; while (c31++ < 4 && ((wt15 / (wt15 | 1ull)) == ((((unsigned long long)(signed char)(wt15) * (unsigned long long)(0u))) >= 65536ull ? wt15 : (unsigned long long)(unsigned short)(wt15)))) { u0 = ((unsigned)(((long long)(int)((unsigned)(short)(2u)) * (long long)(int)(((u1 - 1u) * 4u + 65536u))) >> 32) & 5u); } }', ["-Xcicc", "-O1"], "known:mul-and"),
    ("mul-bits", 'u0 = ((((unsigned)((unsigned long long)(u0)) & 255u) + (unsigned)(short)(((((u1 & 127u) / 5u)) >= 127u ? u1 : (unsigned)(short)(u1)))) | 255u); u1 = ((unsigned)(((long long)(int)((u0 * u0)) * (long long)(int)((0xffffffffu << 31))) >> 32) & 127u);', ["-arch=sm_89"], "known:mul-bits"),
    ("cvt-round-trip", "u0 = (unsigned)(float)(unsigned)ceilf(CK(fabsf(f0)));", [], "known:cvt-round-trip"),
    ("unpack-hi-loop", "for (int k = 0; k < 1; k++) { u0 = 1u - ((unsigned)(((long long)(int)u1 * (long long)(int)u0) >> 32) << 2); }", O0, "known:unpack-hi-loop"),
    ("narrow-load-unpack", f"{MEM} for (int k2 = ((i1 & 3) + 1); k2 > 0; k2--) {{ ms[u0 & 15u] = (short)((int)(((u1 != (unsigned)k2) ? (long long)((int)(signed char)mb[u1 & 31u]) : (long long)i0) >> 16)); }} ms[u0 & 15u] += (short)1; {FOLD}", [], "known:narrow-load-unpack"),
    ("call-twice-product, call form", "if (f2 * f0 < 0.0f) f3 = 7.0f;", O0, "known:call-twice-product"),
    ("call-twice-product, negative constant", "u0 = (f3 * f1 > -0.75f) ? 1u : 2u;", ["-Xcicc", "-O1"], "known:call-twice-product"),
    ("call-twice-product, load form", "float fa[4] = {f0, f1, f2, f3}; float x = fa[u0 & 3u]; fa[u1 & 3u] = f2; float y = fa[u0 & 3u]; u0 = (x * y < 0.0f) ? 1u : 2u;", [], "known:call-twice-product"),
    ("call-twice-product, volatile load", "float fa[4] = {f0, f1, f2, f3}; volatile float* fv = fa; float x = fv[0]; fv[0] = 1e6f; float y = fv[0]; f2 = CK(fabsf(CK(x * y)));", ["-arch=sm_89"], "known:call-twice-product"),
    ("call-twice-product, operand assigned again", f"float fa[4] = {{f0, f1, f2, f3}}; {MEM} for (int k = 1; k <= 4; k <<= 1) {{ if ((int)ms[k & 15] < i1) break; float x = fa[u1 & 3u]; fa[u1 & 3u] = CK(fmaxf(f0, -1.0f)); float y = fa[u1 & 3u]; f0 = (CK(x * y) < -0.75f) ? f2 : f3; }}", [], "known:call-twice-product"),
    ("byte-after-select", 'unsigned ut5 = ((8u << 29) | (8u >> 3)); int c6 = 0; do { i0 = ((0u == byteof(hi16(u0), ((((unsigned)((unsigned long long)(255u) >> 32) | 16u) * hu2(ut5, 0xffffffffu)) ^ 16u))) ? ((int)((unsigned)((int)((unsigned)(i0) + (unsigned)(i1))) - (unsigned)((int)((unsigned)(i1) + (unsigned)(7)))) % (((int)((unsigned)(hi16s(i0)) - (unsigned)((i1 / ((i1 & 255) + 1)))) & 255) + 1)) : (int)((unsigned)(hi1((i0 | i0))) << (((int)(((((u0 << 2) / 7u)) >= 16u ? u0 : (u1 * 4u + 256u))) | i1) & 31))); } while (++c6 < 4 && (u1 > 255u)); u0 = (u1 & u1);', [], "known:byte-after-select"),
    ("two known bugs in one kernel", "u0 = ((u0 | 3u) * (u1 | 3u)) | 3u; if (f2 * f0 < 0.0f) f3 = 7.0f;", O0, "known:mul-or+call-twice-product"),
    # false alarms the oracle once raised
    ("approx fold of a constant", "f3 = CK(tanhf(CK((float)(-1))));", O0, "known:approx-fold"),
    ("approx fold, amplified", "float fa[4] = {f0, f1, f2, f3}; f3 = CK(fabsf(CK(tanhf(CK((float)(1u)))))); f3 = CK(CK(f3 * fa[(u1) & 3u]) - ((i0 < i1) ? f2 : 0.25f));", O0, "known:approx-fold"),
    ("fused multiply-add", "f1 = CK(f0 * f1 + f2);", [], "clean"),
    ("fused multiply-add behind calls", "f1 = CK(f0 * f1 + f2);", O0, "clean"),
    ("sign of a NaN", "f2 = CK(-(CK(f0 / f1)));", [], "clean-or-special"),
    ("clang: fused multiply-add", "f1 = CK(f0 * f1 + f2);", ["clang", "-O2"], "clean"),
    ("clang: arrays, loads and stores", f"{MEM} mw[u0 & 15u] ^= u1; ms[u1 & 15u] = (short)i0; mb[u0 & 31u] += (unsigned char)3; {FOLD}", ["clang", "-O2"], "clean"),
    ("clang: mul-or", "u0 = ((u0 | 3u) * (u1 | 3u)) | 3u;", ["clang", "-O2"], "known:mul-or"),
    ("shl32-or", 'unsigned long long w = (0ull - (unsigned long long)u1) % ((255ull >> (u1 & 63u)) | 1ull); switch ((~u0) & 3u) { case 1: f0 = (float)((int)(u0 + 1u)); case 0: w = (unsigned long long)(0xffffu & F2U(f0)) + (w << 32); } u0 = (unsigned)(w >> 32);', [], "known:shl32-or"),
    ("narrow-load-unpack, plain shift", "unsigned v = (u1 <= u0) ? u0 : (unsigned)((const unsigned char*)in)[u0 & 31u]; f3 = CK((float)(v >> 16));", [], "known:narrow-load-unpack"),
    ("clang: signed byte field to unsigned", "f0 = CK((float)((unsigned)(int)(signed char)(i1 >> 8)));", ["clang", "-O1"], "known:bfe-s8-unsigned"),
    ("signed byte field to unsigned, nvcc", "f0 = CK((float)((unsigned)(int)(signed char)(i1 >> 8)));", [], "clean"),
    ("plain integers", "i0 = (i0 * 3) ^ (int)(u0 >> 2);", [], "clean"),
    ("arrays, loads and stores", f"{MEM} mw[u0 & 15u] ^= u1; ms[u1 & 15u] = (short)i0; mb[u0 & 31u] += (unsigned char)3; {FOLD}", [], "clean"),
    ("high-half product at default flags", "u0 = 1u - ((unsigned)(((long long)(int)u1 * (long long)(int)u0) >> 32) << 2);", [], "clean"),
]

HEAD = ".version 8.7\n.target sm_120\n.address_size 64\n"
def entry(name, body, regs=".reg .b32 %r<9>; .reg .b64 %rd<9>; .reg .f32 %f<9>; .reg .pred %p<4>;"):
    return f".visible .entry {name}(.param .u64 in, .param .u64 out)\n{{\n\t{regs}\n" + "".join(f"\t{l}\n" if not l.endswith(":") else f"{l}\n" for l in body) + "\tret;\n}\n"

# (name, function, PTX, expected value)
STATIC = [
    ("volatile local memory assembles for every release", lambda p: [F.assemble(p, c, tempfile.mkdtemp(prefix="cxxfuzz-t-"))[0] for c in F.platform()["configs"] if c[1] == 3 and not c[2]],
     HEAD + entry("k0", [".local .align 4 .b8 buf[4];", "mov.u32 %r1, 5;", "st.volatile.local.u32 [buf], %r1;", "ld.volatile.local.u32 %r2, [buf];"]), ["ok"] * sum(c[1] == 3 and not c[2] for c in F.platform()["configs"])),
    ("unset register is seen", lambda p: sorted(F.reads_undefined(p)), HEAD + entry("k0", ["add.s32 %r2, %r1, 1;"]), [0]),
    ("set register is not flagged", lambda p: sorted(F.reads_undefined(p)), HEAD + entry("k0", ["mov.u32 %r1, 5;", "add.s32 %r2, %r1, 1;"]), []),
    ("brace destinations count as writes", lambda p: sorted(F.reads_undefined(p)),
     HEAD + entry("k0", ["ld.param.u64 %rd1, [in];", "mov.b64 {%r1, %r2}, %rd1;", "add.s32 %r3, %r1, %r2;"]), []),
    ("a write later in the text but earlier in the run", lambda p: sorted(F.reads_undefined(p)),
     HEAD + entry("k0", ["bra.uni L2;", "L1:", "add.s32 %r2, %r1, 1;", "bra.uni L3;", "L2:", "mov.u32 %r1, 5;", "bra.uni L1;", "L3:"]), []),
    ("a write on one path only", lambda p: sorted(F.reads_undefined(p)),
     HEAD + entry("k0", ["ld.param.u64 %rd1, [in];", "setp.eq.u64 %p1, %rd1, 0;", "@%p1 bra L1;", "mov.u32 %r1, 5;", "L1:", "add.s32 %r2, %r1, 1;"]), [0]),
    ("mul and add can fuse", lambda p: F.fusable(p).get(0), HEAD + entry("k0", ["mul.f32 %f3, %f1, %f2;", "add.f32 %f4, %f3, %f1;"]), True),
    ("no float multiply, nothing to fuse", lambda p: F.fusable(p).get(0), HEAD + entry("k0", ["add.f32 %f4, %f3, %f1;"]), False),
    ("a rounding mode stops fusing", lambda p: F.fusable(p).get(0), HEAD + entry("k0", ["mul.rn.f32 %f3, %f1, %f2;", "add.rn.f32 %f4, %f3, %f1;"]), False),
    ("the word callseq in a comment is not a call", lambda p: F.fusable(p).get(0), HEAD + entry("k0", ["{ // callseq 0, 0", "}", "add.s32 %r2, 1, 1;"]), False),
    ("approx instruction is found", lambda p: sorted(F.approx(p)), HEAD + entry("k0", ["ex2.approx.ftz.f32 %f2, %f1;"]), [0]),
    ("no approx instruction", lambda p: sorted(F.approx(p)), HEAD + entry("k0", ["mul.f32 %f2, %f1, %f1;"]), []),
    ("a NaN that differs only in its sign is not severe", lambda p: F.severity({"c": [0]}, {"c": [(0xFFFFFFFF, 0, 0, 0, 0, 0, 0, 0)]}, [(0x7FFFFFFF, 0, 0, 0, 0, 0, 0, 0)], bytes([0])), "", "payload"),
    ("a wrong integer on an ordinary run is severe", lambda p: F.severity({"c": [0]}, {"c": [(0, 0, 0, 0, 0, 0, 0, 1)]}, [(0, 0, 0, 0, 0, 0, 0, 2)], bytes([0])), "", "SEVERE"),
    ("a wrong integer on a special run is special", lambda p: F.severity({"c": [0]}, {"c": [(0, 0, 0, 0, 0, 0, 0, 1)]}, [(0, 0, 0, 0, 0, 0, 0, 2)], bytes([1])), "", "special"),
]


def verdict(fz, code, flags, cases):
    P = fz.P; cfgs = [(P["new"], 0, 0), (P["new"], 3, 1), (P["new"], 3, 0)]
    s, bad, outs, hf, src, ptx = fz.evaluate([("s", code)], cases, cfgs, flags)
    if ptx is None: return "did not build"
    if s is None: return "clean"
    if s != "SEVERE": return "special"
    name = fz.known(ptx, cases, cfgs, next(c for c in cfgs[1:] if c in bad), hf, {P["new"]})
    return f"known:{name}" if name else "new"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("only", nargs="?", default="")
    o = ap.parse_args(); fails = 0; n = 0
    for name, fn, ptx, want in STATIC:
        if o.only not in name: continue
        got = fn(ptx); n += 1; fails += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} {name}" + ("" if got == want else f": expected {want}, got {got}"))
    if any(o.only in c[0] for c in SOURCE):
        tmp = tempfile.mkdtemp(prefix="cxxfuzz-t-")
        a = argparse.Namespace(out=tmp, kernels=16, cases=256, specials=0, profile=None, weights=None, nvcc_flags="", frontends="mix", seed=1, no_known=False, no_reduce=True, reduce_budget=0)
        fz = F.Fuzzer(a); cases = F.make_cases(random.Random(4), 248) + [(NAN, 0, 0, 0, 0, 0, 0, 0), (0, NAN, 0, 0, 1, 2, 3, 4)] * 4
        for name, code, flags, want in SOURCE:
            if o.only not in name: continue
            got = verdict(fz, code, flags, cases); n += 1; ok = got == want or (want == "clean-or-special" and got in ("clean", "special")); fails += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f": expected {want}, got {got}"))
    print(f"{n - fails} of {n} passed"); return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
