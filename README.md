# ptxas miscompiles

Wrong code from NVIDIA's `ptxas` at -O1 and above, which is what `nvcc` uses by default.
One folder per bug: a README, small PTX files that show it, and C++ where I found some.

Tested on an RTX Spark N1X (sm_121) and an RTX 4070 Laptop (sm_89) with ptxas 12.0.140 to
13.5.79 and the driver's JIT. -O0 is correct unless a row says otherwise.

| folder | what goes wrong | C++ (default nvcc flags unless noted) | releases |
|---|---|---|---|
| [same-address-product](same-address-product/) | Two float reads of one address with a store between them are taken to be equal, so their product is treated as a square | `x = p[t]; q[t] = v; y = p[t];` with `p == q`: `x * y < 0` is always false and `fabsf(x * y)` can be negative | 12.8.93 to 13.5.79, older not run |
| [narrow-load-shift](narrow-load-shift/) | The high bits of a value loaded from a byte or short come back as the loaded value. Used as an array index, it can crash the kernel | `v = c ? x[t] : (unsigned)bytes[t]; (float)(v >> 16)` gives 5 for a byte 5, should be 0 | 12.8.93 to 13.5.79, older not run |
| [byte-after-select](byte-after-select/) | A byte of a value is read after a select has overwritten its register, so a branch on it goes the wrong way | with `-arch=sm_100` or newer: `v = word ? word : fallback`, then a `switch` on byte 2 of `word` in a loop takes the wrong case | 12.8.93 to 13.5.79, older not run |
| [mul-or](mul-or/) | `(a * b) \| 3` is one too large when `a` and `b` both end in the bits 11 | `((x \| 3) * (y \| 3)) \| 3` gives 12 for x = y = 0, should be 11. Wrong for every input | 13.4.59 to 13.5.79 |
| [cvt-round-trip](cvt-round-trip/) | An unsigned to float to unsigned round trip after `ceil` or `rint` drops the rounding | `(unsigned)(float)(unsigned)ceilf(0.25f)` gives 0, should be 1 | all 16 |
| [copysign](copysign/) | A select and a branch on `copysign.f32(...) == 0` read registers that nothing wrote. Close variants make ptxas crash | `z = __float_as_int(copysignf(x, y)) == 0`, used in a select and an `if`, takes the wrong arm | 12.2.91 to 13.5.79 |
| [sign-of-zero](sign-of-zero/) | Two folds lose the sign of zero: a select between 1.0 or -1.0 and -0.0 stores +0.0, and `abs` is dropped from a value ptxas takes to be non-negative | `-(c ? 1.0f : 0.0f)` gives +0.0, and dividing by it gives +inf. `fabsf(c ? 2.0f : -0.0f)` gives -0.0 | all 16 |
| [flush-to-zero](flush-to-zero/) | A `.ftz` compare is emitted without the flag, in at least three ways | with `--ftz=true` or `--use_fast_math`, a division guard returns NaN | all 16; one way only from 12.5.82 |
| [nan-compare](nan-compare/) | An ordered compare is folded to true for NaN | `w = x*x; if (!(w >= 0.0f)) w = 0.0f;` lets NaN through | all 16 |
| [clamp](clamp/) | `max(min(x, 1), 0)` becomes a saturating add | `fmaxf(fminf(NaN, 1.0f), 0.0f)` gives 0, should be 1 | all 16 |
| [signed-convert](signed-convert/) | An unsigned integer to float conversion is done as signed | Clang only: `(float)(unsigned)(int)(signed char)(x >> 8)` gives -128 for the byte 0x80, should be 4294967296 | 12.3.107 to 13.5.79 |
| [constant-folding](constant-folding/) | Two constant expressions are folded to the wrong value | `__fsub_rn(__fadd_rn(16777218.0f, 1.0f), 1.0f)` gives 16777219, should be 16777220. With `--ftz=true`, `1.4e-45f * inf` gives inf, should be NaN | all 16; the first one is correct in 13.0.88 to 13.4.92 |
| [overwritten-register](overwritten-register/) | An `and` or `xor` on the sign bit is folded into a later float instruction and reads its register after it was overwritten. sqrt(1.0) comes out as 0.5 | none found in six tries | 13.1.115 to 13.5.79 |
| [ptx-only](ptx-only/) | Eleven PTX kernels I have not found C++ for. One rounds a conversion the wrong way, two are wrong at -O0 too | none found for the rounding one in nine tries; not tried for the rest | see the folder |

## Running the PTX files

[tools/ptxdiff.py](tools/ptxdiff.py) builds a PTX file at -O0 to -O3, runs every build and
the driver JIT on the GPU, and counts the inputs where a build differs from -O0:

```
$ python3 tools/ptxdiff.py clamp/clamp-nan.ptx
== clamp/clamp-nan.ptx  (entry k, in=1 out=1, 32 cases, sm_89, reference: 13.5.79 -O0)
ptxas     -O0        -O1        -O2        -O3
12.1.105  ok         5          5          5
12.6.85   ok         5          5          5
12.9.86   ok         5          5          5
13.5.79   ok         5          5          5
driver JIT: 5    driver JIT at optimization level 0: ok
differences first seen in 12.1.105 -O1 (5 cases):
   in=[7fc00000] want=[3f800000] got=[00000000]
```

It needs Python 3 and an NVIDIA driver. It looks for releases under
`~/ptxas-versions/<version>/nvidia/cuda_nvcc/bin/ptxas` (the layout of the
`nvidia-cuda-nvcc` wheels) and falls back to the `ptxas` in PATH. `--all` uses every
release, `--arch` sets the target, `--sass 13.5.79:3` prints the SASS.

- `tools/run-all.sh FOLDER` runs every file in a folder. Its output is that folder's
  `results.txt`.
- [tools/ptxfuzz](tools/ptxfuzz/) is the fuzzer behind `ptx-only/` and
  `overwritten-register/`, and [tools/cxxfuzz](tools/cxxfuzz/) the one behind `mul-or/`,
  `cvt-round-trip/` and `byte-after-select/`. Each has its own README.
- `tools/sasscheck.py` reports SASS that reads a register nothing wrote.

`sign-of-zero` and `flush-to-zero` were written first and have their own scripts and a
`results/` folder.

## Workarounds

- `nvcc -Xptxas -O0` fixed every C++ example here. It turns ptxas optimization off for the
  whole file.
- For PTX loaded through the driver, `CU_JIT_OPTIMIZATION_LEVEL` 0 fixed every file except
  the two that are wrong at -O0.
- `sign-of-zero`, `flush-to-zero`, `nan-compare` and `overwritten-register` list source
  changes that avoid their case.

## Other work on ptxas

Other fuzzers for ptxas that I know of: CUDAsmith, FuzzX, and Zhang et al. 2026
("Optimization-Targeted Fuzzing of Closed-Source CUDA Compilers with Parameterized
Templates").

Two of the kernels in `ptx-only/` were found first by FuzzX and are already fixed.

## Not verified

- Any GPU other than the two above. Where a folder mentions other architectures, that comes from
  reading SASS.
- ptxas releases older than 12.0.140, and 12.7.
- nvcc front ends other than 13.5.79.

## License

MIT. See [LICENSE](LICENSE).

## Reported

Reported to NVIDIA: copysign (bug 7342840), nan-compare (bug 7347323), flush-to-zero
(bug 7347327), mul-or (bug 7367723) and same-address-product (bug 7368458).
