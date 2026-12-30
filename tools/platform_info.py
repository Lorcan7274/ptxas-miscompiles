"""platform_info: find the GPU's architecture and the ptxas releases on this machine.

detect() -> {"arch": "sm_121", "version": "9.0", "releases": {"13.5.79": "/path/ptxas", ...},
             "new": "13.5.79", "old": "12.9.86" or None, "arch_of": {"13.5.79": ("sm_121", "9.0"), ...}}

Releases are every ~/ptxas-versions/<version>/nvidia/*/bin/ptxas plus the ptxas in PATH.
"new" is the newest release; "old" is the newest release of an older major version, if any.
A release that does not know the GPU's exact architecture gets the base of its family (sm_120 for
sm_121), which the GPU also runs.
Environment overrides: PTXFUZZ_ARCH (e.g. sm_89), PTXFUZZ_NEW, PTXFUZZ_OLD (versions or paths).
"""
import ctypes, glob, os, re, shutil, subprocess, tempfile

HOME = os.path.expanduser("~")
VERSIONS = ["7.8", "8.7", "9.0", "9.2", "9.4"]          # .version lines to try, oldest first
vkey = lambda v: [int(x) for x in re.findall(r"\d+", v)]


def gpu_arch():
    """Compute capability of GPU 0 as 'sm_XY', from the driver."""
    c = ctypes.CDLL("libcuda.so.1")
    if c.cuInit(0) != 0: raise RuntimeError("cuInit failed: no usable NVIDIA GPU")
    dev, major, minor = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
    if c.cuDeviceGet(ctypes.byref(dev), 0) != 0: raise RuntimeError("cuDeviceGet failed")
    c.cuDeviceGetAttribute(ctypes.byref(major), 75, dev); c.cuDeviceGetAttribute(ctypes.byref(minor), 76, dev)
    return f"sm_{major.value}{minor.value}"


def releases():
    out = {}
    for p in glob.glob(HOME + "/ptxas-versions/*/nvidia/*/bin/ptxas"):
        out[p.split("/ptxas-versions/")[1].split("/")[0]] = p
    p = shutil.which("ptxas")
    if p:
        m = re.search(r"V(\d+\.\d+\.\d+)", subprocess.run([p, "--version"], capture_output=True, text=True).stdout)
        if m and m[1] not in out: out[m[1]] = p
    return out


def accepts(ptxas, arch):
    """The lowest .version with which this ptxas assembles an empty kernel for arch, or None."""
    with tempfile.TemporaryDirectory() as tmp:
        for ver in VERSIONS:
            src = os.path.join(tmp, "probe.ptx")
            open(src, "w").write(f".version {ver}\n.target {arch}\n.address_size 64\n.visible .entry k()\n{{\n\tret;\n}}\n")
            try: r = subprocess.run([ptxas, f"-arch={arch}", src, "-o", os.path.join(tmp, "probe.cubin")], capture_output=True, timeout=60)
            except subprocess.TimeoutExpired: continue
            if r.returncode == 0: return ver
    return None


def detect():
    rel = releases()
    if not rel: raise RuntimeError("no ptxas found: put one in PATH or unpack releases under ~/ptxas-versions/<version>/")
    def named(env):
        v = os.environ.get(env)
        if not v: return None
        if os.path.exists(v): rel[os.path.basename(v) + "@" + env] = v; return os.path.basename(v) + "@" + env
        if v not in rel: raise RuntimeError(f"{env}={v}: no such release (have: {' '.join(sorted(rel, key=vkey))})")
        return v
    order = sorted(rel, key=vkey)
    new = named("PTXFUZZ_NEW") or order[-1]
    older = [v for v in order if vkey(v)[:1] < vkey(new)[:1]]
    old = named("PTXFUZZ_OLD") or (older[-1] if older else (order[0] if order[0] != new else None))
    arch = os.environ.get("PTXFUZZ_ARCH") or gpu_arch()
    base = arch[:-1] + "0"
    arch_of = {}
    for v in [new] + ([old] if old else []):
        for a in dict.fromkeys([arch, base]):
            ver = accepts(rel[v], a)
            if ver: arch_of[v] = (a, ver); break
        else: raise RuntimeError(f"ptxas {v} cannot target {arch} or {base}")
    return {"arch": arch_of[new][0], "version": arch_of[new][1], "releases": rel, "new": new, "old": old, "arch_of": arch_of}


if __name__ == "__main__":
    d = detect()
    print(f"GPU: {gpu_arch()}")
    for v in sorted(d["releases"], key=vkey):
        tag = " (new)" if v == d["new"] else " (old)" if v == d["old"] else ""
        print(f"ptxas {v}{tag}: {d['releases'][v]}" + (f"  -> {d['arch_of'][v][0]}, .version {d['arch_of'][v][1]}" if v in d["arch_of"] else ""))
