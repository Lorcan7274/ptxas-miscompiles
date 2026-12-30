# Sign of zero: two ptxas folds

Not yet reported to NVIDIA.

At -O1 and above, ptxas removes the `abs` from "absolute value of a value chosen between
two float constants" when one constant is -0.0 and the other is a positive finite number.
The result is -0.0 where it must be +0.0. Ordinary CUDA C++ built with `nvcc` at its
default settings is affected: `fabsf` returns a negative zero, and `1.0f / fabsf(s)` gives
-inf instead of +inf. PTX loaded through the driver's JIT compiler is affected too. All
16 ptxas releases I tried, 12.0.140 through 13.5.79, do this. -O0 is correct.

There is a second, separate fold with no `abs` at all. A select between 1.0 or -1.0 and
-0.0 stores +0.0. Ordinary C++ reaches it without writing -0.0: `-(c ? 1.0f : 0.0f)`
returns +0.0, and dividing by it gives +inf where -inf is due. It is described under
[A second fold](details.md#a-second-fold-the-select-alone), and it is the one more likely to be
met in real code.

## The C++ that triggers it

This is the kernel in [repro.cu](repro.cu):

```cpp
__global__ void k(const int* flag, float* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    float s = flag[i] ? 2.0f : -0.0f;
    out[i] = fabsf(s);                    // +0.0 when flag is 0
    out[n + i] = 1.0f / fabsf(s);         // +inf when flag is 0
    out[2 * n + i] = copysignf(s, 1.0f);  // +0.0 when flag is 0
}
```

`repro.cu` runs it on four flags and checks every result by its bits.

```
$ nvcc -arch=sm_89 repro.cu -o repro && ./repro
flag=0 s=-0   fabsf(s)            got -0    (80000000)  expected 0     (00000000)  WRONG
flag=0 s=-0   1.0f / fabsf(s)     got -inf  (ff800000)  expected inf   (7f800000)  WRONG
flag=0 s=-0   copysignf(s, 1.0f)  got -0    (80000000)  expected 0     (00000000)  WRONG
flag=1 s=2    fabsf(s)            got 2     (40000000)  expected 2     (40000000)  ok
...
FAIL: 6 of 12 wrong

$ nvcc -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro
...
PASS: 0 of 12 wrong
```

The output is shortened. Change `-arch` to match your GPU. `nvcc -O0` to `-O3` all fail
the same way ([results/gpu.md](results/gpu.md)).

## Workaround

- `-Xptxas -O0` gives correct results for both folds. It turns ptxas optimization off for
  every kernel in the file. I did not measure the slowdown. `-G` is correct as well.
- For the `abs`, clearing the sign bit through the integer bits is correct, and so is
  `fabsf(s) + 0.0f`. `fabsf(s) * 1.0f` does not help. All three are in
  [forms.cu](forms.cu), each in its own kernel. The `+ 0.0f` form works by arithmetic:
  the `abs` is still dropped, and -0.0 + 0.0 is +0.0.
- For the select alone, `-(float)c` in place of `-(c ? 1.0f : 0.0f)` is correct. I did
  not try other rewrites.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 gave correct results
  for every file here.

## Details

[details.md](details.md) has the rest: the minimal PTX, the SASS, exactly what triggers it,
the second fold, the affected versions and the full result tables.

## Others who met it

https://github.com/KrispWaffle/intellect/pull/378 (December 2026) describes "`ptxas`
`FSET.BF` and `SEL+I2FP` folds that turn `-0.0f` into `+0.0f`" and works around them. I
read the pull request; I did not run its code. It does not say the fold was reported to
NVIDIA.

## Not verified

- Any GPU other than sm_89 and an RTX Spark N1X (sm_121), where `repro.cu` fails the same
  way. Other architectures were checked in SASS only, and sm_50 to
  sm_62 only by hand for one build.
- nvcc front ends other than 13.5.79, and NVRTC.
- How ptxas decides to drop the `abs`.
- The second fold beyond the pairs listed above.
- The cost of the workarounds.
- What nvcc promises about the sign of zero under `--use_fast_math`. `repro.cu` fails
  with that flag too, but that may be allowed.
