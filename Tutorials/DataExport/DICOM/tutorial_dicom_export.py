"""
DICOM Export Tutorial
======================
Demonstrates how to export 4D-flow MRI data to multi-frame Enhanced MR DICOM
using pydicom, oriented to the DICOM patient LPS coordinate system, and
verifies the integrity of each exported quantity.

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

DICOM defines the patient coordinate system as LPS:

    LPS (DICOM)       positive direction
      L  :  Right → Left          (RL)   ← same as RAF R
      P  :  Anterior → Posterior  (AP)   ← same as RAF A
      S  :  Feet → Head           (FH)   ← same as RAF F

RAF and LPS are identical, so – unlike the NIfTI export, which needs
diag([-1,-1,1,1]) @ xyz_to_raf to reach RAS – **no axis sign-flip is needed**:

    ijk_to_lps = xyz_to_raf @ ijk_to_xyz   (m → mm)

ImageOrientationPatient, ImagePositionPatient, PixelSpacing and
SliceThickness are derived directly from this affine. enc_dirs, kvs and
vencs are saved unchanged (no rotation required).

DICOM representation
---------------------
4D (3D + time) data is represented as a *study* containing many ordinary 3D
Enhanced MR volumes – one volume per (quantity, cardiac phase), each its own
Series (own SeriesInstanceUID/SeriesNumber), sharing StudyInstanceUID and
FrameOfReferenceUID. This is the convention recommended for 4D DICOM at
https://discourse.itk.org/t/ordering-of-4d-dicom-images-while-writing/5277
(see also https://github.com/SimpleITK/SimpleITK/issues/879): "a 4D image is
usually saved as a set of 3D images, each its own series, sharing a study,
distinguished by ContentTime." Each phase additionally carries
TemporalPositionIdentifier/NumberOfTemporalPositions and TriggerTime (spaced
by TR from ms_parameters), so both series-grouping and instance-tag based 4D
readers can reassemble the cine. Every phaseNNN.dcm has NumberOfFrames = nz
and DimensionOrganizationType = '3D' – the simplest, most broadly supported
Enhanced MR organisation, openable as a normal 3D volume by virtually any
DICOM viewer.

  <out_dir>/
    mask/
      phase000.dcm .. phase024.dcm   (nx,ny,nz) uint16 + rescale  ← exact 0/1
    magnitude_enc0/
      phase000.dcm .. phase024.dcm   uint16 + rescale  ← all n_enc
    magnitude_enc1/
    …
    phase_enc0/
      phase000.dcm .. phase024.dcm   uint16 + rescale  ← all n_enc
    phase_enc1/
    …
    velocity_dir0/
      phase000.dcm .. phase024.dcm   uint16 + rescale  ← n_enc-1 dirs
    velocity_dir1/
    …
    parameters.json            kvs, vencs, enc_dirs, geometry, per-quantity scale/offset

Pixel data is stored as uint16 with RescaleSlope/RescaleIntercept (the
_quantize/_dequantize scheme explored in the Uint16Compression tutorial),
computed once per quantity over all phases for consistent windowing across
the cine. This is exactly how scanners store MR pixel data, but unlike
NIfTI's lossless float32 export it introduces a small quantisation error in
magnitude, phase and velocity. The mask round-trips exactly because its
0/1 range maps onto 0/65535 without rounding loss.

Two transfer syntaxes are compared:
  • raw      – Explicit VR Little Endian (uncompressed)
  • deflated – Deflated Explicit VR Little Endian (zlib, DICOM's analogue of gzip)

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png   – total export size vs transfer syntax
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
    save_4dflow_dicom,
    load_4dflow_dicom,
    read_dicom_quantity,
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
    ('raw',      False),   # Explicit VR Little Endian – uncompressed
    ('deflated', True),    # Deflated Explicit VR Little Endian – zlib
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
    return sum(f.stat().st_size for f in Path(directory).rglob('*') if f.is_file()) / 1024 ** 2


def _mb(path):
    return Path(path).stat().st_size / 1024 ** 2


def _max_err(a, b):
    return float(np.max(np.abs(np.asarray(a, np.float64) - np.asarray(b, np.float64))))


def _snr_db(orig, recon):
    orig  = np.asarray(orig,  dtype=np.float64)
    recon = np.asarray(recon, dtype=np.float64)
    noise = float(np.mean((orig - recon) ** 2))
    if noise == 0:
        return np.inf
    return 10.0 * np.log10(float(np.mean(orig ** 2)) / noise)


def _rmse(orig, recon):
    orig  = np.asarray(orig,  dtype=np.float64)
    recon = np.asarray(recon, dtype=np.float64)
    return float(np.sqrt(np.mean((orig - recon) ** 2)))


def _circ_err(a, b):
    """Circular difference a - b wrapped to (-pi, pi]."""
    return np.angle(np.exp(1j * (np.asarray(a, np.float64) - np.asarray(b, np.float64)))).astype(np.float32)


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
# Step 2 – Export and verify for each transfer syntax
# ---------------------------------------------------------------------------

print("\nExporting MRI data …")

results = {}

for label, compressed in tqdm(FORMATS, desc='Transfer syntaxes'):
    out_dir = EXPORT_DIR / f'mri_{label}'

    # ── Export ───────────────────────────────────────────────────────────────
    save_4dflow_dicom(out_dir, dims, spacing, mask, signal, params,
                      compressed=compressed)

    # ── Load back ────────────────────────────────────────────────────────────
    dims_r, spacing_r, mask_r, signal_r, params_r = load_4dflow_dicom(
        out_dir, compressed=compressed)

    # ── Mask (exact roundtrip via 0/1 quantization) ─────────────────────────
    err_mask = _max_err(mask, mask_r)

    # ── Magnitude / phase (uint16 + RescaleSlope/Intercept quantization) ────
    mag_r_arr   = np.abs(signal_r).astype(np.float32)
    phase_r_arr = np.angle(signal_r).astype(np.float32)

    mag_snr  = _snr_db(mag_ref, mag_r_arr)
    mag_rmse = _rmse(mag_ref, mag_r_arr)

    ph_err     = _circ_err(phase_ref, phase_r_arr)
    phase_snr  = _snr_db(phase_ref, phase_r_arr)
    phase_rmse = float(np.sqrt(np.mean(ph_err ** 2)))

    # ── Reconstructed complex signal (mag*exp(i*phase) of quantized data) ───
    err_signal = _max_err(signal.real, signal_r.real)

    r = {
        'size_mb':    _dir_size_mb(out_dir),
        'ratio':      pv_mri_size / _dir_size_mb(out_dir),
        'err_mask':   err_mask,
        'mag_snr':    mag_snr,    'mag_rmse':   mag_rmse,
        'phase_snr':  phase_snr,  'phase_rmse': phase_rmse,
        'err_signal': err_signal,
    }

    # ── Velocity and IVSD ─────────────────────────────────────────────────
    if kvs is not None:
        # Read the directly-exported velocity_dir* volumes (own quantization)
        vel_r_arr = np.stack(
            [read_dicom_quantity(out_dir / f'velocity_dir{i}')
             for i in range(vel_ref.shape[3])],
            axis=3,
        )
        r['vel_snr']  = _snr_db(vel_ref,  vel_r_arr)
        r['vel_rmse'] = _rmse(vel_ref,  vel_r_arr)

        # IVSD recomputed from the reconstructed (quantized mag/phase) signal
        ivsd_r_arr = extract_ivsds(signal_r, kvs).astype(np.float32)
        r['ivsd_snr']  = _snr_db(ivsd_ref, ivsd_r_arr)
        r['ivsd_rmse'] = _rmse(ivsd_ref, ivsd_r_arr)

    results[label] = r


# ---------------------------------------------------------------------------
# Step 3 – Geometry sanity check (read tags back from one exported file)
# ---------------------------------------------------------------------------

import pydicom

quantity_dir = EXPORT_DIR / f'mri_{FORMATS[0][0]}' / 'magnitude_enc0'
ds_p0 = pydicom.dcmread(str(quantity_dir / 'phase000.dcm'))
ds_p1 = pydicom.dcmread(str(quantity_dir / 'phase001.dcm'))
shared = ds_p0.SharedFunctionalGroupsSequence[0]

iop = np.asarray(shared.PlaneOrientationSequence[0].ImageOrientationPatient, dtype=np.float64)
ps  = np.asarray(shared.PixelMeasuresSequence[0].PixelSpacing, dtype=np.float64)
st  = float(shared.PixelMeasuresSequence[0].SliceThickness)
row_dir, col_dir = iop[:3], iop[3:]

positions = np.array([
    item.PlanePositionSequence[0].ImagePositionPatient
    for item in ds_p0.PerFrameFunctionalGroupsSequence
], dtype=np.float64)

print("\nGeometry (read back from magnitude_enc0/phase000.dcm, patient LPS, mm):")
print(f"  ImageOrientationPatient row/col : "
      f"[{row_dir[0]:+.3f} {row_dir[1]:+.3f} {row_dir[2]:+.3f}]  "
      f"[{col_dir[0]:+.3f} {col_dir[1]:+.3f} {col_dir[2]:+.3f}]")
print(f"  |row|, |col| (orthonormal)      : {np.linalg.norm(row_dir):.4f}, {np.linalg.norm(col_dir):.4f}")
print(f"  PixelSpacing (row, col) [mm]    : {ps[0]:.4f}, {ps[1]:.4f}")
print(f"  SliceThickness [mm]             : {st:.4f}")
print(f"  ImagePositionPatient slice 0    : [{positions[0, 0]:+.2f} {positions[0, 1]:+.2f} {positions[0, 2]:+.2f}]")
print(f"  ImagePositionPatient slice {len(positions) - 1:<2}   : "
      f"[{positions[-1, 0]:+.2f} {positions[-1, 1]:+.2f} {positions[-1, 2]:+.2f}]")
print(f"  Slice spacing (from positions)  : {np.linalg.norm(positions[1] - positions[0]):.4f} mm")
print(f"  NumberOfFrames / DimOrgType     : {ds_p0.NumberOfFrames} / {ds_p0.DimensionOrganizationType}")

print("\n4D structure (phase000.dcm vs phase001.dcm of magnitude_enc0):")
print(f"  StudyInstanceUID  shared        : {ds_p0.StudyInstanceUID == ds_p1.StudyInstanceUID}")
print(f"  FrameOfReferenceUID shared      : {ds_p0.FrameOfReferenceUID == ds_p1.FrameOfReferenceUID}")
print(f"  SeriesInstanceUID  differs      : {ds_p0.SeriesInstanceUID != ds_p1.SeriesInstanceUID}")
print(f"  SeriesNumber                    : {ds_p0.SeriesNumber}, {ds_p1.SeriesNumber}")
print(f"  TemporalPositionIdentifier/N    : {ds_p0.TemporalPositionIdentifier}/{ds_p0.NumberOfTemporalPositions}, "
      f"{ds_p1.TemporalPositionIdentifier}/{ds_p1.NumberOfTemporalPositions}")
print(f"  TriggerTime [ms]                : {ds_p0.TriggerTime}, {ds_p1.TriggerTime}")
print(f"  ContentTime                     : {ds_p0.ContentTime}, {ds_p1.ContentTime}")


# ---------------------------------------------------------------------------
# Step 4 – Print summary
# ---------------------------------------------------------------------------

print("\n" + "=" * 78)
print("  DICOM Export Summary")
print(f"  Original .pv total : {pv_mri_size:.1f} MB  ({len(mri_files)} frames, {n_enc} encodings)")
print(f"  File layout        : mask + {n_enc}xmagnitude + {n_enc}xphase"
      + (f" + {n_enc - 1}xvelocity" if kvs is not None else "") + " + parameters.json")
print(f"  Pixel encoding     : Enhanced MR multi-frame, uint16 + RescaleSlope/Intercept")
print("=" * 78)

print(f"\n  {'Option':<10} {'Size (MB)':>10} {'Ratio':>8}  {'err mask':>10} {'err signal':>12}")
print(f"  {'-'*52}")
for label, r in results.items():
    print(f"  {label:<10} {r['size_mb']:>10.1f} {r['ratio']:>8.2f}x"
          f"  {r['err_mask']:>10.1e} {r['err_signal']:>12.2e}")

header = (f"\n  {'Option':<10} {'Mag SNR(dB)':>11} {'Mag RMSE':>10}"
          f" {'Phs SNR(dB)':>11} {'Phs RMSE(rad)':>13}")
if kvs is not None:
    header += f" {'Vel SNR(dB)':>11} {'Vel RMSE':>10} {'IVSD SNR(dB)':>12} {'IVSD RMSE':>10}"
print(header)
print(f"  {'-'*(len(header.strip()) + 1)}")

for label, r in results.items():
    line = (f"  {label:<10} {r['mag_snr']:>11.2f} {r['mag_rmse']:>10.2e}"
            f" {r['phase_snr']:>11.2f} {r['phase_rmse']:>13.2e}")
    if kvs is not None:
        line += (f" {r['vel_snr']:>11.2f} {r['vel_rmse']:>10.2e}"
                 f" {r['ivsd_snr']:>12.2f} {r['ivsd_rmse']:>10.2e}")
    print(line)

print()
print("  Notes:")
print("  • err mask           : exact roundtrip (0/1 -> 0/65535 -> 0.0/1.0) -> 0")
print("  • mag/phase/vel SNR & RMSE : uint16 + RescaleSlope/Intercept quantization")
print("                         (see the Uint16Compression tutorial for context)")
print("  • err signal         : reconstructed from mag*exp(i*phase) of quantized data")
print("  • vel                : compared against the directly-exported velocity_dir*.dcm files")
print("  • ivsd               : recomputed from the reconstructed (quantized) signal")


# ---------------------------------------------------------------------------
# Step 5 – Plot: file sizes across transfer syntaxes
# ---------------------------------------------------------------------------

labels = [lbl for lbl, _ in FORMATS]
sizes  = [results[lbl]['size_mb'] for lbl in labels]

x, w = np.arange(len(labels)), 0.5
fig, ax = plt.subplots(figsize=(6, 4))
bars = ax.bar(x, sizes, width=w, color='#4C72B0', alpha=0.85, label='DICOM export')
ax.axhline(pv_mri_size, color='#DD8452', linewidth=1.5, linestyle='--',
           label=f'Original .pv  ({pv_mri_size:.1f} MB)')

for bar, lbl in zip(bars, labels):
    ratio = pv_mri_size / bar.get_height()
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + pv_mri_size * 0.01,
            f'{ratio:.2f}×', ha='center', va='bottom', fontsize=9)

ax.set_xticks(x)
ax.set_xticklabels(labels)
ax.set_ylabel('Total export size (MB)')
ax.set_title(f'DICOM Export – File Size\n'
             f'({n_enc} encodings × magnitude + phase'
             + (f', {n_enc - 1} velocity dirs' if kvs is not None else '') + ')')
ax.legend(fontsize=8)
ax.grid(axis='y', alpha=0.3)
fig.tight_layout()
_save_fig(fig, 'file_sizes.png')

print(f"\nAll done. Results saved to {RESULTS_DIR}/")
