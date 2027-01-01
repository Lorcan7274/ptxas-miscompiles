# Byte read after a select

Not yet reported to NVIDIA.

```cpp
uint32_t type = type_of(info_of(word));     // byte 2 of word
uint32_t v = word ? word : fallback;
for (...) switch (type) { ... }             // word = 0, fallback = 65536: takes case 1, should be case 0
```

ptxas puts `v` in the register of `word` and reads the byte after that, so it tests a byte of
`v`:

```
@!P0 LDG.E R0, [R2.64+0x4]     // the select overwrites R0
     PRMT R4, R0, 0x7772, RZ   // byte 2, from the new R0
```

- [repro.cu](repro.cu) is the code above: 64 of 256 wrong, every `word` of 0.
- [repro-hash.cu](repro-hash.cu) has a hash in the loop instead of the `switch`.
- [byte-after-select.ptx](byte-after-select.ptx) is the same without the loop.
  [shift-ok.ptx](shift-ok.ptx) takes the byte with `shr` and `and` and is correct.

Both programs fail with `nvcc -arch=sm_100` and pass with `-Xptxas -O0`. They pass without
`-arch`, because nvcc 13.4.92 writes the `prmt` for sm_100 and newer only. `(x >> 16) & 255`
is correct.

Wrong at -O1 to -O3 in ptxas 12.8.93 to 13.5.79 and with the driver JIT. Run on an RTX Spark
N1X (sm_121). Looks like [overwritten-register](../overwritten-register/), not shown to be the
same.
