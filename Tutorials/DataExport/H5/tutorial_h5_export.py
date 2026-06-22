"""
HDF5 Export Tutorial
=====================
Demonstrates how to export 4D-flow MRI, CFD ground-truth, and coil
sensitivity data to HDF5 format using different compression options, and
verifies the roundtrip is lossless.

Dataset used
------------
  Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/
    Data/         – 25 4D-flow MRI frames (7-point encoding, 2 Vencs)
                    – sensitivity.pv: 8-coil complex sensitivity maps
    GroundTruth/  – 100 CFD ground-truth frames → middle frame only

Four HDF5 compression options are compared:
  • none  – uncompressed (fastest I/O, largest files)
  • gzip1 – fast compression
  • gzip4 – balanced compression (recommended default)
  • gzip9 – maximum compression (slowest)

Because HDF5 with float32 storage is lossless, all roundtrip errors are
exactly zero. This tutorial therefore focuses on file-size and compression
ratios rather than quality metrics.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png   – MRI, CFD, and sensitivity file sizes vs compression option
"""

import sys
import glob
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from tqdm import tqdm

REPO_ROOT = Path(__file__).parents[3]
sys.path.insert(0, str(REPO_ROOT / 'Scripts'))

from dataHandler import (
    read_4dflow_frames,
    read_fields_pv,
    save_4dflow_h5,
    load_4dflow_h5,
    save_fields_h5,
    load_fields_h5,
)
from flowProcessing import extract_velocities, extract_ivsds

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'
GT_DIR   = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'GroundTruth'

HERE        = Path(__file__).parent
EXPORT_DIR  = HERE / 'Exported'
RESULTS_DIR = HERE / 'Results'

for d in (EXPORT_DIR, RESULTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Compression options to benchmark
COMPRESSIONS = [
    ('none',  None,   None),
    ('gzip1', 'gzip', 1),
    ('gzip4', 'gzip', 4),
    ('gzip9', 'gzip', 9),
]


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


def _mb(path):
    return Path(path).stat().st_size / 1024 ** 2


def _max_err(a, b):
    return float(np.max(np.abs(np.asarray(a, np.float64) - np.asarray(b, np.float64))))


def _save(fig, name):
    path = RESULTS_DIR / name
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Saved {path.name}")


# ---------------------------------------------------------------------------
# Step 1 – Load MRI data
# ---------------------------------------------------------------------------

print("Loading MRI frames …")
dims, spacing, mask, signal, params = read_4dflow_frames(str(DATA_DIR / '7p_4DFlow_*.pv'))
# signal : (*dims, n_enc, n_frames)

kvs = np.asarray(params['kvs']).ravel().astype(np.float64) if 'kvs' in params else None

mri_files   = _sorted_pv(DATA_DIR, '7p_4DFlow_*.pv')
pv_mri_size = sum(_mb(f) for f in mri_files)
print(f"  {len(mri_files)} frames loaded  |  total .pv size: {pv_mri_size:.1f} MB")


# ---------------------------------------------------------------------------
# Step 2 – Export MRI to H5 with each compression option and verify
# ---------------------------------------------------------------------------

print("\nExporting MRI data …")

mri_results = {}   # label -> {'size_mb': float, 'ratio': float, 'max_err_signal': float, ...}

for label, comp, level in tqdm(COMPRESSIONS, desc='Compression options'):
    h5_path = EXPORT_DIR / f'mri_{label}.h5'

    # Export
    save_4dflow_h5(h5_path, dims, spacing, mask, signal, params,
                   compression=comp, compression_opts=level)

    # Load back
    dims_r, spacing_r, mask_r, signal_r, params_r = load_4dflow_h5(h5_path)

    # Roundtrip verification
    err_signal = _max_err(signal.real, signal_r.real)   # imag is symmetric

    result = {
        'size_mb':      _mb(h5_path),
        'ratio':        pv_mri_size / _mb(h5_path),
        'max_err_signal': err_signal,
    }

    if kvs is not None:
        vel_orig  = extract_velocities(signal,   kvs)
        vel_rt    = extract_velocities(signal_r, kvs)
        ivsd_orig = extract_ivsds(signal,   kvs)
        ivsd_rt   = extract_ivsds(signal_r, kvs)
        result['max_err_vel']  = _max_err(vel_orig,  vel_rt)
        result['max_err_ivsd'] = _max_err(ivsd_orig, ivsd_rt)

    mri_results[label] = result


# ---------------------------------------------------------------------------
# Step 3 – Load CFD middle frame, export to H5, verify
# ---------------------------------------------------------------------------

gt_files = _sorted_pv(GT_DIR, 'aorta_*.pv')
mid_gt   = len(gt_files) // 2
src_gt   = gt_files[mid_gt]

print(f"\nLoading CFD frame {mid_gt} …")
dims_g, spacing_g, fields, params_g = read_fields_pv(src_gt)
pv_cfd_size = _mb(src_gt)
print(f"  .pv size: {pv_cfd_size:.2f} MB")

print("\nExporting CFD data …")

cfd_results = {}

for label, comp, level in tqdm(COMPRESSIONS, desc='Compression options'):
    h5_path = EXPORT_DIR / f'cfd_{label}.h5'

    save_fields_h5(h5_path, dims_g, spacing_g, fields, parameters=params_g,
                   compression=comp, compression_opts=level)

    dims_r, spacing_r, fields_r, params_r = load_fields_h5(h5_path)

    cfd_results[label] = {
        'size_mb': _mb(h5_path),
        'ratio':   pv_cfd_size / _mb(h5_path),
        'max_err': {key: _max_err(fields[key], fields_r[key]) for key in fields},
    }


# ---------------------------------------------------------------------------
# Step 3b – Load coil sensitivity field, export to H5, verify
# ---------------------------------------------------------------------------

src_sens = DATA_DIR / 'sensitivity.pv'

print("\nLoading coil sensitivity field …")
dims_s, spacing_s, fields_s, params_s = read_fields_pv(src_sens)
pv_sens_size = _mb(src_sens)
print(f"  .pv size: {pv_sens_size:.2f} MB")

print("\nExporting coil sensitivity data …")

sens_results = {}

for label, comp, level in tqdm(COMPRESSIONS, desc='Compression options'):
    h5_path = EXPORT_DIR / f'sensitivity_{label}.h5'

    save_fields_h5(h5_path, dims_s, spacing_s, fields_s, parameters=params_s,
                   compression=comp, compression_opts=level)

    dims_r, spacing_r, fields_r, params_r = load_fields_h5(h5_path)

    sens_results[label] = {
        'size_mb': _mb(h5_path),
        'ratio':   pv_sens_size / _mb(h5_path),
        'max_err': {key: _max_err(fields_s[key], fields_r[key]) for key in fields_s},
    }


# ---------------------------------------------------------------------------
# Step 4 – Print summary
# ---------------------------------------------------------------------------

print("\n" + "=" * 68)
print("  MRI Export Summary")
print(f"  Original .pv total: {pv_mri_size:.1f} MB  ({len(mri_files)} frames)")
print("=" * 68)
print(f"  {'Option':<8} {'Size (MB)':>10} {'Ratio':>8} {'Max err signal':>16}"
      + ("  Max err vel  Max err IVSD" if kvs is not None else ""))
print(f"  {'-'*62}")
for label, r in mri_results.items():
    base = f"  {label:<8} {r['size_mb']:>10.1f} {r['ratio']:>8.2f}x {r['max_err_signal']:>16.2e}"
    if kvs is not None:
        base += f"  {r['max_err_vel']:.2e}     {r['max_err_ivsd']:.2e}"
    print(base)

print("\n" + "=" * 68)
print(f"  CFD Export Summary  (frame {mid_gt})")
print(f"  Original .pv size: {pv_cfd_size:.2f} MB")
print("=" * 68)
print(f"  {'Option':<8} {'Size (MB)':>10} {'Ratio':>8}   Max errors per field")
print(f"  {'-'*62}")
for label, r in cfd_results.items():
    errs = '  '.join(f"{k}={v:.2e}" for k, v in r['max_err'].items())
    print(f"  {label:<8} {r['size_mb']:>10.3f} {r['ratio']:>8.2f}x   {errs}")

print("\n" + "=" * 68)
print("  Coil Sensitivity Export Summary")
print(f"  Original .pv size: {pv_sens_size:.2f} MB")
print("=" * 68)
print(f"  {'Option':<8} {'Size (MB)':>10} {'Ratio':>8}   Max errors per field")
print(f"  {'-'*62}")
for label, r in sens_results.items():
    errs = '  '.join(f"{k}={v:.2e}" for k, v in r['max_err'].items())
    print(f"  {label:<8} {r['size_mb']:>10.3f} {r['ratio']:>8.2f}x   {errs}")


# ---------------------------------------------------------------------------
# Step 5 – Plot: file sizes across compression options
# ---------------------------------------------------------------------------

labels    = [lbl for lbl, _, _ in COMPRESSIONS]
mri_sizes  = [mri_results[lbl]['size_mb']  for lbl in labels]
cfd_sizes  = [cfd_results[lbl]['size_mb']  for lbl in labels]
sens_sizes = [sens_results[lbl]['size_mb'] for lbl in labels]

x, w = np.arange(len(labels)), 0.35
fig, axes = plt.subplots(1, 3, figsize=(15, 4))
fig.suptitle('HDF5 Export – File Size by Compression Option', fontsize=11)

for ax, sizes, orig_size, title, unit in (
    (axes[0], mri_sizes,  pv_mri_size,  f'MRI ({len(mri_files)} frames)', 'MB (total)'),
    (axes[1], cfd_sizes,  pv_cfd_size,  f'CFD (frame {mid_gt})',          'MB'),
    (axes[2], sens_sizes, pv_sens_size, 'Coil Sensitivity',               'MB'),
):
    bars = ax.bar(x, sizes, width=0.6, color='#4C72B0', alpha=0.85, label='H5')
    ax.axhline(orig_size, color='#DD8452', linewidth=1.5, linestyle='--',
               label=f'Original .pv  ({orig_size:.1f} {unit})')

    # Ratio annotations above each bar
    for bar, lbl in zip(bars, labels):
        ratio = orig_size / bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + orig_size * 0.01,
                f'{ratio:.2f}×', ha='center', va='bottom', fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel(f'File size ({unit})')
    ax.set_title(title)
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=0.3)

fig.tight_layout()
_save(fig, 'file_sizes.png')

print(f"\nAll done. Results saved to {RESULTS_DIR}/")
