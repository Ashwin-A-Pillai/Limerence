#!/usr/bin/env bash
# Consume upstream data only. Fresh working tree per Slurm job.
set -euo pipefail
r=$PWD
mode=$1
[[ -f "$r/mode" && ! -e "$r/timing.tsv" && ! -e "$r/DFT" && ! -e "$r/water.inp" ]]
mpi=(srun -n "${SLURM_NTASKS:?}" -c 1)
printf 'stage\telapsed_s\texit\n' >"$r/timing.tsv"
fail(){ echo "$*" >&2; exit 2; }
need(){ [[ -s $1 ]] || fail "Missing output $1 in $PWD"; }
resolve(){
    local b
    b=$(command -v "$1") || fail "Load or specify $1"
    b=$(realpath -s -e "$b") || exit 2
    [[ -x $b ]] || fail "Cannot execute $b"
    printf '%s\n' "$b" >>"$r/versions.txt"
    printf '%s\n' "$b"
}
copy_input(){
    local from=$1 target=$2
    [[ -s $from && ! -e $target ]] || fail "Check input $from or collision at $target"
    cp -- "$from" "$target"
    ( cd "$r" && sha256sum "${target#"$r/"}" ) >>"$r/example-inputs.sha256"
}
link_output(){ need "$1"; ln -s "$1" "$2"; }
runstage(){
    local key=$1 output=$2 begin=$SECONDS rc=0
    shift 2
    echo "Running $key in $PWD"
    "${mpi[@]}" "$@" >"$output" 2>&1 || rc=$?
    printf '%s\t%d\t%d\n' "$key" "$((SECONDS-begin))" "$rc" >>"$r/timing.tsv"
    if ((rc));then tail -n 35 "$output" >&2;exit "$rc";fi
    need "$output"
}
source_version(){
    printf '%s\n' "$1" >>"$r/versions.txt"
    git -C "$1" rev-parse HEAD >>"$r/versions.txt" 2>/dev/null || echo 'Source without readable Git metadata' >>"$r/versions.txt"
}
if [[ $mode == water ]];then
    source_version "$CP2K_EXAMPLES"
    exe=${CP2K_EXE:-cp2k.psmp}
    if [[ -z ${CP2K_EXE:-} ]] && ! command -v "$exe" >/dev/null; then exe=cp2k.popt;fi
    exe=$(resolve "$exe")
    copy_input "$CP2K_EXAMPLES/gw/1_H2O_GW100/H2O_GW100_def2-QZVP.inp" "$r/water.inp"
    if [[ -n ${CP2K_DATA_DIR:-} ]];then
        for f in BASIS_def2_QZVP_RI_ALL POTENTIAL;do copy_input "$CP2K_DATA_DIR/$f" "$r/$f";done
    fi
    runstage water water.out "$exe" -i water.inp
    grep -q 'PROGRAM ENDED' water.out && grep -Eiq 'G0W0.*(gap|results)' water.out || fail 'Incomplete CP2K GW output'
    grep -Ei 'PROGRAM ENDED|G0W0.*(gap|results)|[56] \( (occ|vir) \)|CP2K\| version' water.out >markers.txt
    echo 'CP2K smoke complete. Inspect orbital table and convergence manually.'
    exit 0
fi
case $mode in
    si|si-bse) caseid=silicon; kind=real; upf=Si.UPF; qein=in; pp=pp_in;;
    si-soc) caseid=silicon_SOC;kind=cplx;upf=Si_FR.UPF;qein=QE.in;pp=pw2bgw.inp
       echo 'Stock spinor input uses degeneracy_check_override. Smoke only.' ;;
    *) fail "Unknown mode $mode";;
esac
source_version "$BGW_EXAMPLES"
pw=$(resolve "${QE_BIN:+$QE_BIN/}pw.x")
convert=$(resolve "${QE_BIN:+$QE_BIN/}pw2bgw.x")
stages=(01-scf 02-wfn 03-wfnq)
apps=(07-epsilon 08-sigma)
if [[ $mode != si-soc ]]; then stages+=(04-wfn_co);fi
if [[ $mode == si-bse ]];then stages+=(05-wfn_fi 06-wfnq_fi);apps+=(09-kernel 10-absorption);fi
src="$BGW_EXAMPLES/DFT/$caseid"
base="$r/DFT/$caseid"
qe=$base/ESPRESSO
pseudo=$r/DFT/pseudo/ld1
mkdir -p "$qe" "$pseudo"
copy_input "$BGW_EXAMPLES/DFT/pseudo/ld1/$upf" "$pseudo/$upf"
declare -A bin
for each in "${apps[@]}";do
    n=${each#*-}
    bin[$n]=$(resolve "${BGW_BIN:+$BGW_BIN/}$n.$kind.x")
    mkdir "$base/$each"
    copy_input "$src/$each/$n.inp" "$base/$each/$n.inp"
done
for stage in "${stages[@]}";do
    dir=$qe/$stage
    mkdir "$dir"
    copy_input "$src/ESPRESSO/$stage/$qein" "$dir/$qein"
    if [[ $stage != 01-scf || $mode == si-soc ]];then copy_input "$src/ESPRESSO/$stage/$pp" "$dir/$pp";fi
    if [[ $mode != si-soc ]];then cp "$pseudo/$upf" "$dir/";fi
done
for stage in "${stages[@]}";do
    cd "$qe/$stage"
    if [[ $stage != 01-scf ]];then
        # No shared writable restart state between distinct k meshes.
        scf=$qe/01-scf/silicon.save
        mkdir silicon.save
        for f in "$scf"/{charge-density.dat,charge-density.hdf5,data-file-schema.xml,data-file.xml,*.UPF}; do
            if [[ -s $f ]];then cp "$f" silicon.save/;fi
        done
        [[ -s silicon.save/charge-density.dat || -s silicon.save/charge-density.hdf5 ]] || fail 'Missing SCF charge density'
    fi
    runstage "$stage/pw" pw.out "$pw" -in "$qein"
    grep -q 'JOB DONE' pw.out || fail "QE did not complete $stage"
    if [[ $stage == 01-scf ]];then grep -qi 'convergence has been achieved' pw.out || fail 'SCF not converged';fi
    if [[ -f "$pp" ]];then runstage "$stage/pw2bgw" pp.out "$convert" -in "$pp";fi
done
eps=$base/07-epsilon
sig=$base/08-sigma
co=$qe/04-wfn_co/wfn.real
if [[ $mode == si-soc ]];then
    link_output "$qe/02-wfn/WFN" "$eps/WFN"
    link_output "$qe/03-wfnq/WFNq" "$eps/WFNq"
    link_output "$qe/02-wfn/WFN" "$sig/WFN_inner"
    link_output "$qe/01-scf/RHO" "$sig/RHO"
    link_output "$qe/02-wfn/VXC" "$sig/VXC"
else
    link_output "$qe/02-wfn/wfn.real" "$eps/WFN"
    link_output "$qe/03-wfnq/wfn.real" "$eps/WFNq"
    link_output "$co" "$sig/WFN_inner"
    link_output "$qe/04-wfn_co/rho.real" "$sig/RHO"
    link_output "$qe/04-wfn_co/vxc.dat" "$sig/vxc.dat"
fi
screens(){
    local key f got
    for key in eps0mat epsmat;do
        got=0
        for f in "$eps/$key" "$eps/$key.h5";do
            if [[ -s $f ]];then link_output "$f" "$1/$(basename "$f")";got=1;fi
        done
        ((got)) || fail "Missing $key"
    done
}
cd "$eps"
runstage epsilon epsilon.out "${bin[epsilon]}"
cd "$sig"
screens "$sig"
runstage sigma sigma.out "${bin[sigma]}"
need eqp1.dat
if [[ $mode == si-bse ]];then
    ker=$base/09-kernel
    abs=$base/10-absorption
    cd "$ker"
    screens "$ker"
    link_output "$co" WFN_co
    runstage kernel kernel.out "${bin[kernel]}"
    cd "$abs"
    screens "$abs"
    link_output "$co" WFN_co
    link_output "$qe/05-wfn_fi/wfn.real" WFN_fi
    link_output "$qe/06-wfnq_fi/wfn.real" WFNq_fi
    link_output "$sig/eqp1.dat" eqp_co.dat
    if [[ -s $ker/bsemat.h5 ]];then
        link_output "$ker/bsemat.h5" bsemat.h5
    else
        for f in bsedmat bsexmat;do link_output "$ker/$f" "$f";done
    fi
    runstage absorption absorption.out "${bin[absorption]}"
    find . -maxdepth 1 -type f -name 'absorption*' ! -name '*.out' ! -name '*.inp' -size +0c -print >"$r/markers.txt"
    need "$r/markers.txt"
fi
echo 'Upstream run finished. Check band coverage, QP values and spectra separately.'
