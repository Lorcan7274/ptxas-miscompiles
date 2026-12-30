# Variants

Small PTX variants of `repro.ptx`, one change each. The PTX for every row is in
`results/variants/`. All runs used ptxas 13.5.79 for sm_89 and an RTX 4070 Laptop GPU
(driver 620.85.02).

Columns:
- **GPU**: each kernel was built with ptxas -O1, -O2 and -O3 and run through the
  driver JIT, then compared with the same PTX built at ptxas -O0. 134 inputs, each run
  twice (268 results): ±0, subnormals, normals, max, infinities, NaNs and random bits,
  plus f64 and f16 values. A number is how many results differ from -O0. SEGV means
  ptxas crashed.
- **check.sh**: the static verdict at -O1, -O2 and -O3 (F = FAIL, p = PASS, ? = ptxas
  crashed), from `PTX=<file> ARCHS=sm_89 MIN_LDG=0 ./check.sh`.

For `abs` and `neg`, results where the input is a NaN are not counted. Those differ
between -O0 and -O3 only in the NaN payload (-O0 returns the canonical NaN, -O3 keeps the
input payload). PTX leaves the NaN result of abs and neg unspecified, and the compare
gives the same answer either way.

The wrong counts change from run to run in this sweep (for `orig`, 248 in one run and
172 to 174 in another). Many kernels run one after another here, so the registers that
the miscompiled code reads hold different leftover values.

| variant | file | result | O1 | O2 | O3 | JIT | check.sh O1 O2 O3 |
|---|---|---|---|---|---|---|---|
| orig | `orig.ptx` | **wrong** | 174 | 172 | 172 | 172 | F F F |
| op: abs.f32 | `op_abs.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: neg.f32 | `op_neg.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: mov.b32 | `op_mov.b32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: and.b32 | `op_and.b32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: or.b32 | `op_or.b32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: xor.b32 | `op_xor.b32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: min.f32 | `op_min.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: max.f32 | `op_max.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: add.f32 | `op_add.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: mul.f32 | `op_mul.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: add.s32 | `op_add.s32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: cvt.rzi.f32 | `op_cvt.rzi.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: cvt.rn.f32.s32 | `op_cvt.rn.f32.s32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: abs.ftz.f32 | `op_abs.ftz.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: neg.ftz.f32 | `op_neg.ftz.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: sqrt.approx | `op_sqrt.approx.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: lop3 and/or | `op_lop3_and_or.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| op: copysign args swapped | `op_copysign_args_swapped.ptx` | **wrong** | 268 | 258 | 212 | 212 | F F F |
| op: copysign same reg | `op_copysign_same_reg.ptx` | **wrong** | SEGV | 268 | 268 | 268 | ? F F |
| cmp: setp.ne.b32 (+@!p) | `cmp_setp.ne.b32_p.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.eq.s32 | `cmp_setp.eq.s32.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| cmp: setp.eq.u32 | `cmp_setp.eq.u32.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| cmp: setp.eq.b32 const 5 | `cmp_setp.eq.b32_const_5.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.eq.b32 const 0x80000000 | `cmp_setp.eq.b32_const_0x80000000.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.eq.b32 vs reg r1 | `cmp_setp.eq.b32_vs_reg_r1.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.lt.s32 | `cmp_setp.lt.s32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.eq.f32 | `cmp_setp.eq.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| cmp: setp.equ.f32 | `cmp_setp.equ.f32.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| sel: selp.b32 | `sel_selp.b32.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| sel: selp.u32 | `sel_selp.u32.ptx` | **wrong** | 212 | 248 | 248 | 248 | F F F |
| sel: selp.f32 const 1.0 | `sel_selp.f32_const_1.0.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| sel: selp.f32 const 0 | `sel_selp.f32_const_0.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| sel: selp.b32 const 7 | `sel_selp.b32_const_7.ptx` | **wrong** | 268 | 268 | 268 | 268 | F F F |
| sel: selp swapped | `sel_selp_swapped.ptx` | **wrong** | 198 | 197 | 197 | 196 | F F F |
| sel: selp reg/reg | `sel_selp_reg_reg.ptx` | **wrong** | 246 | 246 | 246 | 246 | F F F |
| br: @!p1 | `br_p1.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| br: bra.uni | `br_bra.uni.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| blk: xor+mul | `blk_xor_mul.ptx` | **wrong** | 248 | 248 | 215 | 248 | F F F |
| blk: extra store | `blk_extra_store.ptx` | **wrong** | 162 | 162 | 162 | 162 | F F F |
| blk: empty-ish (mov) | `blk_empty_ish_mov.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| blk: uses r1 | `blk_uses_r1.ptx` | **wrong** | 210 | 210 | 210 | 210 | F F F |
| blk: predicated not branch | `blk_predicated_not_branch.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| ld: global.nc | `ld_global.nc.ptx` | **wrong** | SEGV | 248 | 248 | 248 | ? F F |
| ld: one load, r2=r1+tid | `ld_one_load_r2_r1_tid.ptx` | **wrong** | SEGV | 268 | 268 | 268 | ? F F |
| ld: tid only (no loads) | `ld_tid_only_no_loads.ptx` | **wrong** | SEGV | 268 | 268 | 268 | ? F F |
| ld: volatile | `ld_volatile.ptx` | **wrong** | 248 | 248 | 173 | 172 | F F F |
| ld: global.v2 | `ld_global.v2.ptx` | **wrong** | SEGV | 248 | 248 | 248 | ? F F |
| ld: shared (copied from global) | `ld_shared_copied_from_global.ptx` | **wrong** | 248 | 248 | 248 | 248 | F F F |
| pred: selp p1, bra p2 (dup setp) | `pred_selp_p1_bra_p2_dup_setp.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| pred: selp p1, bra on setp.ne @! | `pred_selp_p1_bra_on_setp.ne.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| pred: bra p1, selp on unrelated p2 | `pred_bra_p1_selp_on_unrelated_p2.ptx` | correct | 0 | 0 | 0 | 0 | F F F (false positive, see notes) |
| pred: selp p1, bra on unrelated p2 | `pred_selp_p1_bra_on_unrelated_p2.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| pred: selp in both arms (no selp before) | `pred_selp_in_both_arms_no_selp_before.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| dup copysign for branch | `dup_copysign_for_branch.ptx` | **wrong** | 113 | 113 | 113 | 113 | F F F |
| selp after branch target (join) | `selp_after_branch_target_join.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: orig | `f64_orig.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: setp.eq.s64 | `f64_setp.eq.s64.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: selp.b64 | `f64_selp.b64.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: setp.eq.f64 | `f64_setp.eq.f64.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: no branch | `f64_no_branch.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f64: abs instead of copysign | `f64_abs_instead_of_copysign.ptx` | correct | 0 | 0 | 0 | 0 | p p p |
| f16 in, cvt to f32, copysign.f32 | `f16_in_cvt_to_f32_copysign.f32.ptx` | **wrong** | 264 | 264 | 264 | 264 | F F F |

## What triggers it

All of these are needed:
- `copysign.f32`. abs, neg, mov, and/or/xor, min/max, add/mul, cvt and sqrt in its place
  are correct. So is copysign written as integer and/or.
- `setp.eq` of the copysign result against 0, as `.b32`, `.s32` or `.u32`. ne, lt, other
  constants, a register operand and float compares are correct.
- a `selp` on that predicate. Its type (`.f32`, `.b32`, `.u32`), constant (except 0) and
  operand order do not matter.
- a real branch on the same predicate (`@p` or `@!p`). `bra.uni`, a predicated
  instruction instead of a branch, and a branch over a block that does nothing are
  correct.

How the values reach copysign does not matter: global, `ld.global.nc`, volatile,
vector and shared loads, f16 values converted to f32, and no loads at all (`%tid.x`)
all fail. Two copysigns of the same inputs, one for the select and one for the branch,
also fail, even though the loads stay in that case.

## Not affected

- **f64.** `copysign.f64` + `setp.eq.b64` + `selp.f64` + branch is correct, by hand and
  from LLVM (`llvm_copysign_f64.ll`).
- **f16.** PTX has no `copysign` for f16, bf16 or f16x2 (ptxas rejects them). LLVM lowers
  `llvm.copysign.f16` to abs, neg and a select on the sign bit (`llvm_copysign_f16.ll`), and
  that code is correct.

## ptxas crash

ptxas segfaults at -O1 (not -O0, -O2 or -O3) on five of these variants: copysign with
the same register twice, `ld.global.nc`, `ld.global.v2`, one load, and no loads. See
`crash.ptx` and the crash table in `coverage.md`. At -O2, -O3 and in the JIT the same
kernels compile and give wrong results.

## Static check limit

`check.sh` gives one false positive here: `pred: bra p1, selp on unrelated p2`, where the
select's predicate deliberately tests a different value. Its select check assumes the
predicate tests the selected value. The GPU shows that variant is correct.

## Not verified

- `ld.param` and `ld.const` as the source of the copysign operands.
- A larger kernel or a loop around the pattern.
