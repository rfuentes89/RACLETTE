"""
NRRD Export Tutorial
=====================
Demonstrates how to export 4D-flow MRI data to NRRD format using pynrrd,
oriented to the patient LPS coordinate system, and verifies the integrity of
each exported quantity.

Dataset used
------------
  Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/
    Data/  – 25 4D-flow MRI frames (7-point encoding, 2 Vencs)

Coordinate system
------------------
RACLETTE stores xyz_to_raf following the GyroTools convention
(https://docs.gyrotools.com/mrecon/latest/src/geo/geometry_transformations.html):

    RAF (GyroTools)   positive direction
      R  :  Right → Left          (RL)
      A  :  Anterior → Posterior  (AP)
      F  :  Feet → Head           (FH)

NRRD's "left-posterior-superior" space is defined as:

    LPS (NRRD/DICOM)  positive direction
      L  :  Right → Left          (RL)   ← same as RAF R
      P  :  Anterior → Posterior  (AP)   ← same as RAF A
      S  :  Feet → Head           (FH)   ← same as RAF F

RAF and LPS are identical, so – unlike the NIfTI export, which needs
diag([-1,-1,1,1]) @ xyz_to_raf to reach RAS – **no axis sign-flip is needed**:

    ijk_to_lps = xyz_to_raf @ ijk_to_xyz   (m → mm)

This affine maps directly onto NRRD's "space directions" (the three
spatial-axis columns, with per-axis voxel spacing baked in) and "space
origin" (its translation column). enc_dirs are rotated by xyz_to_raf's
rotation part to remain consistent with this LPS world space; kvs and vencs
are scalar sensitivities and are saved unchanged.

Each export produces one 4D NRRD per quantity (3 spatial "domain" axes plus
one "list" axis for the cardiac frames – the convention used by 3D Slicer's
Sequences/MultiVolume readers for 4D NRRD):

  <out_dir>/
    mask.nrrd                  (*dims, n_frames)   uint8
    magnitude_enc0.nrrd       (*dims, n_frames)   float32   ← one per encoding
    magnitude_enc1.nrrd
    …
    phase_enc0.nrrd           (*dims, n_frames)   float32   ← one per encoding
    phase_enc1.nrrd
    …
    velocity_dir0.nrrd        (*dims, n_frames)   float32   ← one per flow dir
    velocity_dir1.nrrd
    …
    parameters.json            kvs, vencs, enc_dirs (rotated to LPS), …

Two encodings are compared:
  • raw   – uncompressed NRRD ('raw' encoding)
  • gzip  – compressed NRRD ('gzip' encoding)

Both share the same .nrrd extension – the encoding is an internal header
field, transparent to load_4dflow_nrrd / nrrd.read (unlike NIfTI's .nii vs
.nii.gz).

Magnitude, phase and velocity files are lossless (float32 → float32).
The reconstructed complex signal (mag * exp(i*phase)) carries a small
float32 rounding error, which is quantified here.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png   – total export size vs encoding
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
    save_4dflow_nrrd,
    load_4dflow_nrrd,
)
from flowProcessing import extract_velocities, extract_ivsds

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'

HERE        = Path(__file__).parent
EXPORT_DIR  = HERE / 'Exported'
RESULTS_DIR = HERE / 'Results'

for d in (EXPORT_DIR, RESULTS_DIR):
    d.mkdir(parents=True, exist_ok=True)

FORMATS = [
    ('raw',  False),   # 'raw'  encoding – uncompressed
    ('gzip', True),    # 'gzip' encoding – zlib compressed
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


def _dir_size_mb(directory):
    return sum(f.stat().st_size for f in Path(directory).iterdir() if f.is_file()) / 1024 ** 2


def _mb(path):
    return Path(path).stat().st_size / 1024 ** 2


def _max_err(a, b):
    return float(np.max(np.abs(np.asarray(a, np.float64) - np.asarray(b, np.float64))))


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
# signal : (*dims, n_enc, n_frames)

n_enc    = signal.shape[3]
n_frames = signal.shape[4]
kvs = np.asarray(params['kvs']).ravel().astype(np.float64) if 'kvs' in params else None

mri_files   = _sorted_pv(DATA_DIR, '7p_4DFlow_*.pv')
pv_mri_size = sum(_mb(f) for f in mri_files)
print(f"  {len(mri_files)} frames  |  {n_enc} encodings  |  total .pv size: {pv_mri_size:.1f} MB")

# Pre-compute reference quantities for verification
mag_ref   = np.abs(signal).astype(np.float32)          # (*dims, n_enc, n_frames)
phase_ref = np.angle(signal).astype(np.float32)
if kvs is not None:
    vel_ref  = extract_velocities(signal, kvs).astype(np.float32)  # (*dims, n_enc-1, n_frames)
    ivsd_ref = extract_ivsds(signal, kvs).astype(np.float32)


# ---------------------------------------------------------------------------
# Step 2 – Export and verify for each encoding
# ---------------------------------------------------------------------------

print("\nExporting MRI data …")

results = {}

for label, compressed in tqdm(FORMATS, desc='Encodings'):
    out_dir = EXPORT_DIR / f'mri_{label}'

    # ── Export ───────────────────────────────────────────────────────────────
    save_4dflow_nrrd(out_dir, dims, spacing, mask, signal, params,
                     compressed=compressed)

    # ── Load back ────────────────────────────────────────────────────────────
    dims_r, spacing_r, mask_r, signal_r, params_r = load_4dflow_nrrd(out_dir)

    # ── Verify magnitude and phase (direct float32 roundtrip → should be 0) ─
    mag_r_arr   = np.abs(signal_r).astype(np.float32)
    phase_r_arr = np.angle(signal_r).astype(np.float32)

    err_mag   = _max_err(mag_ref,   mag_r_arr)
    err_phase = _max_err(phase_ref, phase_r_arr)

    # ── Verify reconstructed complex signal (mag*exp(i*phase) → small error) ─
    err_signal = _max_err(signal.real, signal_r.real)

    r = {
        'size_mb':    _dir_size_mb(out_dir),
        'ratio':      pv_mri_size / _dir_size_mb(out_dir),
        'err_mag':    err_mag,
        'err_phase':  err_phase,
        'err_signal': err_signal,
    }

    # ── Verify velocity and IVSD (direct float32 → should be 0) ─────────────
    if kvs is not None:
        # Load the saved velocity files directly for exact comparison
        import nrrd
        vel_r_arr = np.stack(
            [nrrd.read(str(out_dir / f'velocity_dir{i}.nrrd'))[0]
             for i in range(vel_ref.shape[3])],
            axis=3,
        )
        r['err_vel']  = _max_err(vel_ref, vel_r_arr)
        r['err_ivsd'] = _max_err(ivsd_ref,
                                 extract_ivsds(signal_r, kvs).astype(np.float32))

    results[label] = r


# ---------------------------------------------------------------------------
# Step 3 – Print summary
# ---------------------------------------------------------------------------

# Show enc_dirs before (XYZ) and after (LPS) rotation
if 'enc_dirs' in params and 'xyz_to_raf' in params:
    import json
    with open(EXPORT_DIR / f'mri_{FORMATS[0][0]}' / 'parameters.json') as fj:
        enc_dirs_lps = np.array(json.load(fj)['enc_dirs'])
    enc_dirs_xyz = np.asarray(params['enc_dirs'])
    print("\nenc_dirs – scanner XYZ  →  LPS (ijk_to_lps = xyz_to_raf @ ijk_to_xyz, no sign-flip):")
    print(f"  {'':>4}  {'XYZ':^38}  {'LPS':^38}")
    for i, (xyz, lps) in enumerate(zip(enc_dirs_xyz, enc_dirs_lps)):
        print(f"  {i:>4}  [{xyz[0]:+.4f}  {xyz[1]:+.4f}  {xyz[2]:+.4f}]"
              f"  [{lps[0]:+.4f}  {lps[1]:+.4f}  {lps[2]:+.4f}]")

print("\n" + "=" * 72)
print("  NRRD Export Summary")
print(f"  Original .pv total : {pv_mri_size:.1f} MB  ({len(mri_files)} frames, {n_enc} encodings)")
print(f"  File layout        : mask + {n_enc}×magnitude + {n_enc}×phase"
      + (f" + {n_enc-1}×velocity" if kvs is not None else "") + " + parameters.json")
print("=" * 72)

header = f"  {'Option':<8} {'Size (MB)':>10} {'Ratio':>8}  {'err mag':>10}  {'err phase':>10}  {'err signal':>12}"
if kvs is not None:
    header += f"  {'err vel':>10}  {'err ivsd':>10}"
print(header)
print(f"  {'-'*66}")

for label, r in results.items():
    line = (f"  {label:<8} {r['size_mb']:>10.1f} {r['ratio']:>8.2f}x"
            f"  {r['err_mag']:>10.2e}  {r['err_phase']:>10.2e}  {r['err_signal']:>12.2e}")
    if kvs is not None:
        line += f"  {r['err_vel']:>10.2e}  {r['err_ivsd']:>10.2e}"
    print(line)

print()
print("  Notes:")
print("  • err mag / err phase / err vel : direct float32 roundtrip → should be 0")
print("  • err signal                    : reconstructed from mag*exp(i*phase) → small rounding")
print("  • err ivsd                      : recomputed from reconstructed signal → small rounding")


# ---------------------------------------------------------------------------
# Step 4 – Plot: file sizes across encodings
# ---------------------------------------------------------------------------

labels = [lbl for lbl, _ in FORMATS]
sizes  = [results[lbl]['size_mb'] for lbl in labels]

x, w = np.arange(len(labels)), 0.5
fig, ax = plt.subplots(figsize=(6, 4))
bars = ax.bar(x, sizes, width=w, color='#4C72B0', alpha=0.85, label='NRRD export')
ax.axhline(pv_mri_size, color='#DD8452', linewidth=1.5, linestyle='--',
           label=f'Original .pv  ({pv_mri_size:.1f} MB)')

for bar, lbl in zip(bars, labels):
    ratio = pv_mri_size / bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + pv_mri_size * 0.01,
            f'{ratio:.2f}×', ha='center', va='bottom', fontsize=9)

ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylabel('Total export size (MB)')
ax.set_title(f'NRRD Export – File Size\n'
             f'({n_enc} encodings × magnitude + phase'
             + (f', {n_enc-1} velocity dirs' if kvs is not None else '') + ')')
ax.legend(fontsize=8)
ax.grid(axis='y', alpha=0.3)
fig.tight_layout()
_save_fig(fig, 'file_sizes.png')

print(f"\nAll done. Results saved to {RESULTS_DIR}/")
