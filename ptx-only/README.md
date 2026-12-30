# PTX only

Eleven PTX kernels that ptxas gets wrong, found by `tools/ptxfuzz`, with no C++ that
triggers them. Not reported to NVIDIA.

The expected value is worked out in the comment at the top of each file. Results for all 16
releases, 12.0.140 to 13.5.79, are in [results.txt](results.txt).

| file | what goes wrong at -O1 and above | releases |
|---|---|---|
| `abs-phi-icmp.ptx` | `abs.f32` is done as an integer `IABS`, so -0.0 stays -0.0 | all 16 |
| `neg-phi-icmp.ptx` | The same with `neg.f32`: an integer compare misses the sign bit it sets | all 16 |
| `selb32-fcmp.ptx` | ffffffff from `selp.b32` is a NaN, but a float compare treats it as an integer | all 16 |
| `selb32-floor-fuzz.ptx` | An integer 0 or 1 from `selp.b32`, rounded down as a float, becomes 1.0. Not reduced | all 16 |
| `cvt-rzi-rounding.ptx` | `cvt.rzi.u32.f32` rounds to nearest: 1.57 becomes 2 | all 16 |
| `set-int-as-float.ptx` | ffffffff from `set.eq.u32.s32` is a NaN, but a float compare treats it as "true" | all 16 |
| `set-float-as-int.ptx` | 3f800000 from `set.ge.f32.f32`, converted as an integer, gives 1 | all 16 |
| `set-int-eq-one.ptx` | ffffffff from `set.ge.u32.s32` compares equal to 1 | 12.0.140 to 13.3.73 |
| `branch-one-or-ones.ptx` | A branch storing 3f800000 or ffffffff stores ffffffff on both sides | 12.0.140 to 13.3.73 |
| `predset.ptx` | `@p set.neu.f32.f32 d, ...` changes `d` when `p` is false | all 16, at -O0 too |
| `predtestp.ptx` | `@p testp.finite.f32 q, x` changes `q` when `p` is false | all 16, at -O0 too |

## Notes

- The last two are wrong at every level, so each is compared with the `-ref` file beside
  it, which writes the guard as a branch.
- These are PTX only. I looked for C++ that triggers `cvt-rzi-rounding.ptx` and found none;
  I have not looked for the others. A related conversion bug that does have C++ is in
  [../cvt-round-trip](../cvt-round-trip).
- `set-int-eq-one.ptx` and `branch-one-or-ones.ptx` look like FuzzX's m013 and m085. Some of
  the others may be known to NVIDIA as well.
- Run on an RTX 4070 Laptop (sm_89, all 16 releases) and on an RTX Spark N1X (sm_121, the ten
  releases from 12.8.93 that can target it). Same results on both.
