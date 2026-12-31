#!/usr/bin/env bash
# Optional. Use on a machine with GitHub access. Only input data are used by external.sh.
set -euo pipefail
umask 077
cd "$(dirname "$(readlink -f "$0")")"
mkdir -p vendor
get_inputs(){
    local url=$1 pin=$2 dest=$3
    shift 3
    [[ ! -e "$dest" ]] || { echo "Keeping existing $dest. Inspect it before use.";return; }
    local tmp
    tmp=$(mktemp -d "$PWD/vendor/new-XXXXXXXX")
    git -C "$tmp" init -q
    git -C "$tmp" remote add origin "$url"
    git -C "$tmp" sparse-checkout init --cone
    git -C "$tmp" sparse-checkout set "$@"
    git -C "$tmp" fetch --depth=1 --filter=blob:none origin "$pin"
    git -C "$tmp" checkout --detach -q FETCH_HEAD
    [[ $(git -C "$tmp" rev-parse HEAD) == "$pin" ]]
    mv -Tn "$tmp" "$dest"
    [[ ! -d $tmp ]]
    printf 'Staged %s at %s\n' "$dest" "$pin"
}
case ${1:-help} in
 water|silicon|both) ;;
 *) echo 'bash examples.sh water | silicon | both'; exit 2 ;;
esac
if [[ $1 != silicon ]]; then
    get_inputs https://github.com/cp2k/cp2k-examples.git d71583a411a0a7d8557e94a24b87a3ceb87ec34e vendor/cp2k-examples gw/1_H2O_GW100
fi
if [[ $1 != water ]]; then
    get_inputs https://github.com/BerkeleyGW/BerkeleyGW-examples.git 73d0f1fe38207e6e92908704f41340f15b3eca93 vendor/BerkeleyGW-examples DFT/pseudo/ld1 DFT/silicon DFT/silicon_SOC
fi
