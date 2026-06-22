# Environment Setup

This folder contains everything needed to set up the Python environments and external repository
dependencies required to run the RACLETTE tutorials.

---

## Quick Installation

For the best experience, run the commands below from this folder. They assume
[Miniconda](https://docs.conda.io/en/latest/miniconda.html) or
[Anaconda](https://www.anaconda.com/download) is already installed.

```bash
# Verify conda is available
conda --version

# Create the PyTorch environment and install all repository dependencies
./setup_envs.sh pytorch
./install.sh all unzip
```

Then activate the environment before running any tutorial:

```bash
conda activate pyvista_311_pytorch
```

> Additional details on environment options, installation levels, and available tutorials follow
> in the sections below.

---

## Conda Environments

Two conda environments cover all tutorials. Both are built with Python 3.11 and packages
installed exclusively via `pip` (not conda).

| Environment | Use |
|---|---|
| `pyvista_311` | Base — data I/O, export, visualisation, phase unwrapping, turbulence, BART reconstruction |
| `pyvista_311_pytorch` | Extended — segmentation (nnU-Net), super-resolution (4DFlowNet), FlowMRI-Net reconstruction |

### Prerequisites

Two installation backends are supported: **conda** (recommended) or **Python virtual environments**.

**Option A — conda (recommended)**

[Miniconda](https://docs.conda.io/en/latest/miniconda.html) (minimal installer) or
[Anaconda](https://www.anaconda.com/download) (full distribution) must be installed.
Conda manages the Python 3.11 version automatically.

**Option B — Python virtual environments**

No conda required, but **Python 3.11 must already be available** as `python3.11` on your PATH
(install via your system package manager, e.g. `apt install python3.11`, or
[pyenv](https://github.com/pyenv/pyenv)).

### Creating the environments

Use `setup_envs.sh`. It accepts an optional `env` argument (`base`, `pytorch`, or `all`),
an optional `--venv [dir]` flag to use virtual environments instead of conda, and an optional
`--auto-cuda` flag for automatic CUDA detection (see below).

**With conda:**
```bash
# Create both environments
./setup_envs.sh all

# Create only the base environment
./setup_envs.sh base

# Create only the PyTorch environment
./setup_envs.sh pytorch

# Create only the PyTorch environment with auto-Cuda detection
./setup_envs.sh pytorch --auto-cuda
```

To recreate an environment from scratch:
```bash
conda env remove -n pyvista_311
./setup_envs.sh base
```

**With virtual environments:**
```bash
# Create both environments under ./venvs/
./setup_envs.sh all --venv

# Specify a custom directory
./setup_envs.sh all --venv /path/to/my/venvs

# Base only
./setup_envs.sh base --venv
```

Activate a venv environment with:
```bash
source venvs/pyvista_311/bin/activate
source venvs/pyvista_311_pytorch/bin/activate
```

### CUDA version and the PyTorch environment

The default `pyvista_311_pytorch` requirements file (`pyvista_311_pytorch_requirements.txt`)
is a **exact snapshot** pinned to **CUDA 12.4 / torch 2.6.0**. It will work as-is on any
machine whose NVIDIA driver supports CUDA 12.4 (driver ≥ 550.54), but may fail or produce
unexpected behaviour on machines with a different CUDA version.

To install a PyTorch build matched to the CUDA version actually present on the machine, use
the `--auto-cuda` flag:

```bash
./setup_envs.sh pytorch --auto-cuda
```

This detects the CUDA version via `nvidia-smi`, selects the closest supported PyTorch index
(`cu118`, `cu121`, `cu124`, or `cpu` as fallback), and installs `torch` and `torchvision`
from that index. All other packages are installed from the stripped
`pyvista_311_pytorch_auto_requirements.txt` (identical to the pinned file but with
CUDA-bundled libraries and `triton` removed, as those are pulled in automatically by torch).

| Scenario | Recommended command |
|---|---|
| Machine has CUDA 12.4 (original setup) | `./setup_envs.sh pytorch` |
| Machine has a different / unknown CUDA version | `./setup_envs.sh pytorch --auto-cuda` |
| No GPU / CPU-only | `./setup_envs.sh pytorch --auto-cuda` (installs CPU torch) |

### Requirements files

| File | Description |
|---|---|
| `Requirements/pyvista_311_requirements.txt` | Exact snapshot for `pyvista_311` |
| `Requirements/pyvista_311_pytorch_requirements.txt` | Exact snapshot for `pyvista_311_pytorch` — **pinned to CUDA 12.4** |
| `Requirements/pyvista_311_pytorch_auto_requirements.txt` | CUDA-agnostic variant used by `--auto-cuda` (CUDA-bundled packages stripped) |

---

## External Repository Dependencies

Four external repositories must be placed in specific locations inside `Tutorials/` before the
tutorials that depend on them can run. Each is archived in `ArchivedRepositories/` for offline
or robust installation, and can alternatively be cloned directly from GitLab.

| Repository | Target folder | Git remote |
|---|---|---|
| `4dflow-unwrap` | `Tutorials/PostProcessing/PhaseUnwrapping/4dflow-unwrap/` | `https://gitlab.ethz.ch/ibt-cmr-public/4dflow-unwrap.git` |
| `4dflowmri-segmentation` | `Tutorials/PostProcessing/Segmentation/4dflowmri-segmentation/` | `https://gitlab.ethz.ch/ibt-cmr/publications/4dflowmri-segmentation.git` |
| `fourier_shell_analysis` | `Tutorials/PostProcessing/Superresolution/fourier_shell_analysis/` | `https://gitlab.ethz.ch/ibt-cmr/publications/fourier_shell_analysis.git` |
| `flowmri_net` | `Tutorials/Reconstruction/4DFlow/flowmri_net/` | `https://gitlab.ethz.ch/ibt-cmr/publications/flowmri_net.git` |

> **Note:** `4DFlowNet_revisited` (super-resolution network) is native tutorial material and does
> not need to be installed.

---

## Installation Levels

### Level 0 — No repositories (base environment: `pyvista_311`)

All tutorials in this group run without any external repository:

| Tutorial | Script |
|---|---|
| Data download | `DataDownload/tutorial_data_download.py` |
| Data export — DICOM | `DataExport/DICOM/tutorial_dicom_export.py` |
| Data export — HDF5 | `DataExport/H5/tutorial_h5_export.py` |
| Data export — NIfTI | `DataExport/NIFTI/tutorial_nifti_export.py` |
| Data export — NRRD | `DataExport/NRRD/tutorial_nrrd_export.py` |
| Data export — uint16 compression | `DataExport/Uint16Compression/tutorial_uint16_compression.py` |
| Data export — pv format | `DataExport/pv/tutorial_pv_export.py` |
| Data export — VTK format | `DataExport/vtk/tutorial_vtk_export.py` |
| Turbulence encoding | `PostProcessing/TurbulenceEncoding/tutorial_turbulence_encoding.py` |
| Interactive visualisation (pyvistaqt) | `PostProcessing/Visualization/pyvistaqt/` |
| 4D-flow reconstruction — BART LLR ¹ | `Reconstruction/4DFlow/tutorial_bart_llr.py` |
| 5D-flow self-gating | `Reconstruction/5DFlow/tutorial_selfgating_breathing.py` |
| 5D-flow reconstruction — BART LLR ¹ | `Reconstruction/5DFlow/tutorial_selfgated_breathing_recon_bart.py` |

¹ Requires [BART](https://mrirecon.github.io/bart/) installed separately (`TOOLBOX_PATH` env var must be set).

---

### Level 1 — Unwrapping repository (base environment: `pyvista_311`)

Install `4dflow-unwrap` in addition to Level 0 to enable:

| Tutorial | Script |
|---|---|
| Phase unwrapping | `PostProcessing/PhaseUnwrapping/tutorial_unwrapping.py` |

---

### Level 2 — All repositories (PyTorch environment: `pyvista_311_pytorch`)

Install all four repositories to enable the full set of tutorials. These also require the
`pyvista_311_pytorch` environment.

| Tutorial | Script | Requires |
|---|---|---|
| Aortic segmentation (nnU-Net) | `PostProcessing/Segmentation/tutorial_segmentation.py` | `4dflowmri-segmentation` |
| Super-resolution (4DFlowNet) | `PostProcessing/Superresolution/tutorial_superresolution_4dflownet.py` | `fourier_shell_analysis` |
| 4D-flow reconstruction — FlowMRI-Net CS-LLR | `Reconstruction/4DFlow/tutorial_flowmrinet_llr_cli.py` | `flowmri_net` |
| 4D-flow reconstruction — FlowMRI-Net SSDU | `Reconstruction/4DFlow/tutorial_flowmrinet_ssdu_cli.py` | `flowmri_net` |

---

## Installation

Use the provided `install.sh` script. It accepts two arguments:

```
./install.sh <level> <method>
```

| Argument | Options | Description |
|---|---|---|
| `level` | `none`, `unwrap`, `all` | Which repositories to install |
| `method` | `unzip`, `clone` | Install from local archive or clone from GitLab |

**Examples:**

```bash
# Install only the unwrapping repo from the local archive (no network required)
./install.sh unwrap unzip

# Install all repositories by cloning from GitLab (requires network)
./install.sh all clone

# No repositories — skip installation entirely
./install.sh none
```

### `unzip` vs `clone`

| | `unzip` | `clone` |
|---|---|---|
| Network required | No | Yes |
| Robustness | Fixed snapshot — unaffected by upstream changes | Always fetches the latest version |
| Recommended for | Reproducibility, offline use | Development, keeping up with updates |

---

## Notes

- Running `install.sh` will skip any repository that is already present in its target folder.
- To force a reinstall, remove the target folder first.
- The `4dflowmri-segmentation` archive is ~220 MB (contains the nnU-Net checkpoint). Extraction
  may take a moment.
