# Limerence v1.0b  ·  Beta01 integration experiments

Use this small package alongside the original branch directories. It contains a MoSSe_SOC quasiparticle handoff test, three external examples, an archive auditor and separate branch briefs. It is an integration aid. It does not install a complete GW–Floquet application, change an existing job or modify the original GW result.

## 1. Run the independent MoSSe_SOC handoff

From a directory on the cluster shared by the login and compute nodes, extract the ZIP and run

```bash
unzip Lime_Beta01.zip
cd Lime_Beta01
bash submit.sh mosse
```

The defaults are the paths in GW02 job 145077. Override them only if data have moved. Supply absolute paths.

```bash
export LIME_SAVE=/scratch/pillai/FLAnalysis/outs/MoSSe_SOC.save/SAVE
export LIME_PRED=/scratch/pillai/Limerence/Lime_Benchmarker_GW02/runs/gw02-Xdv02mvO/MoSSe_SOC
```

If the scratch run was cleaned up, place the original GW02 review ZIP beside `Lime_Beta01`. In `Lime_Beta01` run these commands **instead of another GW solve**. The first command restores only the exact input manifest, solve record and independently predicted QP table to a new directory.

```bash
python3 -B restore.py ../Review_Benchmarker_GW02_gw02-Xdv02mvO.zip ./restored
export LIME_PRED="$PWD/restored"
bash submit.sh mosse
```

The original SAVE is still required. Restoring a review cannot recover wavefunctions or dielectric matrices. For other datasets, use a new experimental manifest and review code. Do not bypass the source checks.

### What will be measured

1. The job snapshots its code, squeue and sinfo. By default `bbar.sh` takes short read-only tails of nearby LUMEN Bbar logs and requests sacct for the job numbers it finds. Set `LIME_BBAR_LOGS=0` before submission to omit that diagnostic. The executable never consumes these logs.
2. `stage.py` verifies all three pinned GW02 files, every listed SAVE input, the stored one-sided derivative, complete state coverage, KS energies and QP identities. It inventories any original dielectric blocks. Identity does not establish BSE compatibility.
3. The C++ executable reads the SAVE and 976 candidate QP energies. It reconstructs the full 24 × 24 × 1 grid using stored symmetry operations. It checks each k → k + Q permutation. It writes the 36,864 vertical transitions between bands 29–36 and 37–44 to `vertical.csv` and 576 independent-pair thresholds to `edges.csv`. It checks the direct and indirect extrema against the candidate GW02 output and checks that the SAVE stayed unchanged.
4. `summary.json` with `phase=DIAGONAL_CHECKED` and `interacting_BSE=false` is the intended diagnostic result. The original Z review remains open. The y-directed optical weights use the GW02R1 spin-diagonal nonlocal-velocity approximation. They are diagnostic, with no claim of a fully relativistic oscillator strength. Momentum indexing and scalar energies do not qualify spinor gauge transport. There is no electron–hole kernel, COL, time propagation or Floquet solve in this pilot.
5. `outcome.txt` gives elapsed job seconds excluding queueing. `timing.tsv` measures the C++ handoff including its I/O. `summary.json` stores the original GW time separately. Report both components. A resumed job cannot establish a fresh all-stage time.

The job uses one c8 node with one 32-thread task. It loads the GNU, MPI, NetCDF, FFTW, OpenBLAS and Python modules listed in `run.job`. Set `LIME_CUSTOM_ENV=1` for an already loaded compatible environment. The computational path is C++17. Python 3 handles file checks and collection once per job using its standard library. No jq, pip, Julia startup inside loops or administrative changes are needed.

## 2. Independent example jobs

Use `bash examples.sh both` in the extracted directory on a machine with Git and GitHub access, then copy the directory including `vendor` to shared storage if needed. It fetches fixed revisions with sparse checkout and leaves existing folders alone. Alternatively export `CP2K_EXAMPLES` and `BGW_EXAMPLES` as absolute paths to upstream example checkouts. The launchers consume input data only. No upstream job scripts run. Upstream licenses apply to their respective inputs and pseudopotentials.

Load the site's MPI-enabled programs before submission. Each job inherits that environment. Paths can be supplied via `CP2K_EXE` (executable), `CP2K_DATA_DIR` (data), `QE_BIN` and `BGW_BIN` (directories). CP2K defaults to `cp2k.psmp` or `cp2k.popt`. The basis file `BASIS_def2_QZVP_RI_ALL` and `POTENTIAL` must be accessible. Silicon needs compatible `pw.x` and `pw2bgw.x`, real BerkeleyGW binaries for scalar and complex binaries for SOC. MPI launch uses `srun`. No builds or downloads occur on the compute node.

```bash
bash examples.sh both
# With CP2K and its data available
bash submit.sh water
# With QE and BerkeleyGW available
bash submit.sh si-bse
bash submit.sh si-soc
```

| Mode | Actual calculation | Inspect |
|---|---|---|
| `water` | All-electron GW100 H₂O, G₀W₀@PBE with def2-QZVP, RI-5Z | Occupied 5, virtual 6, gap, warnings and convergence in `water.out` |
| `si` | Scalar silicon, SCF, shifted and unshifted states, epsilon and sigma | `08-sigma/eqp1.dat` by k and band |
| `si-bse` | Includes all of `si` plus fine grids, kernel and absorption | QP table, kernel and absorption curves |
| `si-soc` | Fully relativistic silicon to sigma | Inspect doublets, complex WFN, VXC and QP table |

Choose `si` for a shorter first test or `si-bse` for the longer test. Running both repeats scalar GW. The stock SOC inputs include `degeneracy_check_override`. Treat this as an installation exercise and build a matched input with complete degenerate manifolds before quantitative testing. Scalar and SOC have different pseudopotentials and meshes. Keep the two calculations independent. These jobs use one c8 node with 4 MPI ranks for water or 32 for silicon by default. For small FFT grids or an incompatible layout try `LIME_RANKS=8 bash submit.sh si-soc`. No job sets a wall-time, RAM quota, host filter or queue gate. No automatic numerical pass follows from exit 0.

* [CP2K tutorial](https://manual.cp2k.org/cp2k-2026_1-branch/methods/properties/bandstructure_gw.html) and [pinned H₂O example](https://github.com/cp2k/cp2k-examples/tree/d71583a411a0a7d8557e94a24b87a3ceb87ec34e/gw/1_H2O_GW100).
* [BerkeleyGW silicon GW](https://berkeleygw.org/documentation/tutorial/tutorial-examples-silicon/) and [BSE](https://berkeleygw.org/documentation/tutorial/silicon-bethe-salpeter-equation/). [Pinned scalar input](https://github.com/BerkeleyGW/BerkeleyGW-examples/tree/73d0f1fe38207e6e92908704f41340f15b3eca93/DFT/silicon) and [SOC input](https://github.com/BerkeleyGW/BerkeleyGW-examples/tree/73d0f1fe38207e6e92908704f41340f15b3eca93/DFT/silicon_SOC).

## 3. Review and reproduction

Each submission has a fresh directory under `runs`. On normal exit or a caught failure the job collects a small `runs/Review_Beta01_<mode>-<batch>.zip` with summaries and log tails. Inspect diagnostic text before sharing. Large binary databases remain on site. Accounting sampled just before exit may still show a running job. A hard kill can bypass the final trap. To collect manually after the job has stopped, run `python3 -IBS collect.py runs/ACTUAL_RUN_DIRECTORY`. This refreshes that run's review ZIP only.

The offline review reads both predictions and reference differences. It never runs inside the forward calculation. Reproduce the comparison in the directory containing this README with

```bash
python3 -B review.py ../Review_Benchmarker_GW02_gw02-Xdv02mvO.zip
```

For a local development check with NetCDF, FFTW, BLAS, g++ and OpenMP installed, run

```bash
mkdir -p build
bash build.sh build
g++ -std=c++17 -O2 tests/grid.cpp -o build/grid
build/grid
python3 -B tests/test_bridge.py build/bridge
bash tests/test_launch.sh
```

The synthetic NetCDF tests use NumPy and SciPy only on the development machine. The shell test uses stub binaries and fake Slurm in a temporary directory. It checks stage wiring, errors and collection, with no electronic-structure calculation. The grid unit test assigns synthetic symmetry membership. Only the cluster path reads the physical MoSSe_SOC stars.

### Source provenance

The C++ reader and optical helpers in `src` come from the supplied `Lime_Benchmarker_GW02R1.zip`. `bridge.cpp`, `diagonal.hpp`, launch and review logic are new for this experiment. The small fixture generator is derived from that benchmarker's tests. Treat the package as internal research code. The branch instructions are independent of the external software examples.

With the same C++ development headers on the include path, the optional GW slope unit test is

```bash
g++ -O2 -std=c++17 -fopenmp -Isrc tests/z_probe.cpp -o build/z_probe
build/z_probe
```

This test uses synthetic signed poles. The branch integration instructions are in `branches/Benchmarker.md`. It changes no production formula.
