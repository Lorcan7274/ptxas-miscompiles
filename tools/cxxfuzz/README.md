# cxxfuzz: a fuzzer for ptxas miscompiles that ordinary C++ would hit

`../ptxfuzz` writes PTX by hand and feeds it NaNs, signed zeros and subnormals. This one
writes CUDA C++, compiles it with nvcc, and feeds it ordinary numbers.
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
    python3 cxxfuzz.py --minutes 0 --seed 3 --profile bits --out runs/c   # mostly integer code with known bits
    python3 exhaust.py --minutes 60 --out runs/exhaust   # every 32-bit input, see below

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

Every build gets the same PTX (ptxas before 13.1 rejects `.volatile` on local memory, so there it
is removed), so C++ rules and nvcc's own optimizer play no part: the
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

## What the kernels contain

Float and integer arithmetic, casts, compares, branches, `switch`, math calls, and

- loops of up to 63 passes: counting up, down, by 2, doubling, `while` and `do`-`while`,
  with `break` and `continue`;
- local arrays of 8-, 16- and 32-bit elements, and the input words, read and written at
  indexes made from the loop counters;
- with `--profile bits`, integer expressions whose low or high bits are known (`x | 3`,
  `x << 8`, a narrow cast), multiplied or added and then masked, shifted or compared.
  That is the shape of `../../mul-or`.

A quarter of the integer inputs are a constant from the module, or next to one.

By default each module is compiled with one of six nvcc settings: the GPU's own target,
`-arch=sm_89`, `-arch=sm_75`, or `-Xcicc -O2`, `-O1`, `-O0`. nvcc writes different PTX for
each, and the last three hand ptxas code that nvcc's own optimizer has cleaned up less,
closer to what other front ends produce. The flags of a finding are in its `table.txt`.
`--frontends default` uses the GPU's target only.

## Bugs already known

A hit is assembled again from PTX rewritten to hide one known bug (`KNOWN` in
`cxxfuzz.py`: mul-or and its other forms, cvt-round-trip, the compare of `-abs(x)`, the
unpacked high half in a loop, byte-after-select and others). If the
difference is gone, the hit is counted under that bug in `STATUS.md` and not listed. The
multiply rules are a regression in 13.4.59, so they never explain a hit that an older
release shows too. One rule is not a bug: ptxas computes `.approx` instructions on constants at compile
time, and the last bits differ from the hardware's (`approx-fold`). `--no-known` turns this off. Kernels whose PTX reads a register that
nothing wrote are skipped: nvcc emits that for code it considers undefined.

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

Some modules are built with Clang when it is installed. Clang-built kernels that are undefined
in C++ on any input are left out, because Clang can turn them into endless loops.

`python3 tests.py` checks the comparison itself on small cases with a known answer.

## Every input: exhaust.py

256 inputs cannot show a bug that needs one input in a million. `exhaust.py` computes all
eight kernel inputs from one 32-bit number and runs the kernel on every value of it, at
`-O0` and `-O3` with `-fmad=false`. Each GPU thread covers 256 values and stores a checksum;
blocks whose checksums differ are run again one value per thread. Differences go through
the same host check and known-bug rules. Most kernels take a few seconds; one that would
take more than `--budget` seconds is skipped.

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
- A module that a release cannot assemble is not compared with it. `STATUS.md` counts these as
  `not-compared`.
- A generated source now and then makes nvcc itself hang. It is killed after 45 seconds and
  the source is kept in `findings/NVCC-TIMEOUT`.
- Only what was run here: sm_121 with nvcc 13.4.92 and ptxas 13.5.79 and 12.9.86.
