# Unsigned conversion done as signed

Not yet reported to NVIDIA. Only seen in code built with Clang; nvcc writes different PTX and
is correct.

| file | C++ | result | should be |
|---|---|---|---|
| [bfe.cu](bfe.cu) | `(float)(unsigned)(int)(signed char)(x >> 8)`, byte 0x80 | -128 | 4294967296 |
| [abs.cu](abs.cu) | `(float)abs((int)s)`, `s` a short, -32768 | -32768 | 32768 |

The PTX is `bfe.s32` then `cvt.rn.f32.u32`, and `abs.s16` then `cvt.rn.f32.u16`. At -O3 ptxas
emits `I2F.S8` and `I2F.S16` for them, in every release from 12.3.107 to 13.5.79. At -O0 the
conversions are unsigned.

Run on an RTX Spark N1X (sm_121) with Clang 22.1.2.
