# Flush-to-zero lost on float compares

Reported to NVIDIA as bug 7347327 (2026-12-22).

A float compare marked `.ftz` must treat subnormal inputs as zero. At -O1 and above,
ptxas emits such a compare without the flag when it sits inside a conditional block and
its result is turned into an integer and added to something. A subnormal then no longer
compares equal to zero. The same compare outside a block keeps the flag, so one program
gives two answers for the same value. CUDA C++ built with `nvcc --ftz=true` or
`--use_fast_math` is affected, and so is PTX loaded through the driver's JIT compiler.
All 16 ptxas releases I tried, 12.0.140 through 13.5.79, do this. -O0 is correct. (One
variant, a loop, is correct at -O1 and wrong only at -O2 and -O3.)

This is the best-studied case of a wider problem. ptxas loses the flag on a compare in at
least three different rewrites, and two of them need no conditional block. They are listed
under [More ways the flag is lost](details.md#more-ways-the-flag-is-lost). One of them makes a
division guard fail: [more/guard.cu](more/guard.cu) returns NaN where 0 is due.

## The C++ that triggers it

This is the kernel in [repro.cu](repro.cu):

```cpp
__global__ void k(const float* f, const unsigned* sel, unsigned* out, int n) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    if (i >= n) return;
    const float* p = f + 3 * i;
    unsigned guarded = 0;
    if (sel[i] & 1) guarded += (p[0] == 0.0f);
    if (sel[i] & 2) guarded += (p[1] == 0.0f);
    if (sel[i] & 4) guarded += (p[2] == 0.0f);
    out[i] = guarded;
    out[n + i] = (p[0] == 0.0f) + (p[1] == 0.0f) + (p[2] == 0.0f);
}
```

It counts how many of three values are zero, once with each compare inside an `if` and
once without. `sel` is 7, so every `if` is taken and the two counts must be equal. With
flush-to-zero on, a subnormal counts as zero.

```
$ nvcc --ftz=true -arch=sm_89 repro.cu -o repro && ./repro
values 0            1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  1            2            zeros counted inside ifs: 1  without ifs: 1  expected 1  ok
values 9.99995e-41  -1.00053e-42 0            zeros counted inside ifs: 2  without ifs: 3  expected 3  WRONG
values 1.4013e-45   1e-39        -9.99967e-42 zeros counted inside ifs: 1  without ifs: 3  expected 3  WRONG
FAIL: 2 of 4 rows wrong

$ nvcc --ftz=true -arch=sm_89 -Xptxas -O0 repro.cu -o repro && ./repro
...
PASS: 0 of 4 rows wrong
```

Change `-arch` to match your GPU. `--use_fast_math` fails the same way, and so does every
`nvcc -O` level ([results/gpu.md](results/gpu.md)). The counts are what you get if the
first compare keeps the flag and the second and third lose it.

A row is WRONG when the two counts differ. Built without `--ftz=true` the program has
nothing to test: the counts agree on every row, and it prints NOT TESTED.

## Workaround

- `-Xptxas -O0` gives correct results. It turns ptxas optimization off for every kernel
  in the file. I did not measure the slowdown. `-G` is correct as well.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 gave correct results
  for every file here.
- In source, three changes gave correct results: doing the compares before the `if`s
  (this works because nvcc then emits no inner branch, not because of where the compare is),
  testing the exponent bits, and writing `fabsf(x) < FLT_MIN`. The last two do not
  depend on flush-to-zero at all. All three are in [forms.cu](forms.cu), each in its own
  kernel.

## Details

[details.md](details.md) has the rest: the minimal PTX, the SASS, exactly what triggers it,
the other ways the flag is lost, the affected versions and the full result tables.

## Not verified

- Any GPU other than sm_89 and an RTX Spark N1X (sm_121), where `repro.cu` and `repro.ptx`
  fail the same way. Other architectures were checked in SASS only. The fuzz
  kernel this came from failed on sm_89 but gave the right answer on an H200 (sm_90), so
  the SASS of `repro.ptx` for sm_90 may not tell the whole story there.
- nvcc front ends other than 13.5.79, and NVRTC.
- f64 compares.
- The cost of the workarounds.
