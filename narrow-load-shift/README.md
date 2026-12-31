# High half of a loaded byte

Not yet reported to NVIDIA.

```cpp
unsigned v = (x[t] & 1u) ? x[t] : (unsigned)b[t];   // b is const unsigned char*
f[t] = (float)(v >> 16);                            // v = 5: 5, should be 0
```

When a register comes from an 8- or 16-bit load, ptxas can return the loaded value where the
code asks for its high bits.

- [repro-shift.cu](repro-shift.cu) is the code above: 512 of 1024 wrong.
- [repro-crash.cu](repro-crash.cu) uses the high half in an array index that is always 4. The
  kernel stops with an illegal memory access.
- [repro-unpack.cu](repro-unpack.cu) takes the high half with `memcpy`, a union and a cast.

All three pass with `nvcc -Xptxas -O0`. The PTX files show the same thing after `shr.u32`,
`mov.b32 {_, hi}`, `bfe.s32` and `shr.u16`.

Wrong at -O1 to -O3 in ptxas 12.8.93 to 13.5.79. Run on an RTX Spark N1X (sm_121).
