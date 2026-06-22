"""
PV Writer Tutorial
===================
Demonstrates save_4dflow_pv() and save_fields_pv() — writers for RACLETTE's
native .pv format, the inverse of read_4dflow_frames() and read_fields_pv()
respectively. Unlike the NIfTI/NRRD/DICOM/Uint16Compression tutorials, .pv is
RACLETTE's own format: there is no conversion or quantisation involved, so
this tutorial is much shorter.

The typical use case is: load data, process it (denoise, mask, crop, …),
and save a new .pv version that the rest of the RACLETTE pipeline can read
back unchanged. This tutorial covers the writing side only — any processing
(e.g. masking) is left to the user.

Dataset used
------------
  Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/
    Data/         – 25 4D-flow MRI frames (7-point encoding, 2 Vencs)
                    – sensitivity.pv: 8-coil complex sensitivity maps
    GroundTruth/  – 100 CFD ground-truth frames → middle frame only

Each dataset is written back unchanged (MRI via save_4dflow_pv(), CFD ground
truth and coil sensitivity via the generic save_fields_pv()) and reloaded to
verify the roundtrip is bit-for-bit identical to the original.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png   – original vs roundtrip export size, per dataset
"""

import sys
import glob
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path

REPO_ROOT = Path(__file__).parents[3]
sys.path.insert(0, str(REPO_ROOT / 'Scripts'))

from dataHandler import (
    read_4dflow_frames,
    save_4dflow_pv,
    read_fields_pv,
    save_fields_pv,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'
GT_DIR   = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'GroundTruth'

HERE            = Path(__file__).parent
EXPORT_DIR      = HERE / 'Exported'
EXPORT_GT_DIR   = EXPORT_DIR / 'GroundTruth'
EXPORT_SENS_DIR = EXPORT_DIR / 'Sensitivity'
RESULTS_DIR     = HERE / 'Results'

for d in (EXPORT_DIR, EXPORT_GT_DIR, EXPORT_SENS_DIR, RESULTS_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sorted_pv(directory, pattern):
    files = sorted(
        glob.glob(str(directory / pattern)),
        key=lambda f: int(re.search(r'_(\d+)\.pv$', f).group(1)),
    )
    if not files:
        raise FileNotFoundError(f"No '{pattern}' files found in {directory}")
    return [Path(f) for f in files]


def _dir_size_mb(directory):
    return sum(f.stat().st_size for f in Path(directory).iterdir() if f.is_file()) / 1024 ** 2


def _max_err(a, b):
    return float(np.max(np.abs(np.asarray(a, np.complex128) - np.asarray(b, np.complex128))))


def _save_fig(fig, name):
    path = RESULTS_DIR / name
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Saved {path.name}")


# ---------------------------------------------------------------------------
# Step 1 – Load MRI data
# ---------------------------------------------------------------------------

print("Loading MRI frames …")
dims, spacing, mask, signal, params = read_4dflow_frames(str(DATA_DIR / '7p_4DFlow_*.pv'))
# mask   : (*dims, n_frames)
# signal : (*dims, n_enc, n_frames)

mri_files   = _sorted_pv(DATA_DIR, '7p_4DFlow_*.pv')
pv_mri_size = sum(f.stat().st_size for f in mri_files) / 1024 ** 2
print(f"  {len(mri_files)} frames  |  {signal.shape[3]} encodings  |  total .pv size: {pv_mri_size:.1f} MB")


# ---------------------------------------------------------------------------
# Step 2 – Plain roundtrip: write back unchanged, verify bit-for-bit
# ---------------------------------------------------------------------------

print("\nWriting roundtrip copy …")
save_4dflow_pv(EXPORT_DIR, dims, spacing, mask, signal, params)

dims_r, spacing_r, mask_r, signal_r, params_r = read_4dflow_frames(str(EXPORT_DIR / '4DFlow_*.pv'))

assert dims_r == dims and spacing_r == spacing

roundtrip = {
    'size_mb':     _dir_size_mb(EXPORT_DIR),
    'mask_exact':  bool(np.array_equal(mask, mask_r)),
    'err_signal':  _max_err(signal, signal_r),
}


# ---------------------------------------------------------------------------
# Step 2b – CFD ground truth: plain roundtrip via save_fields_pv()
# ---------------------------------------------------------------------------

gt_files = _sorted_pv(GT_DIR, 'aorta_*.pv')
mid_gt   = len(gt_files) // 2
src_gt   = gt_files[mid_gt]

print(f"\nLoading CFD frame {mid_gt} …")
dims_g, spacing_g, fields_g, params_g = read_fields_pv(src_gt)
pv_gt_size = src_gt.stat().st_size / 1024 ** 2
print(f"  .pv size: {pv_gt_size:.2f} MB")

print("Writing roundtrip copy …")
save_fields_pv(EXPORT_GT_DIR / src_gt.name, dims_g, spacing_g, fields_g, params_g)

dims_gr, spacing_gr, fields_gr, params_gr = read_fields_pv(EXPORT_GT_DIR / src_gt.name)

assert dims_gr == dims_g and spacing_gr == spacing_g

roundtrip_gt = {
    'size_mb':  _dir_size_mb(EXPORT_GT_DIR),
    'max_err':  {key: _max_err(fields_g[key], fields_gr[key]) for key in fields_g},
}


# ---------------------------------------------------------------------------
# Step 2c – Coil sensitivity: plain roundtrip via save_fields_pv()
# ---------------------------------------------------------------------------

src_sens = DATA_DIR / 'sensitivity.pv'

print("\nLoading coil sensitivity field …")
dims_s, spacing_s, fields_s, params_s = read_fields_pv(src_sens)
pv_sens_size = src_sens.stat().st_size / 1024 ** 2
print(f"  .pv size: {pv_sens_size:.2f} MB")

print("Writing roundtrip copy …")
save_fields_pv(EXPORT_SENS_DIR / src_sens.name, dims_s, spacing_s, fields_s, params_s)

dims_sr, spacing_sr, fields_sr, params_sr = read_fields_pv(EXPORT_SENS_DIR / src_sens.name)

assert dims_sr == dims_s and spacing_sr == spacing_s

roundtrip_sens = {
    'size_mb':  _dir_size_mb(EXPORT_SENS_DIR),
    'max_err':  {key: _max_err(fields_s[key], fields_sr[key]) for key in fields_s},
}


# ---------------------------------------------------------------------------
# Step 3 – Print summary
# ---------------------------------------------------------------------------

print("\n" + "=" * 68)
print("  PV Writer Summary – MRI")
print(f"  Original .pv total : {pv_mri_size:.1f} MB  ({len(mri_files)} frames)")
print("=" * 68)
print(f"  {'Export':<10} {'Size (MB)':>10}  {'mask exact':>10}  {'err signal':>12}")
print(f"  {'-'*46}")
print(f"  {'roundtrip':<10} {roundtrip['size_mb']:>10.1f}  {str(roundtrip['mask_exact']):>10}  {roundtrip['err_signal']:>12.2e}")

print("\n" + "=" * 68)
print(f"  PV Writer Summary – CFD Ground Truth (frame {mid_gt})")
print(f"  Original .pv size : {pv_gt_size:.2f} MB")
print("=" * 68)
print(f"  {'Export':<10} {'Size (MB)':>10}   Max errors per field")
print(f"  {'-'*46}")
errs = '  '.join(f"{k}={v:.2e}" for k, v in roundtrip_gt['max_err'].items())
print(f"  {'roundtrip':<10} {roundtrip_gt['size_mb']:>10.2f}   {errs}")

print("\n" + "=" * 68)
print("  PV Writer Summary – Coil Sensitivity")
print(f"  Original .pv size : {pv_sens_size:.2f} MB")
print("=" * 68)
print(f"  {'Export':<10} {'Size (MB)':>10}   Max errors per field")
print(f"  {'-'*46}")
errs = '  '.join(f"{k}={v:.2e}" for k, v in roundtrip_sens['max_err'].items())
print(f"  {'roundtrip':<10} {roundtrip_sens['size_mb']:>10.2f}   {errs}")

print()
print("  Notes:")
print("  • all errors  : direct float32 roundtrip (no quantisation) -> 0")


# ---------------------------------------------------------------------------
# Step 4 – Plot: file sizes
# ---------------------------------------------------------------------------

labels = ['original', 'roundtrip']
x = np.arange(len(labels))

fig, axes = plt.subplots(1, 3, figsize=(15, 4))
fig.suptitle('.pv Export – File Size (original vs. roundtrip)', fontsize=11)

panels = [
    (axes[0], [pv_mri_size,  roundtrip['size_mb']],
     f'MRI\n({len(mri_files)} frames × {signal.shape[3]} encodings)'),
    (axes[1], [pv_gt_size,   roundtrip_gt['size_mb']],
     f'CFD Ground Truth\n(frame {mid_gt})'),
    (axes[2], [pv_sens_size, roundtrip_sens['size_mb']],
     'Coil Sensitivity'),
]

for ax, sizes, title in panels:
    bars = ax.bar(x, sizes, width=0.5, color='#4C72B0', alpha=0.85)
    for bar, size in zip(bars, sizes):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(sizes) * 0.01,
                f'{size:.1f} MB', ha='center', va='bottom', fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel('Total size (MB)')
    ax.set_title(title)
    ax.grid(axis='y', alpha=0.3)

fig.tight_layout()
_save_fig(fig, 'file_sizes.png')

print(f"\nAll done. Results saved to {RESULTS_DIR}/")
