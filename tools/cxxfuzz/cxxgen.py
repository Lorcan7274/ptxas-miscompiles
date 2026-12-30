"""cxxgen: random CUDA C++ kernels made of ordinary code: float and integer arithmetic, casts, compares,
branches, loops, small arrays, math calls. One source builds for the GPU (nvcc) and for the host (g++).

gen(rng, weights) -> body: a list of nodes
    ("s", "text;")                      one statement
    ("b", "head", [nodes], "tail")      head { nodes } tail      (loops, switch, bare blocks)
    ("if", "cond", [nodes], [nodes])    if (cond) { } else { }
module(bodies) -> source text with kernels k0, k1, ... and, on the host, run().

Every kernel reads NIN words (4 floats, 2 ints, 2 unsigned) and writes NOUT words (4 floats, 4 integers).
Nothing in a body is undefined in C++ for any input: divisors are never zero, shift counts and array
indexes are masked, and float-to-integer conversions go through F2I/F2U/D2L.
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
}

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
"""


class Gen:
    def __init__(self, rng, weights=None):
        self.r = rng; self.w = dict(WEIGHTS); self.w.update(weights or {})
        self.scopes = [{t: [] for t in CT}]; self.ro = []; self.n = 0; self.loops = 0; self.arrays = False
        self.scopes[0].update(f=["f0", "f1", "f2", "f3"], i=["i0", "i1"], u=["u0", "u1"])

    # ---- operands
    def pool(self, t, assignable=False):
        v = [x for s in self.scopes for x in s[t]]
        return v if assignable or t != "i" else v + self.ro
    def var(self, t, assignable=False):
        p = self.pool(t, assignable)
        if not p: return None
        return p[-1 - min(int(self.r.expovariate(0.5)), len(p) - 1)] if self.r.random() < 0.5 else self.r.choice(p)
    def leaf(self, t):
        r = self.r; v = self.var(t)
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
    def ex(self, t, d):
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

    def ex_i(self, d):
        r = self.r; e = self.ex
        k = self.pick([("arith", 10), ("bit", 6), ("shift", 4), ("div", 3), ("neg", 1), ("not", 1), ("f2i", 4), ("u2i", 2),
                       ("tern", 4), ("cmp", 3), ("abs", 1), ("l2i", self.w["int64"])])
        if k == "arith": return f"({e('i', d)} {r.choice('++-*')} {e('i', d)})"
        if k == "bit": return f"({e('i', d)} {r.choice('&|^')} {e('i', d)})"
        if k == "shift": return f"({e('i', d)} {r.choice(['<<', '>>'])} ({e('i', d)} & 31))"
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
                       ("not", 1), ("w2u", self.w["int64"])])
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
        k = self.pick([("ci", 4), ("arith", 6), ("wide", 4), ("shift", 3), ("tern", 2), ("div", 2), ("d2l", self.w["double"]), ("bit", 2)])
        if k == "ci": return f"(long long)({e('i', d)})"
        if k == "arith": return f"({e('l', d)} {r.choice('++-*')} {e('l', d)})"
        if k == "wide": return f"((long long)({e('i', d)}) * (long long)({e('i', d)}))"
        if k == "shift": return f"({e('l', d)} {r.choice(['<<', '>>'])} ({e('i', d)} & 63))"
        if k == "tern": return f"({self.cond(d)} ? {e('l', d)} : {e('l', d)})"
        if k == "div": return f"({e('l', d)} {r.choice('/%')} ((long long)({e('i', d)} & 0xffff) + 1))"
        if k == "d2l": return f"D2L({e('d', d)})"
        return f"({e('l', d)} {r.choice('&|^')} {e('l', d)})"

    def ex_w(self, d):
        r = self.r; e = self.ex
        k = self.pick([("cu", 4), ("arith", 6), ("wide", 4), ("shift", 3), ("tern", 2), ("div", 2), ("bit", 3)])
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
                       ("switch", w["switch"] if nested else 0), ("arrw", w["arrw"] if self.arrays else 0), ("brk", w["brk"] if self.loops else 0)])
        D = r.randint(1, 4)
        if k == "assign":
            t = self.pick([("f", 6), ("i", 3), ("u", 3), ("d", 2 if self.pool("d") else 0), ("l", 2 if self.pool("l") else 0), ("w", 2 if self.pool("w") else 0)])
            return ("s", f"{self.var(t, True)} = {self.ex(t, D)};")
        if k == "decl":
            t = self.pick([("f", 4), ("i", 3), ("u", 3), ("d", w["double"]), ("l", w["int64"]), ("w", w["int64"])])
            self.n += 1; name = f"{t}t{self.n}"; text = f"{CT[t]} {name} = {self.ex(t, D)};"
            self.scopes[-1][t].append(name); return ("s", text)
        if k == "if":
            c = self.cond(r.randint(0, 2)); then = self.block(r.randint(1, 3), depth + 1)
            return ("if", c, then, self.block(r.randint(1, 2), depth + 1) if r.random() < 0.4 else [])
        if k == "for":
            self.n += 1; v = f"k{self.n}"
            bound = r.choice([str(r.randint(1, 8)), f"(int)({self.leaf('u')} & 7u)", f"(({self.leaf('i')} & 3) + 1)"])
            self.ro.append(v); self.loops += 1; body = self.block(r.randint(1, 4), depth + 1); self.loops -= 1; self.ro.pop()
            return ("b", f"for (int {v} = 0; {v} < {bound}; {v}++)", body, "")
        if k == "while":
            self.n += 1; v = f"c{self.n}"; c = self.cond(r.randint(0, 1))
            self.loops += 1; body = self.block(r.randint(1, 3), depth + 1); self.loops -= 1
            return ("b", "", [("s", f"int {v} = 0;"), ("b", f"while ({v}++ < {r.randint(2, 6)} && {c})", body, "")], "")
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
    for _ in range(rng.choice([rng.randint(2, 6)] * 5 + [rng.randint(7, 14)] * 3 + [rng.randint(15, 24)])): body.append(g.stmt(0))
    if g.arrays: body.append(("s", "f3 = CK(f3 + fa[u1 & 3u]); i1 ^= ia[u0 & 3u];"))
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
                      "    float f0 = bits2f(in[0]), f1 = bits2f(in[1]), f2 = bits2f(in[2]), f3 = bits2f(in[3]);",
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
