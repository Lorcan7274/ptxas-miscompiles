"""cxxgen: random CUDA C++ kernels made of ordinary code: float and integer arithmetic, casts, compares,
branches, loops, small arrays, math calls. One source builds for the GPU (nvcc) and for the host (g++).

gen(rng, weights) -> body: a list of nodes
    ("s", "text;")                      one statement
    ("b", "head", [nodes], "tail")      head { nodes } tail      (loops, switch, bare blocks)
    ("if", "cond", [nodes], [nodes])    if (cond) { } else { }
module(bodies) -> source text with kernels k0, k1, ... and, on the host, run().

Every kernel reads NIN words (4 floats, 2 ints, 2 unsigned) and writes NOUT words (4 floats, 4 integers).
Nothing in a body is undefined in C++ for any input: divisors are never zero, shift counts and array
indexes are masked, signed arithmetic that could overflow is done unsigned, and float-to-integer conversions go through F2I/F2U/D2L.
On the host every float result passes through CK(), which records whether the run met a NaN, an
infinity, a subnormal or a negative zero. A run that met none of them is called ordinary.
The host also marks runs that negate INT_MIN or convert an out-of-range float to an integer, which C++
leaves undefined (flag 2); those are not compared.
"""
NIN, NOUT = 8, 8
OUT_KINDS = "ffffiiii"
CT = {"f": "float", "i": "int", "u": "unsigned", "d": "double", "l": "long long", "w": "unsigned long long"}

WEIGHTS = {
    # statements
    "assign": 12, "decl": 5, "if": 5, "for": 3, "while": 1, "switch": 1, "arrw": 2, "brk": 1,
    # how often the wider types and the math library appear
    "double": 2, "int64": 2, "transc": 1, "array": 3,
    # memory: local arrays of 8-, 16- and 32-bit elements and the input words, indexed by loop counters (chance = mem / 10)
    "mem": 3, "memw": 4,
    # loops: do-while, and the chance that a loop runs up to 63 times instead of up to 8
    "dowhile": 1, "longloop": 0.3,
    # calls to small functions that are not inlined, and values split or joined through memory (chance = (call + pun) / 40 per expression)
    "call": 2, "pun": 2,
    # two reads of one array element with a write between them, through a second pointer, a byte view or a volatile pointer
    "alias": 2,
    # integer expressions whose low or high bits are known, combined and then tested with a constant (0 = off)
    "bits": 0,
    # scales how often a statement computes a float
    "float": 1,
}
PROFILES = {"bits": {"bits": 14, "float": 0.3, "int64": 5, "double": 1, "transc": 0},
            "old": {"call": 0, "pun": 0, "alias": 0}}      # the generator as it was before calls, punning and aliasing
KBCONST = [1, 2, 3, 3, 4, 5, 6, 7, 7, 8, 12, 15, 16, 24, 31, 63, 127, 255, 256, 0xff00, 0xffff, 0x10000, 0x7fffffff]
SFX = {"i": "", "u": "u", "l": "ll", "w": "ull"}

FCONST = ["0.0f", "1.0f", "2.0f", "0.5f", "-1.0f", "3.0f", "10.0f", "0.25f", "1.5f", "100.0f", "0.1f", "-2.5f",
          "1e-3f", "255.0f", "3.14159274f", "1e6f", "7.0f", "0.75f"]
ICONST = ["0", "1", "2", "3", "-1", "4", "5", "7", "8", "10", "16", "31", "32", "100", "255", "256", "1000", "-7", "65535"]
UCONST = ["0u", "1u", "2u", "3u", "7u", "8u", "31u", "255u", "0xffffu", "1000u", "0x80000000u", "0xffffffffu", "0x55555555u"]

PRELUDE = r"""
#include <math.h>
#include <string.h>
#define NIN 8
#define NOUT 8
#ifdef __CUDACC__
#define DEV static __device__ __forceinline__
#define CK(x) (x)
#define CKD(x) (x)
#define F2I(x) ((int)(x))
#define F2U(x) ((unsigned)(x))
#define D2L(x) ((long long)(x))
#define INEG(x) (-(x))
#define IABS(x) ((x) < 0 ? -(x) : (x))
DEV float bits2f(unsigned u) { return __uint_as_float(u); }
DEV unsigned f2bits(float f) { return __float_as_uint(f); }
#else
#define DEV static inline
static int special;
DEV float CK(float x) { if (x != x || isinf(x) || (x != 0 && fabsf(x) < 1.17549435e-38f) || (x == 0 && signbit(x))) special |= 1; return x; }
DEV double CKD(double x) { if (x != x || isinf(x) || (x != 0 && fabs(x) < 2.2250738585072014e-308) || (x == 0 && signbit(x))) special |= 1; return x; }
DEV int F2I(float x) { if (!(x > -2147483648.0f && x < 2147483648.0f)) { special |= 2; return 0; } return (int)x; }
DEV unsigned F2U(float x) { if (!(x > -1.0f && x < 4294967296.0f)) { special |= 2; return 0; } return (unsigned)x; }
DEV long long D2L(double x) { if (!(x > -9.2e18 && x < 9.2e18)) { special |= 2; return 0; } return (long long)x; }
DEV int INEG(int x) { if (x == (int)0x80000000) special |= 2; return -x; }      // -INT_MIN is undefined in C++
DEV int IABS(int x) { return x < 0 ? INEG(x) : x; }
DEV float bits2f(unsigned u) { float f; memcpy(&f, &u, 4); return f; }
DEV unsigned f2bits(float f) { unsigned u; memcpy(&u, &f, 4); return u; }
#endif
#ifdef __CUDACC__
#define NOINL static __device__ __noinline__
#else
#define NOINL static __attribute__((noinline))
#endif
// functions the compiler has to call
NOINL float hf1(float x) { return CK(x + 1.0f); }
NOINL float hf2(float x, float y) { return CK(CK(x * y) - x); }
NOINL float hfsel(const float* p, unsigned i) { return p[i & 3u]; }
NOINL int hi1(int x) { return (int)((unsigned)x * 3u) ^ 5; }
NOINL unsigned hu2(unsigned a, unsigned b) { return (a | 3u) + (b >> 1); }
NOINL unsigned long long hw1(unsigned long long a) { return (a << 7) ^ (a >> 3); }
NOINL void hput(unsigned* p, unsigned i, unsigned v) { p[i & 15u] = v; }
NOINL void hputf(float* p, unsigned i, float v) { p[i & 3u] = v; }
// a value taken apart and put together through memory
DEV unsigned hi16(unsigned v) { unsigned short h[2]; memcpy(h, &v, 4); return h[1]; }
DEV unsigned lo16(unsigned v) { unsigned short h[2]; memcpy(h, &v, 4); return h[0]; }
DEV int hi16s(int v) { short h[2]; memcpy(h, &v, 4); return h[1]; }
DEV unsigned byteof(unsigned v, unsigned k) { unsigned char b[4]; memcpy(b, &v, 4); return b[k & 3u]; }
DEV int sbyteof(int v, unsigned k) { signed char b[4]; memcpy(b, &v, 4); return b[k & 3u]; }
DEV unsigned hi32(unsigned long long v) { unsigned h[2]; memcpy(h, &v, 8); return h[1]; }
DEV unsigned lo32(unsigned long long v) { unsigned h[2]; memcpy(h, &v, 8); return h[0]; }
DEV unsigned long long join32(unsigned lo, unsigned hi) { unsigned h[2] = {lo, hi}; unsigned long long v; memcpy(&v, h, 8); return v; }
DEV unsigned join16(unsigned lo, unsigned hi) { unsigned short h[2] = {(unsigned short)lo, (unsigned short)hi}; unsigned v; memcpy(&v, h, 4); return v; }
"""


class Gen:
    def __init__(self, rng, weights=None):
        self.r = rng; self.w = dict(WEIGHTS); self.w.update(weights or {})
        self.scopes = [{t: [] for t in CT}]; self.ro = []; self.n = 0; self.loops = 0; self.arrays = False; self.mem = False
        self.scopes[0].update(f=["f0", "f1", "f2", "f3"], i=["i0", "i1"], u=["u0", "u1"])
        self.kc = rng.sample(KBCONST, 3) if self.w["bits"] else []   # a kernel reuses a few constants, so that masks can line up

    # ---- operands
    def pool(self, t, assignable=False):
        v = [x for s in self.scopes for x in s[t]]
        return v if assignable or t != "i" else v + self.ro
    def var(self, t, assignable=False):
        p = self.pool(t, assignable)
        if not p: return None
        return p[-1 - min(int(self.r.expovariate(0.5)), len(p) - 1)] if self.r.random() < 0.5 else self.r.choice(p)
    def idx(self, mask):
        """An index below mask + 1, usually made from a loop counter."""
        r = self.r
        if self.ro and r.random() < 0.7:
            v = r.choice(self.ro); k = r.choice(["", " + 1", " + 2", " * 2", " * 3 + 1", "i0", " - 1"])
            return f"((unsigned){v} + (unsigned)i0) & {mask}u" if k == "i0" else f"({v}{k}) & {mask}"
        return f"({self.var('u')}) & {mask}u"
    def mload(self, t):
        if t == "u": return self.r.choice([f"mw[{self.idx(15)}]", f"(unsigned)mb[{self.idx(31)}]", f"in[{self.idx(7)}]", f"(unsigned)((const unsigned char*)in)[{self.idx(31)}]"])
        return self.r.choice([f"(int)ms[{self.idx(15)}]", f"(int)mb[{self.idx(31)}]", f"(int)(signed char)mb[{self.idx(31)}]", f"(int)mw[{self.idx(15)}]"])
    def leaf(self, t):
        r = self.r; v = self.var(t)
        if self.mem and t in "iu" and r.random() < 0.2: return self.mload(t)
        if t == "f":
            if self.arrays and r.random() < 0.1: return f"fa[({self.leaf('u')}) & 3u]"
            return v if r.random() < 0.75 else r.choice(FCONST)
        if t == "i":
            if self.arrays and r.random() < 0.1: return f"ia[({self.leaf('u')}) & 3u]"
            return v if r.random() < 0.7 else r.choice(ICONST)
        if t == "u": return v if r.random() < 0.7 else r.choice(UCONST)
        if v and r.random() < 0.7: return v
        return {"d": lambda: f"(double)({self.leaf('f')})", "l": lambda: f"(long long)({self.leaf('i')})",
                "w": lambda: f"(unsigned long long)({self.leaf('u')})"}[t]()
    def pick(self, table):
        names = [n for n, w in table if w > 0]
        return self.r.choices(names, [w for n, w in table if w > 0])[0]

    # ---- expressions: ex(type, depth) -> text
    def helper(self, t, d):
        """A call to a function that is not inlined, or a value split or joined through memory."""
        r = self.r; e = lambda x: self.ex(x, d); c = self.w["call"]; p = self.w["pun"]
        tab = {"f": [(lambda: f"hf1({e('f')})", c), (lambda: f"hf2({e('f')}, {e('f')})", c), (lambda: f"hfsel(fa, {e('u')})", c if self.arrays else 0),
                     (lambda: f"CK((float)(sbyteof({e('i')}, {e('u')})))", p)],
               "i": [(lambda: f"hi1({e('i')})", 2 * c), (lambda: f"hi16s({e('i')})", p), (lambda: f"sbyteof({e('i')}, {e('u')})", p),
                     (lambda: f"hi16s((int)(signed char)mb[{self.idx(31)}])", p / 20 if self.mem else 0)],      # rare: this is narrow-load-unpack, already known
               "u": [(lambda: f"hu2({e('u')}, {e('u')})", 2 * c), (lambda: f"hi16({e('u')})", p), (lambda: f"lo16({e('u')})", p / 2), (lambda: f"byteof({e('u')}, {e('u')})", p),
                     (lambda: f"hi32({e('w')})", p), (lambda: f"lo32({e('w')})", p / 2), (lambda: f"join16({e('u')}, {e('u')})", p)],
               "w": [(lambda: f"hw1({e('w')})", 2 * c), (lambda: f"join32({e('u')}, {e('u')})", 2 * p)]}[t]
        tab = [(f, w) for f, w in tab if w > 0]
        return r.choices([f for f, w in tab], [w for f, w in tab])[0]() if tab else None

    def ex(self, t, d):
        hw = self.w["call"] + self.w["pun"]
        if d > 0 and hw and t in "fiuw" and self.r.random() < hw / 40:
            h = self.helper(t, d - 1)
            if h: return h
        if d <= 0 or self.r.random() < 0.2: return self.leaf(t)
        return getattr(self, "ex_" + t)(d - 1)

    def ex_f(self, d):
        r = self.r; e = self.ex; w = self.w
        k = self.pick([("bin", 12), ("neg", 2), ("un", 5), ("fn2", 4), ("fma", 2), ("ci", 4), ("cu", 2), ("cd", w["double"]),
                       ("tern", 5), ("transc", w["transc"])])
        if k == "bin": return f"CK({e('f', d)} {r.choice('++-**/')} {e('f', d)})"
        if k == "neg": return f"CK(-({e('f', d)}))"
        if k == "un":
            f = r.choice(["fabsf", "fabsf", "sqrtf", "floorf", "ceilf", "truncf", "rintf", "roundf"])
            return f"CK(sqrtf(fabsf({e('f', d)})))" if f == "sqrtf" and r.random() < 0.7 else f"CK({f}({e('f', d)}))"
        if k == "fn2": return f"CK({r.choice(['fminf', 'fmaxf', 'fminf', 'fmaxf', 'copysignf', 'fmodf'])}({e('f', d)}, {e('f', d)}))"
        if k == "fma": return f"CK(fmaf({e('f', d)}, {e('f', d)}, {e('f', d)}))"
        if k == "ci": return f"CK((float)({e('i', d)}))"
        if k == "cu": return f"CK((float)({e('u', d)}))"
        if k == "cd": return f"CK((float)({e('d', d)}))"
        if k == "tern": return f"({self.cond(d)} ? {e('f', d)} : {e('f', d)})"
        f = r.choice(["sinf", "cosf", "expf", "logf", "tanhf", "atanf", "exp2f", "log2f", "cbrtf", "powf", "atan2f", "hypotf"])
        if f in ("powf", "atan2f", "hypotf"): return f"CK({f}({e('f', d)}, {e('f', d)}))"
        return f"CK({f}({e('f', d)}))"

    def kb(self, t, d):
        """Known bits: operands with fixed low or high bits, combined, then an operation that depends on those bits."""
        r = self.r; W = 32 if t in "iu" else 64; x = lambda: self.ex(t, min(d, 1)); U = {"i": "unsigned", "l": "unsigned long long"}.get(t)
        if U:
            # signed: the arithmetic is done unsigned, the sign shows in the casts and right shifts around it
            return f"({CT[t]})({self.kb('u' if t == 'i' else 'w', d)} >> {r.choice([0, 0, 1, 8])})" if r.random() < 0.5 else f"(({CT[t]})({self.kb('u' if t == 'i' else 'w', d)}) >> {r.choice([1, 3, 8, W - 1])})"
        C = lambda: f"{r.choice(self.kc)}{SFX[t]}"; n = lambda: r.choice([1, 2, 3, 4, 8, 16, W - 8, W - 1])
        def mk():
            k = r.randrange(8)
            if k == 0: return f"({x()} | {C()})"
            if k == 1: return f"({x()} & {C()})"
            if k == 2: return f"({x()} << {n()})"
            if k == 3: return f"({x()} * {r.choice([2, 4, 8, 16])}{SFX[t]} + {C()})"
            if k == 4: return f"({x()} >> {n()})"
            if k == 5: return f"(({x()} & {C()}) | {C()})"
            if k == 6: return f"({CT[t]})({r.choice(['unsigned char', 'unsigned short', 'signed char', 'short'])})({x()})"
            return x()
        k = r.randrange(9)
        if k == 6 and W == 32: c = f"(unsigned)(((unsigned long long)({mk()}) * (unsigned long long)({mk()})) >> 32)"
        elif k == 7 and W == 32: c = f"(unsigned)(((long long)(int)({mk()}) * (long long)(int)({mk()})) >> 32)"
        elif k >= 6: c = f"({mk()} {r.choice('/%')} {r.choice([3, 5, 7, 10, 100, 255, 1000])}{SFX[t]})"
        else: c = (f"({mk()} * {mk()})" if k < 2 else f"({mk()} + {mk()})" if k == 2 else f"({mk()} - {mk()})" if k == 3
                   else f"({mk()} * {mk()} + {mk()})" if k == 4 else f"({mk()} * {C()})")
        k = r.randrange(10)
        if k < 3: return f"({c} | {C()})"
        if k == 3: return f"({c} & {C()})"
        if k == 4: return f"({c} ^ {C()})"
        if k == 5: return f"({c} {r.choice('+-')} {C()})"
        if k == 6: return f"({c} {r.choice(['<<', '>>'])} {n()})"
        if k == 7: return f"((({c}) & {C()}) == {C()} ? {x()} : {x()})"
        if k == 8: return f"(({c} | {C()}) {r.choice('+-*')} {x()})"
        return f"(({c}) {r.choice(['<', '>=', '=='])} {C()} ? {x()} : {mk()})"

    def ex_i(self, d):
        r = self.r; e = self.ex
        k = self.pick([("arith", 10), ("bit", 6), ("shift", 4), ("div", 3), ("neg", 1), ("not", 1), ("f2i", 4), ("u2i", 2),
                       ("tern", 4), ("cmp", 3), ("abs", 1), ("l2i", self.w["int64"]), ("kb", self.w["bits"])])
        if k == "kb": return f"(int)({self.kb('u', d)})" if r.random() < 0.7 else self.kb("i", d)
        if k == "arith": return f"(int)((unsigned)({e('i', d)}) {r.choice('++-*')} (unsigned)({e('i', d)}))"
        if k == "bit": return f"({e('i', d)} {r.choice('&|^')} {e('i', d)})"
        if k == "shift":
            if r.random() < 0.5: return f"(int)((unsigned)({e('i', d)}) << ({e('i', d)} & 31))"
            return f"({e('i', d)} >> ({e('i', d)} & 31))"
        if k == "div": return f"({e('i', d)} {r.choice('/%')} (({e('i', d)} & 255) + 1))"
        if k == "neg": return f"INEG({e('i', d)})"
        if k == "not": return f"(~{e('i', d)})"
        if k == "f2i": return f"F2I({e('f', d)})"
        if k == "u2i": return f"(int)({e('u', d)})"
        if k == "tern": return f"({self.cond(d)} ? {e('i', d)} : {e('i', d)})"
        if k == "cmp": return f"({self.cond(d)} ? 1 : 0)"
        if k == "abs": return f"IABS({e('i', d)})"
        return f"(int)({e('l', d)}{r.choice(['', ' >> 32', ' >> 16'])})"

    def ex_u(self, d):
        r = self.r; e = self.ex
        k = self.pick([("arith", 8), ("bit", 8), ("shift", 5), ("div", 3), ("i2u", 3), ("f2u", 2), ("tern", 3), ("rot", 2),
                       ("not", 1), ("w2u", self.w["int64"]), ("kb", self.w["bits"])])
        if k == "kb": return self.kb("u", d)
        if k == "arith": return f"({e('u', d)} {r.choice('++-*')} {e('u', d)})"
        if k == "bit": return f"({e('u', d)} {r.choice('&|^')} {e('u', d)})"
        if k == "shift": return f"({e('u', d)} {r.choice(['<<', '>>'])} ({e('u', d)} & 31u))"
        if k == "div": return f"({e('u', d)} {r.choice('/%')} ({e('u', d)} | 1u))"
        if k == "i2u": return f"(unsigned)({e('i', d)})"
        if k == "f2u": return f"F2U({e('f', d)})"
        if k == "tern": return f"({self.cond(d)} ? {e('u', d)} : {e('u', d)})"
        if k == "rot":
            a = self.leaf("u"); n = r.randint(1, 31); return f"(({a} << {n}) | ({a} >> {32 - n}))"
        if k == "not": return f"(~{e('u', d)})"
        return f"(unsigned)({e('w', d)}{r.choice(['', ' >> 32', ' >> 7'])})"

    def ex_d(self, d):
        r = self.r; e = self.ex
        k = self.pick([("bin", 8), ("cf", 4), ("ci", 2), ("un", 3), ("tern", 2)])
        if k == "bin": return f"CKD({e('d', d)} {r.choice('++-**/')} {e('d', d)})"
        if k == "cf": return f"(double)({e('f', d)})"
        if k == "ci": return f"(double)({e('i', d)})"
        if k == "un": return self._dun(d)
        return f"({self.cond(d)} ? {e('d', d)} : {e('d', d)})"
    def _dun(self, d):
        f = self.r.choice(["fabs", "floor", "sqrtabs"]); a = self.ex("d", d)
        return f"CKD(sqrt(fabs({a})))" if f == "sqrtabs" else f"CKD({f}({a}))"

    def ex_l(self, d):
        r = self.r; e = self.ex
        k = self.pick([("ci", 4), ("arith", 6), ("wide", 4), ("shift", 3), ("tern", 2), ("div", 2), ("d2l", self.w["double"]), ("bit", 2), ("kb", self.w["bits"] / 4)])
        if k == "kb": return f"(long long)({self.kb('w', d)})" if r.random() < 0.7 else self.kb("l", d)
        if k == "ci": return f"(long long)({e('i', d)})"
        if k == "arith": return f"(long long)((unsigned long long)({e('l', d)}) {r.choice('++-*')} (unsigned long long)({e('l', d)}))"
        if k == "wide": return f"((long long)({e('i', d)}) * (long long)({e('i', d)}))"
        if k == "shift":
            if r.random() < 0.5: return f"(long long)((unsigned long long)({e('l', d)}) << ({e('i', d)} & 63))"
            return f"({e('l', d)} >> ({e('i', d)} & 63))"
        if k == "tern": return f"({self.cond(d)} ? {e('l', d)} : {e('l', d)})"
        if k == "div": return f"({e('l', d)} {r.choice('/%')} ((long long)({e('i', d)} & 0xffff) + 1))"
        if k == "d2l": return f"D2L({e('d', d)})"
        return f"({e('l', d)} {r.choice('&|^')} {e('l', d)})"

    def ex_w(self, d):
        r = self.r; e = self.ex
        k = self.pick([("cu", 4), ("arith", 6), ("wide", 4), ("shift", 3), ("tern", 2), ("div", 2), ("bit", 3), ("kb", self.w["bits"] / 4)])
        if k == "kb": return self.kb("w", d)
        if k == "cu": return f"(unsigned long long)({e('u', d)})"
        if k == "arith": return f"({e('w', d)} {r.choice('++-*')} {e('w', d)})"
        if k == "wide": return f"((unsigned long long)({e('u', d)}) * (unsigned long long)({e('u', d)}))"
        if k == "shift": return f"({e('w', d)} {r.choice(['<<', '>>'])} ({e('u', d)} & 63u))"
        if k == "tern": return f"({self.cond(d)} ? {e('w', d)} : {e('w', d)})"
        if k == "div": return f"({e('w', d)} {r.choice('/%')} ({e('w', d)} | 1ull))"
        return f"({e('w', d)} {r.choice('&|^')} {e('w', d)})"

    def cond(self, d):
        r = self.r; w = self.w
        k = self.pick([("f", 6), ("i", 5), ("u", 3), ("d", w["double"] * 0.5), ("l", w["int64"] * 0.5), ("w", w["int64"] * 0.5),
                       ("not", 1), ("and", 2), ("or", 2), ("bit", 2)])
        if k in CT: return f"({self.ex(k, d)} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {self.ex(k, d)})"
        if d <= 0: return f"({self.leaf('i')} < {self.leaf('i')})"
        if k == "not": return f"(!{self.cond(d - 1)})"
        if k == "and": return f"({self.cond(d - 1)} && {self.cond(d - 1)})"
        if k == "or": return f"({self.cond(d - 1)} || {self.cond(d - 1)})"
        return f"(({self.ex('u', d)} & {r.choice(['1u', '2u', '4u', '0x80u', '0x80000000u'])}) != 0u)"

    # ---- statements
    def block(self, n, depth):
        self.scopes.append({t: [] for t in CT})
        out = [self.stmt(depth) for _ in range(n)]
        self.scopes.pop(); return out

    def stmt(self, depth):
        r = self.r; w = self.w; nested = depth < 3
        k = self.pick([("assign", w["assign"]), ("decl", w["decl"]), ("if", w["if"] if nested else 0),
                       ("for", w["for"] if nested and self.loops < 2 else 0), ("while", w["while"] if nested and self.loops < 2 else 0),
                       ("switch", w["switch"] if nested else 0), ("arrw", w["arrw"] if self.arrays else 0), ("brk", w["brk"] if self.loops else 0),
                       ("memw", w["memw"] if self.mem else 0), ("alias", w["alias"] if self.mem or self.arrays else 0), ("dowhile", w["dowhile"] if nested and self.loops < 2 else 0)])
        D = r.randint(1, 4)
        if k == "assign":
            t = self.pick([("f", 6 * w["float"]), ("i", 3), ("u", 3), ("d", 2 if self.pool("d") else 0), ("l", 2 if self.pool("l") else 0), ("w", 2 if self.pool("w") else 0)])
            return ("s", f"{self.var(t, True)} = {self.ex(t, D)};")
        if k == "decl":
            t = self.pick([("f", 4 * w["float"]), ("i", 3), ("u", 3), ("d", w["double"]), ("l", w["int64"]), ("w", w["int64"])])
            self.n += 1; name = f"{t}t{self.n}"; text = f"{CT[t]} {name} = {self.ex(t, D)};"
            self.scopes[-1][t].append(name); return ("s", text)
        if k == "if":
            c = self.cond(r.randint(0, 2)); then = self.block(r.randint(1, 3), depth + 1)
            return ("if", c, then, self.block(r.randint(1, 2), depth + 1) if r.random() < 0.4 else [])
        if k == "for":
            self.n += 1; v = f"k{self.n}"
            if r.random() < w["longloop"]: bound = r.choice([str(r.randint(9, 40)), f"(int)({self.leaf('u')} & 63u)", f"(({self.leaf('i')} & 15) + 5)"])
            else: bound = r.choice([str(r.randint(1, 8)), f"(int)({self.leaf('u')} & 7u)", f"(({self.leaf('i')} & 3) + 1)"])
            head = self.pick([(f"for (int {v} = 0; {v} < {bound}; {v}++)", 6), (f"for (int {v} = {bound}; {v} > 0; {v}--)", 2),
                              (f"for (int {v} = 0; {v} < {bound}; {v} += 2)", 1), (f"for (int {v} = 1; {v} <= {bound}; {v} <<= 1)", 1)])
            self.ro.append(v); self.loops += 1; body = self.block(r.randint(1, 4), depth + 1); self.loops -= 1; self.ro.pop()
            return ("b", head, body, "")
        if k == "while":
            self.n += 1; v = f"c{self.n}"; c = self.cond(r.randint(0, 1))
            self.loops += 1; body = self.block(r.randint(1, 3), depth + 1); self.loops -= 1
            return ("b", "", [("s", f"int {v} = 0;"), ("b", f"while ({v}++ < {r.randint(2, 6)} && {c})", body, "")], "")
        if k == "dowhile":
            self.n += 1; v = f"c{self.n}"; c = self.cond(r.randint(0, 1)); n = r.randint(9, 40) if r.random() < w["longloop"] else r.randint(2, 6)
            self.loops += 1; body = self.block(r.randint(1, 3), depth + 1); self.loops -= 1
            return ("b", "", [("s", f"int {v} = 0;"), ("b", "do", body, f" while (++{v} < {n} && {c});")], "")
        if k == "alias":
            self.n += 2; x, y = f"x{self.n - 1}", f"x{self.n}"
            if self.arrays and (not self.mem or r.random() < 0.5):
                # floats: two reads of fa[i] with a write to fa[j] between them
                i, j = f"({self.leaf('u')}) & 3u", f"({self.leaf('u')}) & 3u"; v = self.ex("f", D)
                wr = r.choice([f"fq[{j}] = {v};", f"fa[{j}] = {v};", f"hputf(fa, {j}, {v});", f"fv[{j}] = {v};"])
                rd = "fv" if "fv[" in wr or r.random() < 0.2 else r.choice(["fa", "fq"]); c = r.choice(["0.0f", "-0.75f", "0.5f", "-1e-3f"])
                use = r.choice([f"{self.var('f', True)} = (CK({x} * {y}) {r.choice(['<', '>=', '>', '<='])} {c}) ? {self.leaf('f')} : {self.leaf('f')};",
                                f"{self.var('f', True)} = CK(fabsf(CK({x} * {y})));", f"{self.var('f', True)} = CK({x} - {y});", f"{self.var('f', True)} = CK(fminf({x}, {y}));",
                                f"{self.var('u', True)} = ({x} == {y}) ? {self.leaf('u')} : {self.leaf('u')};", f"{self.var('f', True)} = CK(CK({x} * {y}) + {self.leaf('f')});"])
                return ("s", f"{{ float* fq = fa; volatile float* fv = fa; float {x} = {rd}[{i}]; {wr} float {y} = {rd}[{i}]; {use} }}")
            # integers: a word read, a write that covers part of it or may be the same element, the word read again
            i = self.idx(15); v = self.ex("u", D)
            wr = r.choice([f"((unsigned char*)mw)[{self.idx(63)}] = (unsigned char)({v});", f"mw[{self.idx(15)}] = {v};", f"hput(mw, {self.leaf('u')}, {v});", f"wv[{self.idx(15)}] = {v};",
                           f"{{ unsigned short h = (unsigned short)({v}); memcpy((unsigned char*)mw + (({self.leaf('u')}) & 62u), &h, 2); }}",
                           f"mw[{i}] {r.choice(['+=', '^=', '|=', '<<='])} ({v}) & 31u;"])
            rd = "wv" if "wv[" in wr or r.random() < 0.2 else "mw"; o = r.choice(["-", "^", "+", "*", "&", "|"])
            use = r.choice([f"{self.var('u', True)} = {x} {o} {y};", f"{self.var('u', True)} = ({x} {r.choice(['==', '!=', '<', '>='])} {y}) ? {self.leaf('u')} : {self.leaf('u')};",
                            f"{self.var('i', True)} = (int)({x} {o} {y}) >> {r.randint(1, 31)};", f"mw[{self.idx(15)}] = {x} {o} {y};"])
            return ("s", f"{{ volatile unsigned* wv = mw; unsigned {x} = {rd}[{i}]; {wr} unsigned {y} = {rd}[{i}]; {use} }}")
        if k == "memw":
            c = r.randrange(4); op = r.choice(["=", "=", "+=", "^="])
            if c == 0: return ("s", f"mb[{self.idx(31)}] {op} (unsigned char)({self.ex('u', D)});")
            if c == 1: return ("s", f"ms[{self.idx(15)}] {op} (short)({self.ex('i', D)});")
            if c == 2: return ("s", f"mw[{self.idx(15)}] {op} {self.ex('u', D)};")
            return ("s", f"mw[{self.idx(15)}] = mw[{self.idx(15)}] {r.choice('+^*')} {self.mload('u')};")
        if k == "switch":
            sel = f"({self.ex('u', 1)}) & 3u"; body = []
            for case in r.sample(["case 0:", "case 1:", "case 2:", "default:"], r.randint(2, 4)):
                body += [("s", case), ("b", "", self.block(r.randint(1, 2), depth + 1), "")]
                if r.random() < 0.8: body.append(("s", "break;"))
            return ("b", f"switch ({sel})", body, "")
        if k == "arrw":
            t = r.choice("fi"); return ("s", f"{t}a[({self.ex('u', 1)}) & 3u] = {self.ex(t, D)};")
        return ("s", f"if ({self.cond(1)}) {r.choice(['break', 'continue'])};")


def gen(rng, weights=None):
    """One kernel body. The first node declares the arrays when the kernel uses them."""
    g = Gen(rng, weights)
    body = []
    if rng.random() < g.w["array"] / 10:
        g.arrays = True; body.append(("s", "float fa[4] = {f0, f1, f2, f3}; int ia[4] = {i0, i1, 3, -5};"))
    if rng.random() < g.w["mem"] / 10:
        g.mem = True       # one node, so that reduction cannot remove the initialisation alone
        body.append(("s", "unsigned mw[16]; short ms[16]; unsigned char mb[32]; for (int q = 0; q < 32; q++) { mw[q & 15] = in[q & 7] * 2654435761u + (unsigned)q; "
                          "ms[q & 15] = (short)(in[(q + 3) & 7] >> (q & 7)); mb[q] = (unsigned char)(in[(q + 5) & 7] >> (q & 24)); }"))
    for _ in range(rng.choice([rng.randint(2, 6)] * 5 + [rng.randint(7, 14)] * 3 + [rng.randint(15, 24)])): body.append(g.stmt(0))
    if g.arrays: body.append(("s", "f3 = CK(f3 + fa[u1 & 3u]); i1 ^= ia[u0 & 3u];"))
    if g.mem: body.append(("s", "for (int q = 0; q < 16; q++) { u1 = (u1 ^ mw[q]) * 16777619u + (unsigned)(int)ms[q]; i1 = (int)((unsigned)i1 * 31u + mb[q] + mb[q + 16]); }"))
    return body


def emit(nodes, ind=1):
    out = []; pad = "    " * ind
    for n in nodes:
        if n[0] == "s": out.append(pad + n[1])
        elif n[0] == "b":
            out.append(pad + (n[1] + " {" if n[1] else "{")); out += emit(n[2], ind + 1); out.append(pad + "}" + n[3])
        else:
            out.append(f"{pad}if ({n[1]}) {{"); out += emit(n[2], ind + 1)
            if n[3]: out.append(pad + "} else {"); out += emit(n[3], ind + 1)
            out.append(pad + "}")
    return out


def body_text(i, body):
    return "\n".join([f"DEV void body{i}(const unsigned* in, unsigned* out) {{",
                      "    float f0 = CK(bits2f(in[0])), f1 = CK(bits2f(in[1])), f2 = CK(bits2f(in[2])), f3 = CK(bits2f(in[3]));",
                      "    int i0 = (int)in[4], i1 = (int)in[5]; unsigned u0 = in[6], u1 = in[7];"] + emit(body) +
                     ["    out[0] = f2bits(f0); out[1] = f2bits(f1); out[2] = f2bits(f2); out[3] = f2bits(f3);",
                      "    out[4] = (unsigned)i0; out[5] = (unsigned)i1; out[6] = u0; out[7] = u1;", "}"])


def module(bodies, header=""):
    """Source for kernels k0..k(n-1); built without nvcc it defines run() for the host."""
    out = [header, PRELUDE] + [body_text(i, b) for i, b in enumerate(bodies)] + ["#ifdef __CUDACC__"]
    for i in range(len(bodies)):
        out.append(f'extern "C" __global__ void k{i}(const unsigned* in, unsigned* out, int n) {{\n'
                   f"    int t = blockIdx.x * blockDim.x + threadIdx.x;\n    if (t < n) body{i}(in + t * NIN, out + t * NOUT);\n}}")
    out += ["#else", "// host: run kernel `which` on n cases; flags[t]: 1 = met a NaN, infinity, subnormal or -0.0; 2 = undefined in C++",
            'extern "C" void run(int which, const unsigned* in, unsigned* out, int n, unsigned char* flags) {',
            "    for (int t = 0; t < n; t++) {", "        special = 0;", "        switch (which) {"]
    out += [f"        case {i}: body{i}(in + t * NIN, out + t * NOUT); break;" for i in range(len(bodies))]
    out += ["        }", "        flags[t] = (unsigned char)special;", "    }", "}", "#endif", ""]
    return "\n".join(out)
