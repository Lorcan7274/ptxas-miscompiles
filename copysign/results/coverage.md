# Coverage

Output of `check.sh` for every ptxas version in `environment.md`, for sm_75 to sm_120 at
-O0 to -O3. Rows are missing where a ptxas version does not support that architecture.

A cell is FAIL if the SASS reads a register that nothing wrote before (from nvdisasm's
register life ranges), or a select reads a predicate its compare did not set, or fewer
than 2 of the kernel's 2 loads remain. CRASH means ptxas itself died with a signal.
Cubins from 12.x were disassembled with nvdisasm 12.9.88 and cubins from 13.x with
nvdisasm 13.5.76, because nvdisasm only analyzes dataflow for its own major version.
Every cell was fully checked (0 unchecked).

Summary:
- ptxas 12.0.140 and 12.1.105 are correct for all three inputs.
- Every version from 12.2.91 to 13.5.79 fails at -O1, -O2 and -O3 on every architecture
  it supports. -O0 is always correct.
- On `crash.ptx`, every version from 12.2.91 to 13.5.79 crashes with SIGSEGV at -O1.

## repro.ptx

```
$ ./check.sh
PTX: repro.ptx

| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.0.140 | sm_75 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_80 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_86 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_89 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_90 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_75 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_80 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_86 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_89 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_90 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.2.91 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |

258 FAIL, 0 unchecked
```

## crash.ptx

```
$ PTX=crash.ptx MIN_LDG=0 ./check.sh
PTX: crash.ptx

| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.0.140 | sm_75 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.0.140 | sm_80 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.0.140 | sm_86 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.0.140 | sm_89 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.0.140 | sm_90 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.1.105 | sm_75 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.1.105 | sm_80 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.1.105 | sm_86 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.1.105 | sm_89 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.1.105 | sm_90 | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) | PASS (0 LDG) |
| V12.2.91 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_75 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_80 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_86 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_89 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_90 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_100 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_120 | PASS (0 LDG) | CRASH (signal 11) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |

258 FAIL, 0 unchecked
```

## repro.cu

PTX from `nvcc -O3 -arch=sm_89 -ptx repro.cu` (nvcc 13.5), assembled by each ptxas. Older
front ends were not tried.

```
$ PTX=repro_cu.ptx ./check.sh
PTX: repro_cu.ptx

| ptxas | arch | -O0 | -O1 | -O2 | -O3 |
|---|---|---|---|---|---|
| V13.5.79 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.5.79 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.5.79 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.5.79 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.5.79 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.0.140 | sm_75 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_80 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_86 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_89 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.0.140 | sm_90 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_75 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_80 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_86 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_89 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.1.105 | sm_90 | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) | PASS (2 LDG) |
| V12.2.91 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.2.91 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.91 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.2.140 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.2.140 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.2.140 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.3.107 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.3.107 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.3.107 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.4.131 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.4.131 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.4.131 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.5.82 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.5.82 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.5.82 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.6.85 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.6.85 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.6.85 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.8.93 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.8.93 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.8.93 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.8.93 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.8.93 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.9.86 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V12.9.86 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V12.9.86 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.9.86 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V12.9.86 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.0.88 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.0.88 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.0.88 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.0.88 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.0.88 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.1.115 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.1.115 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.1.115 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.1.115 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.1.115 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.2.86 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.2.86 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.2.86 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.2.86 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.2.86 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.3.73 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.3.73 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.3.73 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.3.73 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.3.73 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.4.92 | sm_75 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0) | FAIL (0 LDG, reads unwritten R0) |
| V13.4.92 | sm_80 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_86 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_89 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) | FAIL (0 LDG, reads unwritten R0 P1) |
| V13.4.92 | sm_90 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.4.92 | sm_100 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |
| V13.4.92 | sm_120 | PASS (2 LDG) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) | FAIL (0 LDG, reads unwritten P1) |

258 FAIL, 0 unchecked
```
