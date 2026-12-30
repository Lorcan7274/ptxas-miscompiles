# Front ends

The kernel in `repro.cu` was compiled to PTX by four front ends. Each PTX was then
built with ptxas 13.5.79 at -O0 to -O3 and also given to the driver JIT, and run on the
RTX 4070 Laptop GPU (sm_89, driver 620.85.02). The test used 4096 elements (every pair of
10 special values plus random bits) and compared every output word with a reference
computed on the host. A cell is the number of elements with a wrong output, and in
brackets the LDG count in the SASS (the kernel has 2).

| front end | ptxas -O0 | -O1 | -O2 | -O3 | driver JIT |
|---|---|---|---|---|---|
| nvcc 13.5 -O3 | 0 (2 LDG) | 4084 (0 LDG) | 4084 (0 LDG) | 4084 (0 LDG) | 4084 |
| NVRTC 13.5 (default options) | 0 (2 LDG) | 4084 (0 LDG) | 4084 (0 LDG) | 4084 (0 LDG) | 4084 |
| clang 24.0.0git -O1 | 0 (2 LDG) | 4084 (0 LDG) | 4084 (0 LDG) | 2693 (0 LDG) | 4084 |
| clang 24.0.0git -O2 | 0 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 |
| clang 24.0.0git -O3 | 0 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 |
| LLVM 23.1.5 llc -O3 | 0 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 (2 LDG) | 2681 |

`check.sh` gives FAIL for all 18 cells at ptxas -O1 to -O3 and PASS at -O0.

With clang -O2 and -O3 and with llc, both loads stay and the result is still wrong:

- At ptxas -O2 and -O3 the FSEL reads P1, which nothing writes.
- At ptxas -O1 the FSEL is placed before the compare that should set its predicate. It
  reads the P0 left by the bounds check `i >= n`, which is always false there:

```
LOP3.LUT R0, R2, 0x80000000, R5, 0xb8, !PT ;   // copysign
FSEL R9, R0.reuse, 1, P0 ;                     // select, reads the bounds-check P0
ISETP.NE.U32.AND P0, PT, R0, RZ, PT ;          // the compare that should feed it
```

## Commands

- nvcc: `nvcc -O3 -arch=sm_89 -ptx repro.cu`
- NVRTC: the kernel alone (with `extern "C"`), compiled through `libnvrtc.so.13` with
  `-arch=compute_89` and no other options.
- clang: upstream clang 24.0.0git, `clang -x cuda --cuda-device-only
  --cuda-gpu-arch=sm_89 --cuda-path=/opt/cuda -S -O1|-O2|-O3 repro.cu`. I built this
  clang from upstream commit 696366fb3d. A second run with different inputs gave the
  same pattern (wrong at ptxas -O1 to -O3 and in the JIT, right at -O0).
- llc: the IR from clang `-O3 -emit-llvm`, compiled by the Arch Linux LLVM 23.1.5 package:
  `llc -O3 -mtriple=nvptx64-nvidia-cuda -mcpu=sm_89`. This tests the LLVM 23 NVPTX
  backend, not clang 23.

## Not verified

- nvcc front ends older than 13.3 and NVRTC front ends older than 13.5. nvcc 13.3.1 was
  run on three other GPUs and fails the same way (see `gpu.md`). ptxas 12.2 to 13.4
  miscompile the PTX that nvcc 13.5 emits (see `coverage.md`), but whether front ends
  older than 13.3 emit the same PTX was not checked.
- Rust: Arch Linux's stable rustc has no `core` library for `nvptx64-nvidia-cuda`, and
  GPU kernels need the unstable `ptx-kernel` ABI, so it was not tried.
- Triton, Numba, Julia and other compilers that emit PTX were not installed.
