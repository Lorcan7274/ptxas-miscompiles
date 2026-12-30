# ptxas 12.2+ miscompiles a compare of copysign.f32 against zero

Reported to NVIDIA as bug 7342840 (2026-12-21).

At -O1 and above, ptxas 12.2 through 13.5 breaks the link between a
`copysign.f32(...) == 0` compare and the instructions that use its result. The code it
emits reads registers that nothing wrote, or that still hold the result of an unrelated
compare, so the kernel returns wrong values. Ordinary CUDA C++ built with `nvcc` at its
default settings is affected, and so is PTX loaded through the driver's JIT compiler.
ptxas 12.1 and -O0 are correct.

Since the report I have found that the trigger is wider than first described, that close
variants make ptxas crash or run without finishing at its default level, and that the
bug can be avoided in source. See [Found after the report](details.md#found-after-the-report).

## The C++ that triggers it

This is the kernel in [repro.cu](repro.cu):

```cpp
__global__ void k(const float* x, const float* y, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float c = copysignf(x[i], y[i]);
    bool z = __float_as_int(c) == 0;    // is c exactly +0.0?
    float r = z ? 1.0f : c;
    out[i] = r;
    if (!z) out[n + i] = r + 1.0f;
}
```

It tests whether a `copysignf` result is exactly +0.0 by its bits, then uses that test
twice: in a select (`z ? 1.0f : c`) and in a branch (`if (!z)`). Code is at risk when
both uses reach PTX, which here happens because `out[i] = r` needs the select before the
branch.

`repro.cu` runs the kernel on 8 inputs and checks the result. Each line prints `out[i]`
and `out[n+i]`, then the two expected values. `out[n+i]` starts as 7 and should stay 7
when `c` is +0.0.

```
$ nvcc -O3 -arch=sm_89 repro.cu -o repro && ./repro
i=0 x=0        y=1      out=1        2         expected 1        7         WRONG
i=1 x=-0       y=-1     out=1        2         expected -0       1         WRONG
i=2 x=1        y=-3     out=1        2         expected -1       0         WRONG
i=3 x=-2.5     y=4      out=1        2         expected 2.5      3.5       WRONG
i=4 x=3e-40    y=-1     out=1        2         expected -3e-40   1         WRONG
i=5 x=1e+30    y=0      out=1        2         expected 1e+30    1e+30     WRONG
i=6 x=inf      y=-0     out=1        2         expected -inf     -inf      WRONG
i=7 x=0        y=-0     out=1        2         expected -0       1         WRONG
FAIL: 8 of 8 wrong

$ nvcc -O3 -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro
...
PASS: 0 of 8 wrong
```

Every element takes the +0.0 arm of the select, and the store guarded by `!z` runs
anyway. `nvcc` with no flags fails the same way, because ptxas defaults to -O3. Change
`-arch` to match your GPU. The wrong values differ from GPU to GPU
([results/gpu.md](results/gpu.md)), as expected of code that reads unwritten registers.

## Affected versions

| ptxas | -O0 | -O1, -O2, -O3 |
|---|---|---|
| 12.0.140, 12.1.105 | correct | correct |
| 12.2.91 through 13.5.79 (14 releases) | correct | **wrong** |

The regression is between 12.1.105 and 12.2.91. Every affected release fails on every
architecture I checked from sm_75 to sm_120 ([results/coverage.md](results/coverage.md)).
On sm_50 to sm_62, which the 12.x releases also support, the SASS is correct.
That table comes from inspecting SASS. On hardware I confirmed the wrong results on
four GPUs:

| GPU | Architecture | ptxas | Driver |
|---|---|---|---|
| A100 | sm_80 | 13.3.73 | 610.57.04 |
| RTX 4070 Laptop | sm_89 | 12.2.91, 13.5.79 | 620.85.02 |
| H200 | sm_90, sm_90a | 13.3.73 | 610.57.04 |
| RTX PRO 6000 Blackwell | sm_120 | 13.3.73 | 610.57.04 |

Both drivers' JIT compilers produce the wrong result too. The same kernel also fails
when the PTX comes from NVRTC, upstream clang or LLVM's `llc`
([results/frontends.md](results/frontends.md)).

## Workaround

Turning ptxas optimization off avoids it:

- **Offline builds:** `-Xptxas -O0` gives correct results on all four GPUs. It applies to
  every kernel in the file and disables ptxas optimization for them. I did not measure
  the slowdown.
- **Driver JIT:** loading the PTX with `CU_JIT_OPTIMIZATION_LEVEL` set to 0 gave correct
  results for every file here on 1024 inputs. The default level did not.
- **In source,** for the kernel in `repro.cu` with nvcc 13.5.79, each of these gave
  correct results on 4096 inputs: writing the copysign with integer and/or on the bits;
  holding the copysign result in a `volatile float`; testing `c == 0.0f && !signbit(c)`
  in place of the bit test; writing the select as `if`/`else`. I tried them on this
  kernel only.

## ptxas also crashes

On [crash.ptx](crash.ptx), the same pattern with `%tid.x` and `%ntid.x` as inputs, the
affected releases segfault at -O1. -O2 and -O3 compile it and give wrong results. The
releases that crash are exactly the ones that miscompile, which suggests one cause, but
I have not verified that.

```
$ ptxas -arch=sm_89 -O1 crash.ptx -o crash.cubin; echo $?
139
```

## Details

[details.md](details.md) has the rest: the minimal PTX, the SASS, exactly what triggers it, the
cases found after the report and the full result tables.

## Not verified

- GPUs of sm_75, sm_86 and sm_100. Those architectures were checked in SASS only.
- nvcc front ends older than 13.3 and NVRTC front ends older than 13.5.
- `ld.param` and `ld.const` as the source of the operands, and the pattern inside a
  larger kernel or a loop.
- Triton, Rust and other compilers that emit PTX.
