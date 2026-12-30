#!/usr/bin/env bash
# Compile a PTX file with each ptxas, arch and -O level and check the SASS for the bug. No GPU needed.
#
# FAIL if any of:
#   - a register (R, P, UR, UP) is live at kernel entry, i.e. read before anything writes it
#     (from nvdisasm's register life ranges);
#   - an FSEL/SEL reads a predicate whose nearest earlier writer does not involve the
#     selected register (the select was cut off from its compare and reads a stale or
#     unwritten predicate). This check assumes, as in these repros, that the select's
#     predicate tests the selected value; a select on a predicate that tests some other
#     value is reported as FAIL even when the code is correct;
#   - fewer LDG than MIN_LDG remain (the kernel has two global loads);
#   - ptxas itself crashes (CRASH).
# The LDG count alone is not enough: clang's PTX keeps both loads and still reads a
# never-written predicate, and at ptxas -O1 it reads a stale one.
#
# usage: ./check.sh [ptxas ...]
#   default: ptxas in PATH, /opt/cuda/bin/ptxas, and every ~/ptxas-versions/**/ptxas
# env: PTX (default repro.ptx), ARCHS, OLEVELS, MIN_LDG (default 2),
#      NVDISASM (nvdisasm for 13.x cubins), NVDISASM12 (nvdisasm for 12.x cubins)
set -u
here=$(cd "$(dirname "$0")" && pwd)
PTX=${PTX:-$here/repro.ptx}
ARCHS=${ARCHS:-"sm_75 sm_80 sm_86 sm_89 sm_90 sm_100 sm_120"}
OLEVELS=${OLEVELS:-"0 1 2 3"}
MIN_LDG=${MIN_LDG:-2}

nvd_major() { "$1" --version 2>/dev/null | grep -oE 'release [0-9]+' | grep -oE '[0-9]+'; }
find_nvdisasm() { # $1 = major version wanted
    local c
    for c in ${NVDISASM:-} ${NVDISASM12:-} "$(command -v nvdisasm)" /opt/cuda/bin/nvdisasm \
             $(find "$HOME/ptxas-versions" -name nvdisasm -type f 2>/dev/null | sort -rV); do
        [ -x "$c" ] && [ "$(nvd_major "$c")" = "$1" ] && { echo "$c"; return; }
    done
}

# Registers live at the first instruction of a function = read before any write. nvdisasm also
# reports a register that is written and read under the same guard (e.g. @P0 ... P1 / @P0 ... P1)
# as live-in, so such a register only counts if some read is unguarded or has another guard.
live_in() {
    awk '
    /\/\/ *\| *#/ {   # header row with register indices, e.g. "| # 012345  |  # 01  |"
        n = split(substr($0, index($0, "//") + 2), seg, "|")
        for (i = 2; i < n; i++) zero[i] = index(seg[i], "0")
        next
    }
    /\/\/ *\| *(GPR|PRED|UGPR|UPRED)/ {
        n = split(substr($0, index($0, "//") + 2), seg, "|")
        for (i = 2; i < n; i++) { s = seg[i]; gsub(/ /, "", s)
            kind[i] = (s == "GPR") ? "R" : (s == "PRED") ? "P" : (s == "UGPR") ? "UR" : "UP" }
        next
    }
    /^ *\/\*[0-9a-f]+\*\// {
        first = ($0 ~ /\/\*0000\*\//)
        if (first) { delete live; delete gdef; delete done }
        g = ""; if (match($0, /\*\/ +@!?U?P[0-9T]+/)) { g = substr($0, RSTART, RLENGTH); sub(/^.* /, "", g) }
        n = split(substr($0, index($0, "//") + 2), seg, "|")
        for (i = 2; i < n; i++) {
            if (!zero[i]) continue
            for (j = zero[i]; j <= length(seg[i]); j++) {
                ch = substr(seg[i], j, 1); r = kind[i] (j - zero[i])
                if (first && (ch == ":" || ch == "v" || ch == "x")) live[r] = 1
                if (!(r in live) || (r in done)) continue
                if ((ch == "v" || ch == "x") && (g == "" || !((r, g) in gdef))) { bad[r] = 1; done[r] = 1; continue }
                if (ch == "^" || ch == "x") { if (g == "") done[r] = 1; else gdef[r, g] = 1 }
            }
        }
    }
    END { for (r in bad) out = out " " r; print substr(out, 2) }'
}

# For each FSEL/SEL, the nearest earlier instruction (in address order) that writes its
# predicate must involve the selected register; prints the offending selects.
sel_pred() {
    awk '
    function setw(p, t, n,   k, chained) {
        chained = 0; for (k = 2; k <= n; k++) if (a[k] == p || a[k] == "!" p) chained = 1
        w[p] = (chained && (p in w)) ? w[p] " / " t : t
    }
    function names(t, r) { return t ~ ("(^|[^0-9A-Z])" r "([^0-9]|$)") }
    # the compare names the selected register, its 64-bit pair partner, or a register computed from it
    function related(t, r,   k, m, q, pair) {
        k = substr(r, 2) + 0; pair = "R" (k % 2 ? k - 1 : k + 1)
        if (names(t, r) || names(t, pair)) return 1
        m = split(t, q, /[^A-Z0-9]+/)
        for (k = 1; k <= m; k++) if (q[k] ~ /^R[0-9]+$/ && (q[k] in d) && (names(d[q[k]], r) || names(d[q[k]], pair))) return 1
        return 0
    }
    function strip(t) { sub(/^ *\/\*[0-9a-f]+\*\/ */, "", t); sub(/ *;.*$/, "", t); return t }
    /^ *\/\*[0-9a-f]+\*\// {
        t = strip($0); sub(/^@!?U?P[0-9T]+ +/, "", t)
        op = t; sub(/ .*/, "", op); args = t; sub(/^[^ ]+ */, "", args); gsub(/\.reuse/, "", args)
        n = split(args, a, / *, */)
        if (op ~ /^F?SEL(\.|$)/ && n >= 4) {
            pr = a[n]; sub(/^!/, "", pr)
            if (pr != "PT") {
                ok = 0
                if (pr in w) for (i = 2; i < n; i++) { x = a[i]; gsub(/[|!-]/, "", x)   # |R4|, -R4
                    if (x ~ /^R[0-9]+$/ && related(w[pr], x)) ok = 1 }
                if (!ok) out = out sprintf(" %s reads %s %s;", op, pr, (pr in w) ? "set by unrelated " w[pr] : "never set")
            }
        }
        if (a[1] ~ /^R[0-9]+$/) d[a[1]] = t
        # a writer that also reads the predicate (e.g. ISETP...EX chaining a 64-bit compare) extends it
        for (i = 1; i <= n && a[i] ~ /^!?U?P[0-9T]+$/; i++) if (a[i] !~ /T$/) setw(a[i], t, n)
        if (op ~ /^(LOP3|PLOP3)/) for (i = 1; i <= n; i++) if (a[i] ~ /^P[0-9]+$/) setw(a[i], t, n)
    }
    END { print substr(out, 2) }'
}

if [ $# -gt 0 ]; then
    ptxases=("$@")
else
    ptxases=()
    command -v ptxas >/dev/null && ptxases+=("$(command -v ptxas)")
    [ -x /opt/cuda/bin/ptxas ] && ptxases+=(/opt/cuda/bin/ptxas)
    while IFS= read -r p; do ptxases+=("$p"); done < <(find "$HOME/ptxas-versions" -name ptxas -type f 2>/dev/null | sort -V)
fi
[ ${#ptxases[@]} -gt 0 ] || { echo "no ptxas found" >&2; exit 2; }

tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
fails=0; unknown=0; seen=""
echo "PTX: $(basename "$PTX")"
echo
printf '| ptxas | arch |'; for o in $OLEVELS; do printf ' -O%s |' "$o"; done; echo
printf '|---|---|'; for o in $OLEVELS; do printf -- '---|'; done; echo
for px in "${ptxases[@]}"; do
    ver=$("$px" --version | grep -oE 'V[0-9.]+' | head -1)
    case " $seen " in *" $ver "*) continue;; esac
    seen="$seen $ver"
    # nvdisasm only runs dataflow analysis on cubins from its own major version
    nvd=$(find_nvdisasm "$(echo "$ver" | grep -oE '[0-9]+' | head -1)")
    for arch in $ARCHS; do
        # lowest PTX ISA version each arch allows, so older ptxas releases accept the file
        case $arch in sm_7*|sm_80) isa=7.0;; sm_86) isa=7.1;; sm_89|sm_90) isa=7.8;; sm_100) isa=8.6;; *) isa=8.7;; esac
        sed -e "s/^\.target .*/.target $arch/" -e "s/^\.version .*/.version $isa/" "$PTX" > "$tmp/k.ptx"
        # if the PTX needs a newer ISA than that (e.g. clang output), keep its own .version
        sed -e "s/^\.target .*/.target $arch/" "$PTX" > "$tmp/k_own.ptx"
        row="| $ver | $arch |"; any=0
        for o in $OLEVELS; do
            "$px" -arch="$arch" -O"$o" "$tmp/k.ptx" -o "$tmp/k.cubin" >/dev/null 2>"$tmp/err"; rc=$?
            if [ $rc = 255 ]; then "$px" -arch="$arch" -O"$o" "$tmp/k_own.ptx" -o "$tmp/k.cubin" >/dev/null 2>"$tmp/err"; rc=$?; fi
            if [ $rc -gt 128 ] && [ $rc -lt 255 ]; then row="$row CRASH (signal $((rc - 128))) |"; fails=$((fails + 1)); any=1; continue; fi
            if [ $rc != 0 ]; then row="$row n/a |"; continue; fi
            any=1
            if [ -z "$nvd" ]; then row="$row ? (no nvdisasm) |"; unknown=$((unknown + 1)); continue; fi
            "$nvd" -c -plr -lrm narrow "$tmp/k.cubin" > "$tmp/sass" 2>"$tmp/nvd.err"
            ldg=$(grep -c 'LDG' "$tmp/sass")
            if grep -q 'Dataflow analysis disabled' "$tmp/nvd.err"; then
                row="$row ? ($ldg LDG, no dataflow) |"; unknown=$((unknown + 1)); continue
            fi
            regs=$(live_in < "$tmp/sass")
            sel=$(sel_pred < "$tmp/sass")
            if [ -n "$regs" ]; then
                row="$row FAIL ($ldg LDG, reads unwritten $regs) |"; fails=$((fails + 1))
            elif [ -n "$sel" ]; then
                row="$row FAIL ($ldg LDG, $sel) |"; fails=$((fails + 1))
            elif [ "$ldg" -lt "$MIN_LDG" ]; then
                row="$row FAIL ($ldg LDG) |"; fails=$((fails + 1))
            else
                row="$row PASS ($ldg LDG) |"
            fi
        done
        [ $any = 1 ] && echo "$row"
    done
done
echo
echo "$fails FAIL, $unknown unchecked"
[ $fails = 0 ] && [ $unknown = 0 ]
