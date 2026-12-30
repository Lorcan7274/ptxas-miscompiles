# copysign.f32 compared against zero: details

The summary is in [README.md](README.md).

## The minimal PTX

[repro.ptx](repro.ptx) reduces the pattern to 11 instructions. It computes
`c = copysign(magnitude of in[1], sign of in[0])` and stores
`bits(c) == 0 ? 0x7f800000 : bits(c) + 1`:

```
ld.global.b32 %r1, [%rd1];            // sign source
ld.global.b32 %r2, [%rd1+4];          // magnitude source
copysign.f32 %r3, %r1, %r2;
setp.eq.b32 %p1, %r3, 0;
selp.f32 %r4, 0f7F800000, %r3, %p1;
@%p1 bra DONE;
add.s32 %r4, %r4, 1;
DONE:
st.global.b32 [%rd2], %r4;
```

For in = {0x00000000, 0x007fffff}, out[0] should be 0x00800000. ptxas 13.5 at -O3 gives
0x7f800001.

Two scripts check it. [check.sh](check.sh) needs no GPU: it assembles the PTX and looks
in the SASS for registers read before they are written. [run.py](run.py) runs the PTX
on the GPU for 20 input pairs, built by ptxas at -O0 and -O3 and by the driver JIT.

```
$ ARCHS=sm_89 ./check.sh /path/to/ptxas
| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |

$ python3 run.py
ptxas -O0: 0/20 inputs wrong over 3 runs
ptxas -O3: 19/20 inputs wrong over 3 runs
driver JIT: 19/20 inputs wrong over 3 runs
```

Both excerpts are shortened. The one input that passes does so by chance: its expected
value equals the value the broken code always produces.

## What ptxas emits

Both listings are `repro.ptx` at -O3 for sm_89, without the address setup.

ptxas 12.1.105 is correct. The copysign writes R0, the compare reads R0 and writes P0,
and the select reads P0:

```
LDG.E R0, [R2.64] ;
LDG.E R5, [R2.64+0x4] ;
LOP3.LUT R0, R5, 0x80000000, R0, 0xb8, !PT ;   // copysign -> R0
ISETP.NE.U32.AND P0, PT, R0, RZ, PT ;          // compare: R0 -> P0
FSEL R7, R0, +INF , P0 ;                       // select on P0
@P0 IADD3 R7, R7, 0x1, RZ ;
STG.E [R4.64], R7 ;
```

ptxas 13.5.79 is wrong. The copysign is gone, and with it the loads. The compare reads
R0 and the select reads P1, and no instruction in the kernel writes either register:

```
ISETP.NE.U32.AND P0, PT, R0.reuse, RZ, PT ;    // R0 is never written
FSEL R5, R0, +INF , P1 ;                       // P1 is never written
@P0 IADD3 R5, R5, 0x1, RZ ;
STG.E [R2.64], R5 ;
```

The missing loads are a side effect. Other inputs keep the loads and the copysign and
still fail. With the PTX that clang emits for `repro.cu`, ptxas -O1 places the select
before its own compare, so the select reads the predicate left over from the bounds
check `i >= n`; at -O2 and -O3 it reads a predicate that is never written
([results/frontends.md](results/frontends.md)).

## What triggers it

In `repro.ptx`, changing any one of these four parts gives correct code. Later tests
showed that the first, third and fourth can each be replaced by something else (see
[Found after the report](#found-after-the-report)).

1. `copysign.f32`. Other operations in its place, including copysign written as
   integer and/or, are fine.
2. `setp.eq` of the copysign result against the constant 0, as `.b32`, `.s32` or `.u32`.
3. `selp` on that predicate. Its type and constant do not matter. With a constant of 0
   ptxas 12.3.107 and later are correct, and 12.2.91 and 12.2.140 are still wrong.
4. A divergent branch on the same predicate, `@%p` or `@!%p`. `bra.uni` and predicated
   instructions are fine.

f64 is not affected. [results/variants.md](results/variants.md) lists the 63 variants I
ran (two of them turned out to be the same file, so 62 different kernels), each compared on the GPU against its own -O0 build.

## Found after the report

Each file in [more/](more/) is correct with ptxas 12.0.140 and 12.1.105 and at -O0, and
goes wrong with every release I tried from 12.2.91 to 13.5.79 unless noted. All were run
on the RTX 4070 Laptop (sm_89).

The trigger is wider:

| file | what differs from `repro.ptx` | result at -O1 to -O3 |
|---|---|---|
| `lop3.ptx` | `lop3.b32` in place of `copysign.f32` | wrong values |
| `lop3-no-select.ptx` | `lop3.b32`, and two branches with no `selp` | wrong values |
| `select-after-join.ptx` | the `selp` comes after the branch target | wrong values |
| `compare-with-register.ptx` | the compare is against a register that holds 0 | wrong values |

I did not see nvcc or LLVM emit `lop3`, so from those compilers copysign is still the way
in. The integer and/or form of the same logic stays correct.

ptxas crashes or does not finish at its default level, -O3:

| file | what it is | result |
|---|---|---|
| `no-select-crash.ptx` | copysign, `setp.eq.u32 p, c, 0`, a branch over one `xor` | ptxas exits with SIGSEGV at -O1, -O2 and -O3 |
| `ne-no-branch-crash.ptx` | `setp.ne`, `not.pred`, `selp`, no branch | SIGSEGV at -O1, -O2 and -O3 |
| `select-swapped-crash.ptx` | `selp.f32 r, c, 0.0, p` | SIGSEGV at -O1, -O2 and -O3 from 12.3.107; wrong values with 12.2.91 |
| `long-compile.ptx` | `repro.ptx` with one more store of the copysign result | ptxas did not finish in 30 s at -O3; -O0 and 12.1.105 take a moment |
| `crash.cu` | `copysignf` and a loop that stops when the bits are 0 | `nvcc -c` reports "ptxas died due to signal 11" |
| `hang.cu` | the kernel of `repro.cu` with two pointers and no index | `nvcc -c` did not finish in 30 s |

With `-Xptxas -O0` both C++ files compile at once. A program that loads one of the
crashing PTX files through the driver JIT at its default level can be taken down with it;
use `../tools/ptxdiff.py --no-jit`, or a separate process, when trying these.

Corrections to the tables in `results/`:

- `pred_selp_in_both_arms_no_selp_before.ptx` and `selp_after_branch_target_join.ptx` are
  the same file and contain no `selp`. With a real `selp` in those places the result is
  wrong (`more/select-after-join.ptx`).
- `sel_selp.f32_const_0.ptx` is wrong with 12.2.91 and 12.2.140.
- The wrong value is not the same in every run. I have seen both 7f800001 and 7f800000,
  so the count from `run.py` can be 17, 19 or 20 of 20.

## More

- [results/variants.md](results/variants.md): every variant tried, and which ones fail.
- [results/coverage.md](results/coverage.md): each ptxas release, architecture and -O level.
- [results/frontends.md](results/frontends.md): nvcc, NVRTC, clang and llc, with commands.
- [results/gpu.md](results/gpu.md): full output from each GPU.
- [results/environment.md](results/environment.md): tool versions and checksums.
