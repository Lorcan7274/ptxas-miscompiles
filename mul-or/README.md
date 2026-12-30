# Multiply, then or

Reported to NVIDIA as bug 7367723 (2026-12-30).

```cpp
out = ((x | 3u) * (y | 3u)) | 3u;   // x = y = 0: 12, should be 11
```

When `a` and `b` both end in the bits 11, `a * b` ends in 01, so `| 3` is the same as
`+ 2`. ptxas 13.3.73 and older emit `IMAD a, b, 0x2`. From 13.4.59 it emits
`IMAD a, b, 0x3`, which is one too large for every input.

- [repro.cu](repro.cu) checks itself: FAIL with `nvcc`, PASS with `nvcc -Xptxas -O0`.
- [mul-or.ptx](mul-or.ptx) is the same in five PTX instructions; [results.txt](results.txt)
  has it for every release.
- [variants.cu](variants.cu) tries 547 forms. 26 are wrong: the factors and the constant of
  the `or` must all end in 11. 64-bit and `(4*x + 3) * (4*y + 3) | 3` are wrong too.

Run on an RTX 4070 Laptop (sm_89) and an RTX Spark N1X (sm_121). The SASS has the same
`IMAD` for sm_75 to sm_121.
