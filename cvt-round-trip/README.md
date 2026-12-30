# Conversion round trip

Not yet reported to NVIDIA.

```cpp
out = (unsigned)(float)(unsigned)ceilf(a);   // a = 0.25: 0, should be 1
```

At -O0 this is four instructions: `FRND.CEIL`, `F2I.U32.TRUNC`, `I2F`, `F2I.U32.TRUNC`.
At -O1 and above it is one `F2I.U32.TRUNC`, so the value is rounded toward zero. Every
release, 12.0.140 to 13.5.79.

- [repro.cu](repro.cu) checks itself: FAIL with `nvcc`, PASS with `nvcc -Xptxas -O0`.
- [cvt-ceil.ptx](cvt-ceil.ptx) and [cvt-rint.ptx](cvt-rint.ptx) are the same in PTX;
  [results.txt](results.txt) has them for every release, on the inputs in `ordinary.txt`.
- [variants.cu](variants.cu) tries 64 forms. Only `unsigned` with `float` is wrong, after
  `ceilf`, `rintf` or `nearbyintf`. Plain `(unsigned)ceilf(a)`, `int`, the 64-bit types,
  `double`, `floorf`, `roundf` and `truncf` are correct.

Run on an RTX 4070 Laptop (sm_89) and an RTX Spark N1X (sm_121). `ptx-only/cvt-rzi-rounding.ptx`
is another conversion that loses its rounding mode.
