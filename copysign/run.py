#!/usr/bin/env python3
"""Run repro.ptx on the GPU and compare against the expected result.

Builds three versions of the kernel: ptxas -O0, ptxas -O3, and the PTX handed
to the driver's JIT compiler. Needs an NVIDIA driver; ptxas is only needed for
the two cubins (pass --ptxas, or it is looked up in PATH and /opt/cuda/bin).

usage: python3 run.py [--ptx repro.ptx] [--ptxas PATH] [--arch sm_89] [--runs 3]
"""
import argparse, ctypes, os, shutil, struct, subprocess, sys, tempfile

cuda = ctypes.CDLL("libcuda.so.1")


def ck(r, what):
    if r != 0:
        s = ctypes.c_char_p()
        cuda.cuGetErrorString(r, ctypes.byref(s))
        sys.exit(f"{what} failed: {r} {s.value.decode() if s.value else ''}")


def expected(s, m):
    c = (m & 0x7FFFFFFF) | (s & 0x80000000)
    return 0x7F800000 if c == 0 else (c + 1) & 0xFFFFFFFF


INPUTS = [
    (0x00000000, 0x00000000), (0x80000000, 0x00000000),  # +0, -0 sign
    (0x00000000, 0x80000000), (0x80000000, 0x80000000),
    (0x00000000, 0x007FFFFF), (0x80000000, 0x007FFFFF),  # subnormals
    (0x00000000, 0x00000001), (0x80000000, 0x80000001),
    (0x00000000, 0x3F800000), (0x80000000, 0x3F800000),  # 1.0
    (0xBF800000, 0x40490FDB), (0x3F800000, 0xC0490FDB),  # pi
    (0x00000000, 0x7F7FFFFF), (0x80000000, 0x00800000),  # max, min normal
    (0x00000000, 0x7F800000), (0x80000000, 0x7F800000),  # inf
    (0x00000000, 0x7FC00000), (0x80000000, 0xFFC00001),  # NaN
    (0x7FC00000, 0x12345678), (0xDEADBEEF, 0xCAFEBABE),
]


def load(image):
    mod = ctypes.c_void_p()
    ck(cuda.cuModuleLoadData(ctypes.byref(mod), image), "cuModuleLoadData")
    fn = ctypes.c_void_p()
    ck(cuda.cuModuleGetFunction(ctypes.byref(fn), mod, b"k"), "cuModuleGetFunction")
    return fn


def run(fn, s, m, din, dout):
    # fill out with a marker so a skipped store is visible
    ck(cuda.cuMemcpyHtoD_v2(dout, struct.pack("<I", 0xA5A5A5A5), 4), "HtoD out")
    ck(cuda.cuMemcpyHtoD_v2(din, struct.pack("<II", s, m), 8), "HtoD in")
    a, b = ctypes.c_uint64(din.value), ctypes.c_uint64(dout.value)
    args = (ctypes.c_void_p * 2)(ctypes.addressof(a), ctypes.addressof(b))
    ck(cuda.cuLaunchKernel(fn, 1, 1, 1, 1, 1, 1, 0, None, args, None), "cuLaunchKernel")
    ck(cuda.cuCtxSynchronize(), "cuCtxSynchronize")
    buf = ctypes.create_string_buffer(4)
    ck(cuda.cuMemcpyDtoH_v2(buf, dout, 4), "DtoH")
    return struct.unpack("<I", buf.raw)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ptx", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "repro.ptx"))
    ap.add_argument("--ptxas")
    ap.add_argument("--arch")
    ap.add_argument("--runs", type=int, default=3)
    o = ap.parse_args()

    ck(cuda.cuInit(0), "cuInit")
    dev = ctypes.c_int()
    ck(cuda.cuDeviceGet(ctypes.byref(dev), 0), "cuDeviceGet")
    name = ctypes.create_string_buffer(256)
    cuda.cuDeviceGetName(name, 256, dev)
    maj, mnr, drv = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    cuda.cuDeviceGetAttribute(ctypes.byref(maj), 75, dev)
    cuda.cuDeviceGetAttribute(ctypes.byref(mnr), 76, dev)
    cuda.cuDriverGetVersion(ctypes.byref(drv))
    arch = o.arch or f"sm_{maj.value}{mnr.value}"
    print(f"GPU: {name.value.decode()} ({arch}), driver CUDA {drv.value // 1000}.{drv.value % 1000 // 10}")

    ctx = ctypes.c_void_p()
    ck(cuda.cuDevicePrimaryCtxRetain(ctypes.byref(ctx), dev), "cuDevicePrimaryCtxRetain")
    ck(cuda.cuCtxSetCurrent(ctx), "cuCtxSetCurrent")

    ptx_src = open(o.ptx).read()
    # match .target to the device, and use the lowest .version it allows so older ptxas accept it
    n = int(arch[3:])
    isa = "7.0" if n <= 80 else "7.1" if n == 86 else "7.8" if n <= 90 else "8.6" if n == 100 else "8.7"
    lines = []
    for l in ptx_src.splitlines():
        if l.startswith(".target"): l = f".target {arch}"
        elif l.startswith(".version"): l = f".version {isa}"
        lines.append(l)
    ptx_src = "\n".join(lines) + "\n"
    builds = {}
    ptxas = o.ptxas or shutil.which("ptxas") or ("/opt/cuda/bin/ptxas" if os.path.exists("/opt/cuda/bin/ptxas") else None)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "k.ptx")
        open(p, "w").write(ptx_src)
        if ptxas:
            for lvl in ("O0", "O3"):
                out = os.path.join(td, f"k{lvl}.cubin")
                subprocess.run([ptxas, f"-arch={arch}", f"-{lvl}", p, "-o", out], check=True)
                builds[f"ptxas -{lvl}"] = open(out, "rb").read()
        else:
            print("ptxas not found, testing driver JIT only")
    builds["driver JIT"] = ptx_src.encode() + b"\0"

    din, dout = ctypes.c_uint64(), ctypes.c_uint64()
    ck(cuda.cuMemAlloc_v2(ctypes.byref(din), 8), "cuMemAlloc")
    ck(cuda.cuMemAlloc_v2(ctypes.byref(dout), 4), "cuMemAlloc")

    bad = 0
    for label, image in builds.items():
        fn = load(image)
        wrong = {}
        for r in range(o.runs):
            for s, m in INPUTS:
                got = run(fn, s, m, din, dout)
                if got != expected(s, m):
                    wrong.setdefault((s, m), []).append(got)
        print(f"\n{label}: {len(wrong)}/{len(INPUTS)} inputs wrong over {o.runs} runs")
        for (s, m), gots in wrong.items():
            vals = " ".join(f"{g:08x}" for g in gots)
            print(f"  s={s:08x} m={m:08x} expected {expected(s, m):08x} got {vals}")
        bad += len(wrong)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
