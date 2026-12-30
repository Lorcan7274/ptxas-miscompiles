# cxxfuzz: a fuzzer for ptxas miscompiles that ordinary C++ would hit

`../ptxfuzz` writes PTX by hand and feeds it NaNs, signed zeros and subnormals. This one
writes CUDA C++, compiles it with nvcc at the default flags, and feeds it ordinary numbers.
Its aim is the bug worth reporting first: plain code, plain inputs, wrong answer.

## What it needs

An NVIDIA GPU with the driver's `libcuda.so`, `nvcc` in PATH (and `nvdisasm` for the SASS files), `g++`, and
Python 3. Nothing is tied to one machine: `python3 cxxfuzz.py --platform` prints the GPU
architecture and the ptxas builds it found. It uses the ptxas in PATH and every release
unpacked under `~/ptxas-versions/<version>/` (the layout `../ptxdiff.py` describes), and
picks the newest one plus the newest of an older major version. One release is enough.

## Run it

    python3 cxxfuzz.py --selfcheck                      # a known bug must be found and classed as "special"
    python3 cxxfuzz.py --minutes 600 --seed 1 --out runs/a
    python3 cxxfuzz.py --minutes 0 --seed 2 --out runs/b    # until stopped

Output in `--out`: `log.csv`, `STATUS.md` (rewritten every minute) and `findings/`. A run
can be stopped at any time and continues after the last module in `log.csv`. Kernel k of
module m under seed s is `random.Random("s/cxx/m/k")`, so a run is reproducible for a given
version of `cxxgen.py`. A supervisor restarts the worker when a kernel hangs the GPU.

## How it decides that a build is wrong

A module holds 16 kernels. nvcc turns it into PTX once. That one PTX file is assembled by:

| build | flags |
|---|---|
| reference | newest ptxas, `-O0 -fmad=false` |
| default | newest and older ptxas, `-O3` (what nvcc and the driver run) |
| strict | newest and older ptxas, `-O3 -fmad=false`; older ptxas `-O0 -fmad=false` |

Every build gets the same PTX, so C++ rules and nvcc's own optimizer play no part: the
question is only whether ptxas kept the meaning of the PTX. The one freedom ptxas has is
to fuse a multiply and an add into an FMA in a default build. So a kernel is a hit when

- a strict build differs from the reference, or
- a default build differs and the kernel's PTX has no unmarked multiply whose result can
  reach an unmarked add or subtract (directly, around a loop, or through `neg`, `abs`,
  `min`, `max`, `selp`, `copysign`). Nothing can be fused, so nothing excuses the
  difference.

A default build that differs where fusing is possible is counted and dropped. That rule
sets about a third of the kernels aside (`STATUS.md` shows the figure); in those only the
strict builds are judged. The default
builds matter: the NaN-compare fold (`../../nan-compare`) only happens in them.

## Severity

The source of a hit is built again for the host with g++. There every float result passes
through a check, which records whether the run met a NaN, an infinity, a subnormal or a
-0.0.

- `SEVERE`: wrong on an input whose whole run was ordinary numbers. Look at these first.
- `special`: wrong only on runs that met one of those values. This is where the bugs
  already in this repository land.
- Runs that negate `INT_MIN` or convert an out-of-range float to an integer are undefined
  in C++, so they are not compared.

About 70% of runs are ordinary with the default settings (`STATUS.md` shows the sampled
figure).

## Findings

Hits are reduced by deleting statements and grouped by what is left: `findings/<bucket>/`
with `repro.cu` (a standalone program with one failing input and the -O0 result as the
expected value), `table.txt` (which inputs, and whether `repro.cu` fails with the installed
nvcc), `kernel.ptx`, `sass.O0.txt`, `sass.O3.txt`, `info.json` and `examples/`.

Before reporting a SEVERE bucket: read `repro.cu`, work out the expected value by hand,
and check that `nvcc repro.cu` fails while `nvcc -Xptxas -O0 repro.cu` passes. If the
second also fails, the installed ptxas and the reference disagree at -O0, and the bucket
needs a closer look before it is called a bug.

## Tuning

`--weights '{"transc": 4, "for": 8}'` overrides `cxxgen.WEIGHTS` (statement kinds, and how
often doubles, 64-bit integers, arrays and math calls appear). `--specials 0.05` makes 5%
of the float inputs special values. `--nvcc-flags "--use_fast_math"` adds nvcc flags; the
comparison stays valid because all builds still share one PTX file. `--kernels` and
`--cases` set the module size and the number of inputs per kernel.

## Limits

- One GPU thread per input, no shared memory, atomics, textures or calls between kernels.
- Reduction removes statements, not parts of expressions, so `repro.cu` can still have a
  long expression in it.
- The host check uses the host's libm, which can differ from the GPU's math functions in
  the last bit. A run close to an overflow can therefore be classed on the wrong side.
- A generated source now and then makes nvcc itself hang. It is killed after 45 seconds and
  the source is kept in `findings/NVCC-TIMEOUT`.
- Only what was run here: sm_121 with nvcc 13.4.92 and ptxas 13.5.79 and 12.9.86.
