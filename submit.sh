#!/usr/bin/env bash
# The bridge and external smoke tests are independent. Nothing runs by extraction.
set -euo pipefail
umask 077
cd "$(dirname "$(readlink -f "$0")")"
mode=${1:-help}
root=${LIME_ROOT:-/scratch/pillai/Limerence}
export LIME_SAVE=${LIME_SAVE:-/scratch/pillai/FLAnalysis/outs/MoSSe_SOC.save/SAVE}
export LIME_PRED=${LIME_PRED:-$root/Lime_Benchmarker_GW02/runs/gw02-Xdv02mvO/MoSSe_SOC}
export CP2K_EXAMPLES=${CP2K_EXAMPLES:-$PWD/vendor/cp2k-examples}
export BGW_EXAMPLES=${BGW_EXAMPLES:-$PWD/vendor/BerkeleyGW-examples}
case $mode in
  mosse)
    [[ -r $LIME_SAVE/ns.db1 && -r $LIME_PRED/inputs.json && -r $LIME_PRED/qp.csv && -r $LIME_PRED/solve.json ]] || {
      echo "Expected SAVE under $LIME_SAVE and original GW02 output in $LIME_PRED. Set LIME_SAVE and LIME_PRED for moved data." >&2;exit 2; }
    ranks=1; cpus=32;;
  water)
    [[ -r "$CP2K_EXAMPLES/gw/1_H2O_GW100/H2O_GW100_def2-QZVP.inp" ]] || { echo 'Set CP2K_EXAMPLES or run bash examples.sh water';exit 2; }
    ranks=${LIME_RANKS:-4};cpus=1;;
  si|si-bse|si-soc)
    [[ -d "$BGW_EXAMPLES/DFT/silicon" && -d "$BGW_EXAMPLES/DFT/silicon_SOC" ]] || { echo 'Set BGW_EXAMPLES or run bash examples.sh silicon';exit 2; }
    ranks=${LIME_RANKS:-32};cpus=1;;
  *) echo 'bash submit.sh mosse | water | si | si-bse | si-soc';exit 2;;
esac
[[ $ranks =~ ^[1-9][0-9]*$ && $ranks -le 32 ]] || { echo 'Use 1–32 ranks in this one-node c8 profile.'; exit 2; }
command -v sbatch >/dev/null || { echo 'Run from the cluster login node.' >&2;exit 2; }
mkdir -p runs
d=$(mktemp -d "$PWD/runs/$mode-XXXXXXXX")
mkdir "$d/code"
cp -r src build.sh stage.py collect.py bbar.sh external.sh run.job "$d/code/"
( cd "$d/code";find . -type f -print0|sort -z|xargs -0 sha256sum ) > "$d/manifest.txt"
printf '%s\n' "$mode" > "$d/mode"
job=$(sbatch --parsable --partition=c8 --nodes=1 --ntasks="$ranks" --cpus-per-task="$cpus" \
      --job-name="Beta01-$mode" --chdir="$d" --output="$d/slurm-%j.out" "$d/code/run.job")
printf '%s\n' "$job" > "$d/job.id"
printf 'Submitted %s\nRun %s\nReview %s/Review_Beta01_%s.zip\n' "$job" "$d" "$PWD/runs" "$(basename "$d")"
