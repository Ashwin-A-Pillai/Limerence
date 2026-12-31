#!/usr/bin/env bash
set -euo pipefail
dest=$(realpath -e -- "${1:?Use bash build.sh existing-output-directory}")
cd "$(dirname "$(readlink -f "$0")")"
flags=(-std=c++17 -O3 -Wall -Wextra -fopenmp -ffp-contract=off -Isrc)
nc=(-lnetcdf); fft=(-lfftw3); blas=(-lopenblas)
if command -v nc-config >/dev/null; then
    read -r -a extra <<<"$(nc-config --cflags)"; flags+=("${extra[@]}")
    read -r -a nc <<<"$(nc-config --libs)"
fi
if command -v pkg-config >/dev/null && pkg-config --exists fftw3; then
    read -r -a extra <<<"$(pkg-config --cflags fftw3)"; flags+=("${extra[@]}")
    read -r -a fft <<<"$(pkg-config --libs fftw3)"
fi
if command -v pkg-config >/dev/null && pkg-config --exists openblas; then
    read -r -a blas <<<"$(pkg-config --libs openblas)"
fi
for base in "${NETCDF_DIR:-}" "${NETCDF_ROOT:-}" "${FFTW_DIR:-}" "${FFTW_ROOT:-}" "${OPENBLAS_DIR:-}" "${OPENBLAS_ROOT:-}" "${OPENBLAS_HOME:-}";do
    if [[ -n $base && -d $base ]];then flags+=("-I$base/include" "-L$base/lib64" "-L$base/lib");fi
done
if [[ -n ${LIME_LIBS:-} ]];then read -r -a blas <<< "$LIME_LIBS"; nc=();fft=();fi
g++ --version
g++ "${flags[@]}" src/bridge.cpp src/save.cpp "${nc[@]}" "${fft[@]}" "${blas[@]}" -o "$dest/bridge"
sha256sum "$dest/bridge"
