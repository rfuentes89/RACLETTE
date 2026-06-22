"""
VTK/VTI Export Tutorial
========================
Demonstrates save_4dflow_vtk() / read_4dflow_vtk_frames() and
save_fields_vtk() / read_fields_vtk() — writers/readers for standard VTK
ImageData files, as an alternative to RACLETTE's native, zstd-compressed
.pv format. Unlike .pv, these files are readable directly by ParaView and
other VTK-based tools.

Two writer options (chosen purely by file extension) are compared:
  • .vtk — legacy binary format. Very compact, but stores ImageData
           geometry (spacing/origin) as float32, introducing a small
           (~1e-6 relative) precision loss in those metadata fields.
           Point/field data arrays themselves remain exact.
  • .vti — XML ImageData format. Stores geometry as float64 (exact), and
           applies zlib compression by default — but the base64 inline data
           encoding adds ~33% overhead on top. .vti only ends up smaller
           than .vtk when the data compresses well enough to outweigh that
           overhead (e.g. masked-out CFD regions); for denser data (MRI,
           coil sensitivity) .vti ends up larger than uncompressed .vtk.

As with .pv, no quantisation is involved for either format — point/field
data roundtrips bit-for-bit.

Dataset used
------------
  Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/
    Data/         – 25 4D-flow MRI frames (7-point encoding, 2 Vencs)
                    – sensitivity.pv: 8-coil complex sensitivity maps
    GroundTruth/  – 100 CFD ground-truth frames → middle frame only

Each dataset is written to both .vtk and .vti (MRI via save_4dflow_vtk(),
CFD ground truth and coil sensitivity via the generic save_fields_vtk())
and reloaded to verify the roundtrip.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png   – .vtk vs .vti vs original .pv size, per dataset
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
    save_4dflow_vtk,
    read_4dflow_vtk_frames,
    read_fields_pv,
    save_fields_vtk,
    read_fields_vtk,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'
GT_DIR   = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'GroundTruth'

HERE        = Path(__file__).parent
EXPORT_DIR  = HERE / 'Exported'
RESULTS_DIR = HERE / 'Results'

# Writer options to compare (file extension chosen by pyvista's save())
FORMATS = ['vtk', 'vti']

for label in FORMATS:
    for sub in ('MRI', 'GroundTruth', 'Sensitivity'):
        (EXPORT_DIR / label / sub).mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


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
# Step 2 – MRI roundtrip via save_4dflow_vtk(), for each writer option
# ---------------------------------------------------------------------------

print("\nWriting MRI roundtrip copies …")

mri_results = {}
for label in FORMATS:
    out_dir = EXPORT_DIR / label / 'MRI'
    save_4dflow_vtk(out_dir, dims, spacing, mask, signal, params, ext=f'.{label}')

    dims_r, spacing_r, mask_r, signal_r, params_r = read_4dflow_vtk_frames(str(out_dir / f'4DFlow_*.{label}'))

    assert dims_r == dims
    assert np.allclose(spacing, spacing_r, rtol=1e-5)

    mri_results[label] = {
        'size_mb':       _dir_size_mb(out_dir),
        'mask_exact':    bool(np.array_equal(mask, mask_r)),
        'err_signal':    _max_err(signal, signal_r),
        'spacing_exact': spacing_r == spacing,
    }
    print(f"  .{label}: {mri_results[label]['size_mb']:.1f} MB")


# ---------------------------------------------------------------------------
# Step 2b – CFD ground truth roundtrip via save_fields_vtk()
# ---------------------------------------------------------------------------

gt_files = _sorted_pv(GT_DIR, 'aorta_*.pv')
mid_gt   = len(gt_files) // 2
src_gt   = gt_files[mid_gt]

print(f"\nLoading CFD frame {mid_gt} …")
dims_g, spacing_g, fields_g, params_g = read_fields_pv(src_gt)
pv_gt_size = src_gt.stat().st_size / 1024 ** 2
print(f"  .pv size: {pv_gt_size:.2f} MB")

print("Writing CFD roundtrip copies …")
gt_results = {}
for label in FORMATS:
    out_dir = EXPORT_DIR / label / 'GroundTruth'
    fpath = out_dir / f'{src_gt.stem}.{label}'
    save_fields_vtk(fpath, dims_g, spacing_g, fields_g, params_g)

    dims_gr, spacing_gr, fields_gr, params_gr = read_fields_vtk(fpath)

    assert dims_gr == dims_g
    assert np.allclose(spacing_g, spacing_gr, rtol=1e-5)

    gt_results[label] = {
        'size_mb':       _dir_size_mb(out_dir),
        'max_err':       {key: _max_err(fields_g[key], fields_gr[key]) for key in fields_g},
        'spacing_exact': spacing_gr == spacing_g,
    }
    print(f"  .{label}: {gt_results[label]['size_mb']:.2f} MB")


# ---------------------------------------------------------------------------
# Step 2c – Coil sensitivity roundtrip via save_fields_vtk()
# ---------------------------------------------------------------------------

src_sens = DATA_DIR / 'sensitivity.pv'

print("\nLoading coil sensitivity field …")
dims_s, spacing_s, fields_s, params_s = read_fields_pv(src_sens)
pv_sens_size = src_sens.stat().st_size / 1024 ** 2
print(f"  .pv size: {pv_sens_size:.2f} MB")

print("Writing coil sensitivity roundtrip copies …")
sens_results = {}
for label in FORMATS:
    out_dir = EXPORT_DIR / label / 'Sensitivity'
    fpath = out_dir / f'sensitivity.{label}'
    save_fields_vtk(fpath, dims_s, spacing_s, fields_s, params_s)

    dims_sr, spacing_sr, fields_sr, params_sr = read_fields_vtk(fpath)

    assert dims_sr == dims_s
    assert np.allclose(spacing_s, spacing_sr, rtol=1e-5)

    sens_results[label] = {
        'size_mb':       _dir_size_mb(out_dir),
        'max_err':       {key: _max_err(fields_s[key], fields_sr[key]) for key in fields_s},
        'spacing_exact': spacing_sr == spacing_s,
    }
    print(f"  .{label}: {sens_results[label]['size_mb']:.2f} MB")


# ---------------------------------------------------------------------------
# Step 3 – Print summary
# ---------------------------------------------------------------------------

print("\n" + "=" * 68)
print("  VTK/VTI Writer Summary – MRI")
print(f"  Original .pv total : {pv_mri_size:.1f} MB  ({len(mri_files)} frames)")
print("=" * 68)
print(f"  {'Export':<8} {'Size (MB)':>10}  {'Ratio':>6}  {'mask exact':>10}  {'err signal':>12}  {'spacing exact':>13}")
print(f"  {'-'*68}")
for label in FORMATS:
    r = mri_results[label]
    print(f"  .{label:<7} {r['size_mb']:>10.1f}  {pv_mri_size / r['size_mb']:>5.2f}x  "
          f"{str(r['mask_exact']):>10}  {r['err_signal']:>12.2e}  {str(r['spacing_exact']):>13}")

print("\n" + "=" * 68)
print(f"  VTK/VTI Writer Summary – CFD Ground Truth (frame {mid_gt})")
print(f"  Original .pv size : {pv_gt_size:.2f} MB")
print("=" * 68)
print(f"  {'Export':<8} {'Size (MB)':>10}  {'Ratio':>6}  {'spacing exact':>13}   Max errors per field")
print(f"  {'-'*68}")
for label in FORMATS:
    r = gt_results[label]
    errs = '  '.join(f"{k}={v:.2e}" for k, v in r['max_err'].items())
    print(f"  .{label:<7} {r['size_mb']:>10.2f}  {pv_gt_size / r['size_mb']:>5.2f}x  "
          f"{str(r['spacing_exact']):>13}   {errs}")

print("\n" + "=" * 68)
print("  VTK/VTI Writer Summary – Coil Sensitivity")
print(f"  Original .pv size : {pv_sens_size:.2f} MB")
print("=" * 68)
print(f"  {'Export':<8} {'Size (MB)':>10}  {'Ratio':>6}  {'spacing exact':>13}   Max errors per field")
print(f"  {'-'*68}")
for label in FORMATS:
    r = sens_results[label]
    errs = '  '.join(f"{k}={v:.2e}" for k, v in r['max_err'].items())
    print(f"  .{label:<7} {r['size_mb']:>10.2f}  {pv_sens_size / r['size_mb']:>5.2f}x  "
          f"{str(r['spacing_exact']):>13}   {errs}")

print()
print("  Notes:")
print("  • point/field data : exact roundtrip for both .vtk and .vti (no quantisation)")
print("  • .vtk geometry     : spacing/origin stored as float32 -> ~1e-6 relative error")
print("  • .vti geometry     : spacing/origin stored as float64 -> exact")
print("  • .vtk is uncompressed; .vti applies zlib but adds ~33% base64 inline overhead.")
print("    .vti only wins when the data compresses well enough to outweigh that overhead")
print("    (CFD ground truth, with large masked-out regions); for denser data (MRI, coil")
print("    sensitivity) .vti ends up larger than uncompressed .vtk.")


# ---------------------------------------------------------------------------
# Step 4 – Plot: file sizes vs. original .pv
# ---------------------------------------------------------------------------

labels = [f'.{label}' for label in FORMATS]
x = np.arange(len(labels))

fig, axes = plt.subplots(1, 3, figsize=(15, 4))
fig.suptitle('VTK/VTI Export – File Size vs. Original .pv', fontsize=11)

panels = [
    (axes[0], [mri_results[l]['size_mb'] for l in FORMATS], pv_mri_size,
     f'MRI\n({len(mri_files)} frames × {signal.shape[3]} encodings)'),
    (axes[1], [gt_results[l]['size_mb'] for l in FORMATS], pv_gt_size,
     f'CFD Ground Truth\n(frame {mid_gt})'),
    (axes[2], [sens_results[l]['size_mb'] for l in FORMATS], pv_sens_size,
     'Coil Sensitivity'),
]

for ax, sizes, orig_size, title in panels:
    bars = ax.bar(x, sizes, width=0.5, color='#4C72B0', alpha=0.85)
    ax.axhline(orig_size, color='#DD8452', linewidth=1.5, linestyle='--',
               label=f'Original .pv  ({orig_size:.1f} MB)')

    ymax = max(sizes + [orig_size])
    for bar, size in zip(bars, sizes):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + ymax * 0.01,
                f'{size:.1f} MB', ha='center', va='bottom', fontsize=9)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel('Total size (MB)')
    ax.set_title(title)
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=0.3)

fig.tight_layout()
_save_fig(fig, 'file_sizes.png')

print(f"\nAll done. Results saved to {RESULTS_DIR}/")
