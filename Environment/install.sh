#!/usr/bin/env bash
# -----------------------------------------------------------------------------
# RACLETTE · Realistic Synthetic Aortic 4D/5D Flow MRI
# Description : Install external repository dependencies into their tutorial
#               folders, either by unzipping archives or cloning from GitLab
# Version     : 1.0
# Authors     : P. Dirix; S. Buoso; S. Kozerke
# License     : MIT (code) · CC-BY-NC-4.0 (data)
# Repo        : https://gitlab.ethz.ch/ibt-cmr/publications/raclette
# Dataset     : https://doi.org/10.3929/ethz-c-000799752
# Cite        : https://doi.org/10.1007/978-3-031-73281-2_15 (paper)
#               https://doi.org/10.3929/ethz-c-000799752 (dataset)
# -----------------------------------------------------------------------------
# USAGE
# install.sh — Set up external repository dependencies for the RACLETTE tutorials.
#
# Usage:
#   ./install.sh <level> [method]
#
#   level   none    No repositories installed.
#           unwrap  Install 4dflow-unwrap only (enables phase-unwrapping tutorial).
#           all     Install all four repositories (enables all tutorials).
#
#   method  unzip   Extract from ArchivedRepositories/ (default, no network needed).
#           clone   Clone directly from GitLab (requires network access).
#
# Examples:
#   ./install.sh none
#   ./install.sh unwrap unzip
#   ./install.sh all clone

set -euo pipefail

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
ARCHIVE_DIR="$SCRIPT_DIR/ArchivedRepositories"
TUTORIALS="$REPO_ROOT/Tutorials"

# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------
LEVEL="${1:-}"
METHOD="${2:-unzip}"

if [[ -z "$LEVEL" || "$LEVEL" == "-h" || "$LEVEL" == "--help" ]]; then
    awk '/^# USAGE/{found=1; next} found && /^[^#]/{exit} found{sub(/^# ?/,""); print}' "$0"
    exit 0
fi

if [[ "$LEVEL" != "none" && "$LEVEL" != "unwrap" && "$LEVEL" != "all" ]]; then
    echo "Error: level must be 'none', 'unwrap', or 'all'." >&2
    exit 1
fi

if [[ "$METHOD" != "unzip" && "$METHOD" != "clone" ]]; then
    echo "Error: method must be 'unzip' or 'clone'." >&2
    exit 1
fi

# ---------------------------------------------------------------------------
# Repository definitions: name, archive, git remote, target directory
# ---------------------------------------------------------------------------
declare -A ARCHIVE TARGET REMOTE

ARCHIVE[4dflow-unwrap]="$ARCHIVE_DIR/4dflow-unwrap.zip"
REMOTE[4dflow-unwrap]="https://gitlab.ethz.ch/ibt-cmr-public/4dflow-unwrap.git"  # public
TARGET[4dflow-unwrap]="$TUTORIALS/PostProcessing/PhaseUnwrapping/4dflow-unwrap"

ARCHIVE[4dflowmri-segmentation]="$ARCHIVE_DIR/4dflowmri-segmentation.zip"
REMOTE[4dflowmri-segmentation]="https://gitlab.ethz.ch/ibt-cmr/publications/4dflowmri-segmentation.git"
TARGET[4dflowmri-segmentation]="$TUTORIALS/PostProcessing/Segmentation/4dflowmri-segmentation"

ARCHIVE[fourier_shell_analysis]="$ARCHIVE_DIR/fourier_shell_analysis.zip"
REMOTE[fourier_shell_analysis]="https://gitlab.ethz.ch/ibt-cmr/publications/fourier_shell_analysis.git"
TARGET[fourier_shell_analysis]="$TUTORIALS/PostProcessing/Superresolution/fourier_shell_analysis"

ARCHIVE[flowmri_net]="$ARCHIVE_DIR/flowmri_net.zip"
REMOTE[flowmri_net]="https://gitlab.ethz.ch/ibt-cmr/publications/flowmri_net.git"
TARGET[flowmri_net]="$TUTORIALS/Reconstruction/4DFlow/flowmri_net"

# ---------------------------------------------------------------------------
# Install function
# ---------------------------------------------------------------------------
install_repo() {
    local name="$1"
    local target="${TARGET[$name]}"

    if [[ -d "$target" ]]; then
        echo "  [skip] $name — already present at $target"
        return
    fi

    if [[ "$METHOD" == "unzip" ]]; then
        local archive="${ARCHIVE[$name]}"
        if [[ ! -f "$archive" ]]; then
            echo "  [error] Archive not found: $archive" >&2
            exit 1
        fi
        echo "  [unzip] $name -> $target"
        unzip -q "$archive" -d "$(dirname "$target")"

    else  # clone
        local remote="${REMOTE[$name]}"
        echo "  [clone] $remote -> $target"
        git clone "$remote" "$target"
    fi

    echo "  [done]  $name"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if [[ "$LEVEL" == "none" ]]; then
    echo "Level 'none' selected — no repositories installed."
    echo "Tutorials available without any repository: see Environment/README.md (Level 0)."
    exit 0
fi

echo "Installing repositories: level='$LEVEL', method='$METHOD'"
echo ""

if [[ "$LEVEL" == "unwrap" || "$LEVEL" == "all" ]]; then
    install_repo "4dflow-unwrap"
fi

if [[ "$LEVEL" == "all" ]]; then
    install_repo "4dflowmri-segmentation"
    install_repo "fourier_shell_analysis"
    install_repo "flowmri_net"
fi

echo ""
echo "Done. See Environment/README.md for which tutorials are now available."
