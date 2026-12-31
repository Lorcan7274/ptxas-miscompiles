# Product of two reads of one address

Reported to NVIDIA as bug 7368458 (2026-12-30).

```cpp
// p and q point to the same buffer
float x = p[t];
q[t] = b[t];
float y = p[t];
neg[t] = (x * y < 0.0f) ? 1.0f : 0.0f;   // x = 5.75, y = -4.5: 0, should be 1
mag[t] = fabsf(x * y);                   // -25.875, should be 25.875
```

ptxas takes two float reads of one address to be the same value, even with a store between
them, and then treats their product as a square: `x * y < 0` becomes false and `fabsf` is
dropped. The product itself is right.

- [repro-memory.cu](repro-memory.cu) checks itself: FAIL with `nvcc` (504 of 1024 wrong),
  PASS with `nvcc -Xptxas -O0` and with `nvcc --fmad=false`.
- [repro.cu](repro.cu) is the same failure with two calls to one non-inlined function,
  `f(a) * f(b)`.
- [load-store-load.ptx](load-store-load.ptx) and [call-twice.ptx](call-twice.ptx) are the
  PTX nvcc writes for the two.

Also wrong with a volatile pointer and with `__syncthreads()` or `atomicAdd` between the
reads. Doubles and `__fmul_rn(x, y)` are correct.

Wrong at -O1 to -O3 in ptxas 12.8.93 to 13.5.79 and with the driver JIT. Run on an RTX Spark
N1X (sm_121) and an RTX 4070 Laptop (sm_89). Probably related to [nan-compare](../nan-compare/).
