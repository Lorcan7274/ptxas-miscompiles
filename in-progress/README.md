# In progress

Wrong in ptxas 12.8.93 to 13.5.79 at -O2 and -O3, correct at -O0.

- `shl32-or`: `w = (w << 32) | y` on one side of a branch, then `w >> 32`, gives `y`.
  No small C++ yet.
- `unpack-hi-loop`: the high half of a 64-bit product, taken with `mov.b64 {_, hi}` in a loop.
  Only reached with `nvcc -Xcicc -O0`.
- `neg-abs-compare`: `-abs(x) > C` with a negative `C` is always false. `m.cu` shows it from C++ with
  `nvcc -arch=sm_121` (13.4.92); for sm_75 to sm_90 nvcc writes other PTX.
