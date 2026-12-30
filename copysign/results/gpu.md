# GPU results

Summary of every GPU the reproducers ran on. `repro.cu` counts wrong elements out of 8;
`run.py` counts wrong inputs out of 20.

| GPU | arch | driver | toolkit | repro.cu, nvcc -O3 | with -Xptxas -O0 | run.py ptxas -O3 | run.py driver JIT |
|---|---|---|---|---|---|---|---|
| A100-SXM4-80GB | sm_80 | 610.57.04 | 13.3.1 | 7 wrong | 0 wrong | 19 wrong | 19 wrong |
| RTX 4070 Laptop GPU | sm_89 | 620.85.02 | 13.5.1 | 8 wrong | 0 wrong | 19 wrong | 19 wrong |
| H200 | sm_90 | 610.57.04 | 13.3.1 | 8 wrong | 0 wrong | 19 wrong | 19 wrong |
| H200, built with -arch=sm_90a | sm_90a | 610.57.04 | 13.3.1 | 7 wrong | not run | | |
| RTX PRO 6000 Blackwell Server Edition | sm_120 | 610.57.04 | 13.3.1 | 7 wrong | 0 wrong | 19 wrong | 19 wrong |

Where `repro.cu` shows 7 wrong, element 0 matches by chance: its expected output is the
value the miscompiled kernel writes for every element. `run.py` at ptxas -O0 gave 0 wrong
on every GPU.

The first sections below are the RTX 4070 Laptop GPU (sm_89), driver 620.85.02, with
commands and full output. The other GPUs follow.

## run.py with ptxas 13.5.79 (system toolkit)

```
$ python3 run.py --ptxas /opt/cuda/bin/ptxas
GPU: NVIDIA GeForce RTX 4070 Laptop GPU (sm_89), driver CUDA 13.5

ptxas -O0: 0/20 inputs wrong over 3 runs

ptxas -O3: 19/20 inputs wrong over 3 runs
  s=00000000 m=00000000 expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=00000000 expected 80000001 got 7f800001 7f800001 7f800001
  s=00000000 m=80000000 expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=80000000 expected 80000001 got 7f800001 7f800001 7f800001
  s=00000000 m=007fffff expected 00800000 got 7f800001 7f800001 7f800001
  s=80000000 m=007fffff expected 80800000 got 7f800001 7f800001 7f800001
  s=00000000 m=00000001 expected 00000002 got 7f800001 7f800001 7f800001
  s=80000000 m=80000001 expected 80000002 got 7f800001 7f800001 7f800001
  s=00000000 m=3f800000 expected 3f800001 got 7f800001 7f800001 7f800001
  s=80000000 m=3f800000 expected bf800001 got 7f800001 7f800001 7f800001
  s=bf800000 m=40490fdb expected c0490fdc got 7f800001 7f800001 7f800001
  s=3f800000 m=c0490fdb expected 40490fdc got 7f800001 7f800001 7f800001
  s=00000000 m=7f7fffff expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=00800000 expected 80800001 got 7f800001 7f800001 7f800001
  s=80000000 m=7f800000 expected ff800001 got 7f800001 7f800001 7f800001
  s=00000000 m=7fc00000 expected 7fc00001 got 7f800001 7f800001 7f800001
  s=80000000 m=ffc00001 expected ffc00002 got 7f800001 7f800001 7f800001
  s=7fc00000 m=12345678 expected 12345679 got 7f800001 7f800001 7f800001
  s=deadbeef m=cafebabe expected cafebabf got 7f800001 7f800001 7f800001

driver JIT: 19/20 inputs wrong over 3 runs
  s=00000000 m=00000000 expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=00000000 expected 80000001 got 7f800001 7f800001 7f800001
  s=00000000 m=80000000 expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=80000000 expected 80000001 got 7f800001 7f800001 7f800001
  s=00000000 m=007fffff expected 00800000 got 7f800001 7f800001 7f800001
  s=80000000 m=007fffff expected 80800000 got 7f800001 7f800001 7f800001
  s=00000000 m=00000001 expected 00000002 got 7f800001 7f800001 7f800001
  s=80000000 m=80000001 expected 80000002 got 7f800001 7f800001 7f800001
  s=00000000 m=3f800000 expected 3f800001 got 7f800001 7f800001 7f800001
  s=80000000 m=3f800000 expected bf800001 got 7f800001 7f800001 7f800001
  s=bf800000 m=40490fdb expected c0490fdc got 7f800001 7f800001 7f800001
  s=3f800000 m=c0490fdb expected 40490fdc got 7f800001 7f800001 7f800001
  s=00000000 m=7f7fffff expected 7f800000 got 7f800001 7f800001 7f800001
  s=80000000 m=00800000 expected 80800001 got 7f800001 7f800001 7f800001
  s=80000000 m=7f800000 expected ff800001 got 7f800001 7f800001 7f800001
  s=00000000 m=7fc00000 expected 7fc00001 got 7f800001 7f800001 7f800001
  s=80000000 m=ffc00001 expected ffc00002 got 7f800001 7f800001 7f800001
  s=7fc00000 m=12345678 expected 12345679 got 7f800001 7f800001 7f800001
  s=deadbeef m=cafebabe expected cafebabf got 7f800001 7f800001 7f800001
```

## run.py with ptxas 12.1.105 (summary lines)

```
GPU: NVIDIA GeForce RTX 4070 Laptop GPU (sm_89), driver CUDA 13.5
ptxas -O0: 0/20 inputs wrong over 3 runs
ptxas -O3: 0/20 inputs wrong over 3 runs
driver JIT: 19/20 inputs wrong over 3 runs
```

## run.py with ptxas 12.2.91 (summary lines)

```
GPU: NVIDIA GeForce RTX 4070 Laptop GPU (sm_89), driver CUDA 13.5
ptxas -O0: 0/20 inputs wrong over 3 runs
ptxas -O3: 19/20 inputs wrong over 3 runs
driver JIT: 20/20 inputs wrong over 3 runs
```

With run.py the wrong value was 7f800001 in every run, including 5 separate processes,
where this kernel is the first one launched. When other kernels run first, the wrong
values change from run to run (see `variants.md`).

## repro.cu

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
i=0 x=0        y=1      out=1        7         expected 1        7         ok
i=1 x=-0       y=-1     out=-0       1         expected -0       1         ok
i=2 x=1        y=-3     out=-1       0         expected -1       0         ok
i=3 x=-2.5     y=4      out=2.5      3.5       expected 2.5      3.5       ok
i=4 x=3e-40    y=-1     out=-3e-40   1         expected -3e-40   1         ok
i=5 x=1e+30    y=0      out=1e+30    1e+30     expected 1e+30    1e+30     ok
i=6 x=inf      y=-0     out=-inf     -inf      expected -inf     -inf      ok
i=7 x=0        y=-0     out=-0       1         expected -0       1         ok
PASS: 0 of 8 wrong
```

## A100, H200 and RTX PRO 6000 Blackwell

These ran with CUDA 13.3.1 (nvcc and ptxas V13.3.73) and driver 610.57.04. On each
GPU I ran:

```
nvcc -O3 -arch=$ARCH repro.cu -o repro && ./repro
nvcc -O3 -arch=$ARCH -Xptxas -O0 repro.cu -o repro0 && ./repro0
python3 run.py
```

`$ARCH` is the GPU's own architecture. On the H200 I also built with `-arch=sm_90a`. With
`-Xptxas -O0`, every GPU printed `PASS: 0 of 8 wrong`. On every GPU `run.py` printed the
same three summary lines, and every wrong value was 7f800001:

```
ptxas -O0: 0/20 inputs wrong over 3 runs
ptxas -O3: 19/20 inputs wrong over 3 runs
driver JIT: 19/20 inputs wrong over 3 runs
```

The `repro.cu` output at nvcc -O3 differs between GPUs.

A100-SXM4-80GB (sm_80). The select always gives 1 and the guarded store never runs:

```
i=0 x=0        y=1      out=1        7         expected 1        7         ok
i=1 x=-0       y=-1     out=1        7         expected -0       1         WRONG
i=2 x=1        y=-3     out=1        7         expected -1       0         WRONG
i=3 x=-2.5     y=4      out=1        7         expected 2.5      3.5       WRONG
i=4 x=3e-40    y=-1     out=1        7         expected -3e-40   1         WRONG
i=5 x=1e+30    y=0      out=1        7         expected 1e+30    1e+30     WRONG
i=6 x=inf      y=-0     out=1        7         expected -inf     -inf      WRONG
i=7 x=0        y=-0     out=1        7         expected -0       1         WRONG
FAIL: 7 of 8 wrong
```

H200 (sm_90), `-arch=sm_90`. Neither store runs; the output buffer keeps its initial 7:

```
i=0 x=0        y=1      out=7        7         expected 1        7         WRONG
i=1 x=-0       y=-1     out=7        7         expected -0       1         WRONG
i=2 x=1        y=-3     out=7        7         expected -1       0         WRONG
i=3 x=-2.5     y=4      out=7        7         expected 2.5      3.5       WRONG
i=4 x=3e-40    y=-1     out=7        7         expected -3e-40   1         WRONG
i=5 x=1e+30    y=0      out=7        7         expected 1e+30    1e+30     WRONG
i=6 x=inf      y=-0     out=7        7         expected -inf     -inf      WRONG
i=7 x=0        y=-0     out=7        7         expected -0       1         WRONG
FAIL: 8 of 8 wrong
```

H200 (sm_90), `-arch=sm_90a`:

```
i=0 x=0        y=1      out=1        7         expected 1        7         ok
i=1 x=-0       y=-1     out=1        2         expected -0       1         WRONG
i=2 x=1        y=-3     out=1        2         expected -1       0         WRONG
i=3 x=-2.5     y=4      out=1        2         expected 2.5      3.5       WRONG
i=4 x=3e-40    y=-1     out=1        2         expected -3e-40   1         WRONG
i=5 x=1e+30    y=0      out=1        2         expected 1e+30    1e+30     WRONG
i=6 x=inf      y=-0     out=1        2         expected -inf     -inf      WRONG
i=7 x=0        y=-0     out=1        2         expected -0       1         WRONG
FAIL: 7 of 8 wrong
```

RTX PRO 6000 Blackwell Server Edition (sm_120). The select always gives 1; the guarded
store writes the right value:

```
i=0 x=0        y=1      out=1        7         expected 1        7         ok
i=1 x=-0       y=-1     out=1        1         expected -0       1         WRONG
i=2 x=1        y=-3     out=1        0         expected -1       0         WRONG
i=3 x=-2.5     y=4      out=1        3.5       expected 2.5      3.5       WRONG
i=4 x=3e-40    y=-1     out=1        1         expected -3e-40   1         WRONG
i=5 x=1e+30    y=0      out=1        1e+30     expected 1e+30    1e+30     WRONG
i=6 x=inf      y=-0     out=1        -inf      expected -inf     -inf      WRONG
i=7 x=0        y=-0     out=1        1         expected -0       1         WRONG
FAIL: 7 of 8 wrong
```
