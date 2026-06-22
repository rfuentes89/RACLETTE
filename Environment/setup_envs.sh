#!/usr/bin/env bash
# -----------------------------------------------------------------------------
# RACLETTE · Realistic Synthetic Aortic 4D/5D Flow MRI
# Description : Create and populate the RACLETTE conda or virtual Python
#               environments from frozen pip requirements files
# Version     : 1.0
# Authors     : P. Dirix; S. Buoso; S. Kozerke
# License     : MIT (code) · CC-BY-NC-4.0 (data)
# Repo        : https://gitlab.ethz.ch/ibt-cmr/publications/raclette
# Dataset     : https://doi.org/10.3929/ethz-c-000799752
# Cite        : https://doi.org/10.1007/978-3-031-73281-2_15 (paper)
#               https://doi.org/10.3929/ethz-c-000799752 (dataset)
# -----------------------------------------------------------------------------
# USAGE
# setup_envs.sh — Create and populate the RACLETTE Python environments.
#
# Usage:
#   ./setup_envs.sh [env] [--venv [dir]] [--auto-cuda]
#
#   env   base     Create pyvista_311 only (base environment).
#         pytorch  Create pyvista_311_pytorch only (extended PyTorch environment).
#         all      Create both environments (default).
#
#   --venv [dir]
#         Use Python virtual environments instead of conda.
#         Environments are created under <dir> (default: ./venvs/).
#         Requires Python 3.11 to be available as 'python3.11' on PATH.
#
#   --auto-cuda
#         Auto-detect the CUDA version on this machine and install the matching
#         PyTorch build for the pyvista_311_pytorch environment. Supports
#         CUDA 11.8, 12.1, 12.4, and CPU-only fallback.
#         Without this flag, the pinned requirements (CUDA 12.4 / torch 2.6.0)
#         are used exactly as-is.
#
# With conda (default):
#   conda create -n <name> python=3.11
#   pip install -r Requirements/<name>_requirements.txt
#
# With --venv:
#   python3.11 -m venv <dir>/<name>
#   <dir>/<name>/bin/pip install -r Requirements/<name>_requirements.txt
#
# Requirements files were generated with 'pip freeze' from the original
# installations and are stored in Requirements/.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REQ_DIR="$SCRIPT_DIR/Requirements"

TORCH_VERSION="2.6.0"
TORCHVISION_VERSION="0.21.0"
PYTORCH_INDEX_BASE="https://download.pytorch.org/whl"

# ---------------------------------------------------------------------------
# Parse arguments
# ---------------------------------------------------------------------------
ENV="all"
USE_VENV=false
AUTO_CUDA=false
VENV_DIR="$SCRIPT_DIR/venvs"

for arg in "$@"; do
    case "$arg" in
        -h|--help)
            awk '/^# USAGE/{found=1; next} found && /^[^#]/{exit} found{sub(/^# ?/,""); print}' "$0"
            exit 0 ;;
        --venv)
            USE_VENV=true ;;
        --auto-cuda)
            AUTO_CUDA=true ;;
        base|pytorch|all)
            ENV="$arg" ;;
        *)
            if $USE_VENV && [[ "$arg" != -* ]]; then
                VENV_DIR="$arg"
            else
                echo "Error: unrecognised argument '$arg'." >&2
                exit 1
            fi ;;
    esac
done

# ---------------------------------------------------------------------------
# Validate
# ---------------------------------------------------------------------------
if $USE_VENV; then
    if ! command -v python3.11 &>/dev/null; then
        echo "Error: 'python3.11' not found on PATH." >&2
        echo "Install Python 3.11 via your system package manager or pyenv before using --venv." >&2
        exit 1
    fi
else
    if ! command -v conda &>/dev/null; then
        echo "Error: 'conda' not found on PATH." >&2
        echo "Install Miniconda or Anaconda first: see Environment/README.md." >&2
        exit 1
    fi
fi

# ---------------------------------------------------------------------------
# CUDA detection
# ---------------------------------------------------------------------------
detect_cuda_tag() {
    if ! command -v nvidia-smi &>/dev/null; then
        echo "cpu"; return
    fi
    local ver
    ver=$(nvidia-smi 2>/dev/null | grep -oP 'CUDA Version: \K[0-9]+\.[0-9]+' | head -1)
    if [[ -z "$ver" ]]; then
        echo "cpu"; return
    fi
    local major minor
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    if   (( major > 12 || (major == 12 && minor >= 4) )); then echo "cu124"
    elif (( major == 12 && minor >= 1 ));                  then echo "cu121"
    elif (( major == 11 && minor >= 8 ));                  then echo "cu118"
    else echo "cpu"
    fi
}

# Install torch + torchvision from the PyTorch index, then the remaining
# auto requirements (nvidia-*, triton, torch, torchvision already stripped).
install_pytorch_auto() {
    local pip_cmd="$1"   # e.g. "conda run --no-capture-output -n myenv pip"  OR  "/path/bin/pip"
    local auto_req="$REQ_DIR/pyvista_311_pytorch_auto_requirements.txt"

    local cuda_tag
    cuda_tag=$(detect_cuda_tag)
    echo "  [cuda] Detected CUDA: ${cuda_tag} — using ${PYTORCH_INDEX_BASE}/${cuda_tag}"

    echo "  [pip] Installing torch==${TORCH_VERSION} torchvision==${TORCHVISION_VERSION} ..."
    $pip_cmd install \
        "torch==${TORCH_VERSION}" \
        "torchvision==${TORCHVISION_VERSION}" \
        --index-url "${PYTORCH_INDEX_BASE}/${cuda_tag}"

    echo "  [pip] Installing remaining packages from $(basename "$auto_req") ..."
    $pip_cmd install -r "$auto_req"
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
create_conda_env() {
    local name="$1"
    local req="$REQ_DIR/${name}_requirements.txt"

    if ! [[ -f "$req" ]]; then
        echo "  [error] Requirements file not found: $req" >&2; exit 1
    fi

    if conda env list | awk '{print $1}' | grep -qx "$name"; then
        echo "  [skip] Conda environment '$name' already exists."
        echo "         To recreate: conda env remove -n $name && ./setup_envs.sh $ENV"
        return
    fi

    echo "  [create] conda create -n $name python=3.11"
    conda create -n "$name" python=3.11 -y

    if $AUTO_CUDA && [[ "$name" == "pyvista_311_pytorch" ]]; then
        install_pytorch_auto "conda run --no-capture-output -n $name pip"
    else
        echo "  [pip] Installing from $(basename "$req") ..."
        conda run --no-capture-output -n "$name" pip install -r "$req"
    fi

    echo "  [done] $name"
}

create_venv_env() {
    local name="$1"
    local req="$REQ_DIR/${name}_requirements.txt"
    local venv_path="$VENV_DIR/$name"

    if ! [[ -f "$req" ]]; then
        echo "  [error] Requirements file not found: $req" >&2; exit 1
    fi

    if [[ -d "$venv_path" ]]; then
        echo "  [skip] Virtual environment already exists at $venv_path"
        echo "         To recreate: rm -rf $venv_path && ./setup_envs.sh $ENV --venv $VENV_DIR"
        return
    fi

    echo "  [create] python3.11 -m venv $venv_path"
    python3.11 -m venv "$venv_path"
    "$venv_path/bin/pip" install --upgrade pip -q

    if $AUTO_CUDA && [[ "$name" == "pyvista_311_pytorch" ]]; then
        install_pytorch_auto "$venv_path/bin/pip"
    else
        echo "  [pip] Installing from $(basename "$req") ..."
        "$venv_path/bin/pip" install -r "$req"
    fi

    echo "  [done] $name -> $venv_path"
}

create_env() {
    if $USE_VENV; then
        create_venv_env "$1"
    else
        create_conda_env "$1"
    fi
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if $USE_VENV; then
    echo "Setting up RACLETTE venv environments: '$ENV' (venv dir: $VENV_DIR)"
else
    echo "Setting up RACLETTE conda environments: '$ENV'"
fi
$AUTO_CUDA && echo "  --auto-cuda enabled: PyTorch will be matched to the detected CUDA version."
echo ""

if [[ "$ENV" == "base" || "$ENV" == "all" ]]; then
    echo "--- pyvista_311 (base) ---"
    create_env "pyvista_311"
    echo ""
fi

if [[ "$ENV" == "pytorch" || "$ENV" == "all" ]]; then
    echo "--- pyvista_311_pytorch (extended) ---"
    create_env "pyvista_311_pytorch"
    echo ""
fi

echo "Done."
echo ""
echo "Activate with:"
if $USE_VENV; then
    if [[ "$ENV" == "base" || "$ENV" == "all" ]]; then
        echo "  source $VENV_DIR/pyvista_311/bin/activate"
    fi
    if [[ "$ENV" == "pytorch" || "$ENV" == "all" ]]; then
        echo "  source $VENV_DIR/pyvista_311_pytorch/bin/activate"
    fi
else
    if [[ "$ENV" == "base" || "$ENV" == "all" ]]; then
        echo "  conda activate pyvista_311"
    fi
    if [[ "$ENV" == "pytorch" || "$ENV" == "all" ]]; then
        echo "  conda activate pyvista_311_pytorch"
    fi
fi
