#!/usr/bin/env bash
# Optional, read-only inspection of LUMEN logs. No dependence in the solver.
set -euo pipefail
shopt -s nullglob
root=${1:?material directory required}
cd "$root"
logs=(LOG/Bbar.*.out LOG/Bbar.*.err Bbar.out Bbar_files/r-Bbar_*bse* Bbar_files/l-Bbar* Bbar_files/l-*_CPU_1)
if ! ((${#logs[@]}));then echo 'No Bbar text logs found in this layout.';exit 0;fi
readarray -t latest < <(for p in "${logs[@]}";do
    [[ -f $p && ! -L $p ]] && stat -c '%Y %n' "$p" || true
done | sort -nr | head -10 | cut -d' ' -f2-)
declare -A donejob
for f in "${latest[@]}";do
    [[ -f $f && ! -L $f ]] || continue
    if [[ $f =~ ^LOG/Bbar\.([0-9]+)\.(out|err)$ ]]; then
        job=${BASH_REMATCH[1]}
        if [[ -z ${donejob[$job]:-} ]] && command -v sacct >/dev/null;then
            sacct -j "$job" --format=JobID,JobName,State,ExitCode,Elapsed,NNodes,MaxRSS -P || true
            donejob[$job]=1
        fi
    fi
    printf '\n=== %s ===\n' "$f"
    tail -c 6144 -- "$f" | LC_ALL=C tr -cd '\11\12\15\40-\176'
done
