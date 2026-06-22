"""
Uint16 Compression Tutorial
============================
Demonstrates how to compress 4D-flow MRI, CFD ground-truth, and coil
sensitivity data to uint16 and evaluates the resulting loss of information.

Dataset used
------------
  Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/
    Data/         – 25 4D-flow MRI frames (7-point encoding, 2 Vencs)
                    – sensitivity.pv: 8-coil complex sensitivity maps
    GroundTruth/  – 100 CFD ground-truth frames (U, p, diag_RST)
                    → only the middle frame is evaluated for speed

Two MRI compression strategies are compared:
  • mag/phase  – quantise |signal| and angle(signal) independently
  • real/imag  – quantise real and imaginary parts independently

CFD and coil sensitivity data are quantised field-by-field (each component
independently) via the generic compress_fields_pv/read_fields_pv helpers.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  file_sizes.png
  mri_magphase_histograms.png
  mri_realimag_histograms.png
  mri_comparison_snr.png
  mri_spatial_magphase.png
  mri_spatial_realimag.png
  cfd_histograms.png
  cfd_spatial.png
  sensitivity_histograms.png
  sensitivity_spatial.png
"""

import sys
import glob
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from tqdm import tqdm, trange

# Locate Scripts/ relative to this file (3 levels up = repo root)
REPO_ROOT = Path(__file__).parents[3]
sys.path.insert(0, str(REPO_ROOT / 'Scripts'))

from dataHandler import (
    compress_mri_frame,
    compress_fields_pv,
    read_4dflow_frames,
    read_fields_pv,
)
from flowProcessing import extract_velocities, extract_ivsds

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

DATA_DIR = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'
GT_DIR   = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'GroundTruth'

HERE          = Path(__file__).parent
COMP_MP_DIR   = HERE / 'Compressed' / 'MagPhase'
COMP_RI_DIR   = HERE / 'Compressed' / 'RealImag'
COMP_GT_DIR   = HERE / 'Compressed' / 'GroundTruth'
COMP_SENS_DIR = HERE / 'Compressed' / 'Sensitivity'
RESULTS_DIR   = HERE / 'Results'

for d in (COMP_MP_DIR, COMP_RI_DIR, COMP_GT_DIR, COMP_SENS_DIR, RESULTS_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sorted_pv(directory, pattern):
    """Return a sorted list of .pv paths matching pattern in directory."""
    files = sorted(
        glob.glob(str(directory / pattern)),
        key=lambda f: int(re.search(r'_(\d+)\.pv$', f).group(1)),
    )
    if not files:
        raise FileNotFoundError(f"No '{pattern}' files found in {directory}")
    return [Path(f) for f in files]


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
    """Circular difference a − b wrapped to (−π, π]."""
    return np.angle(np.exp(1j * (np.asarray(a, np.float64) - np.asarray(b, np.float64)))).astype(np.float32)


def _mid_slice(arr):
    """Middle axial (z) slice of a spatial array."""
    return arr[:, :, arr.shape[2] // 2]


def _subsample(arr, n=200_000):
    flat = np.asarray(arr).ravel()
    return flat if flat.size <= n else flat[np.random.choice(flat.size, n, replace=False)]


# ---------------------------------------------------------------------------
# Step 1 – Compress MRI frames (all 25 frames, both modes)
# ---------------------------------------------------------------------------

mri_files = _sorted_pv(DATA_DIR, '7p_4DFlow_*.pv')
print(f"Found {len(mri_files)} MRI frames in {DATA_DIR.name}/")

print("\nCompressing MRI frames – mag/phase …")
for src in tqdm(mri_files):
    compress_mri_frame(src, COMP_MP_DIR / src.name, mode='magphase')

print("Compressing MRI frames – real/imag …")
for src in tqdm(mri_files):
    compress_mri_frame(src, COMP_RI_DIR / src.name, mode='realimag')

# Compression ratios (mean over all frames)
orig_sizes = np.array([src.stat().st_size              for src in mri_files])
mp_sizes   = np.array([(COMP_MP_DIR / src.name).stat().st_size for src in mri_files])
ri_sizes   = np.array([(COMP_RI_DIR / src.name).stat().st_size for src in mri_files])
ratio_mp   = float(np.mean(orig_sizes / mp_sizes))
ratio_ri   = float(np.mean(orig_sizes / ri_sizes))


# ---------------------------------------------------------------------------
# Step 2 – Compress a single CFD frame (middle frame for speed)
# ---------------------------------------------------------------------------

gt_files = _sorted_pv(GT_DIR, 'aorta_*.pv')
mid_gt   = len(gt_files) // 2
src_gt   = gt_files[mid_gt]
print(f"\nFound {len(gt_files)} CFD frames. Compressing middle frame only (index {mid_gt}) …")
compress_fields_pv(src_gt, COMP_GT_DIR / src_gt.name)
ratio_cfd = src_gt.stat().st_size / (COMP_GT_DIR / src_gt.name).stat().st_size


# ---------------------------------------------------------------------------
# Step 2b – Compress the coil sensitivity field
# ---------------------------------------------------------------------------

src_sens = DATA_DIR / 'sensitivity.pv'
print(f"\nCompressing coil sensitivity field …")
compress_fields_pv(src_sens, COMP_SENS_DIR / src_sens.name)
ratio_sens = src_sens.stat().st_size / (COMP_SENS_DIR / src_sens.name).stat().st_size


# ---------------------------------------------------------------------------
# Step 3 – Load all MRI frames and compute derived quantities
# ---------------------------------------------------------------------------

print("\nLoading MRI frames …")
dims, spacing, mask_all, sig_orig, params = read_4dflow_frames(str(DATA_DIR    / '7p_4DFlow_*.pv'))
_,    _,       _,        sig_mp,   _      = read_4dflow_frames(str(COMP_MP_DIR / '7p_4DFlow_*.pv'))
_,    _,       _,        sig_ri,   _      = read_4dflow_frames(str(COMP_RI_DIR / '7p_4DFlow_*.pv'))

# sig_*  : (*dims, n_enc, n_frames)   complex
# mask_all : (*dims, n_frames)

n_frames = sig_orig.shape[-1]
mid_mri  = n_frames // 2

kvs = np.asarray(params['kvs']).ravel().astype(np.float64) if 'kvs' in params else None

# Compute velocities and IVSDs for all frames in one call
# extract_* functions operate along axis 3 and broadcast over the trailing
# frame axis via the '...' in their indexing, returning (*dims, n_enc-1, n_frames)
if kvs is not None:
    vel_orig  = extract_velocities(sig_orig, kvs)
    vel_mp    = extract_velocities(sig_mp,   kvs)
    vel_ri    = extract_velocities(sig_ri,   kvs)
    ivsd_orig = extract_ivsds(sig_orig, kvs)
    ivsd_mp   = extract_ivsds(sig_mp,   kvs)
    ivsd_ri   = extract_ivsds(sig_ri,   kvs)


# ---------------------------------------------------------------------------
# Step 4 – Evaluate MRI compression quality frame by frame
# ---------------------------------------------------------------------------

print("Evaluating MRI compression quality …")

metrics = {
    mode: {
        'mag_snr':    [], 'mag_rmse':    [],
        'phase_snr':  [], 'phase_rmse':  [],
        'vel_snr':    [], 'vel_rmse':    [],   # full image
        'vel_snr_m':  [], 'vel_rmse_m':  [],   # masked
        'ivsd_snr':   [], 'ivsd_rmse':   [],   # full image
        'ivsd_snr_m': [], 'ivsd_rmse_m': [],   # masked
    }
    for mode in ('magphase', 'realimag')
}

hist_samples = {
    mode: {'mag': [], 'phase': [], 'vel_m': [], 'ivsd_m': []}
    for mode in ('magphase', 'realimag')
}

for i in trange(n_frames, desc='Frames'):
    sig_o = sig_orig[..., i]   # (*dims, n_enc)
    sig_c = {'magphase': sig_mp[..., i], 'realimag': sig_ri[..., i]}
    mask_flat = mask_all[..., i].ravel().astype(bool)

    for mode_key, sig_r in sig_c.items():

        # ── Magnitude ────────────────────────────────────────────────────────
        mag_o = np.abs(sig_o).astype(np.float32)
        mag_r = np.abs(sig_r).astype(np.float32)
        metrics[mode_key]['mag_snr'].append(_snr_db(mag_o, mag_r))
        metrics[mode_key]['mag_rmse'].append(_rmse(mag_o, mag_r))
        hist_samples[mode_key]['mag'].append(_subsample(mag_o - mag_r))

        # ── Phase (circular error) ────────────────────────────────────────────
        ph_o   = np.angle(sig_o).astype(np.float32)
        ph_r   = np.angle(sig_r).astype(np.float32)
        ph_err = _circ_err(ph_o, ph_r)
        metrics[mode_key]['phase_snr'].append(_snr_db(ph_o, ph_r))
        metrics[mode_key]['phase_rmse'].append(float(np.sqrt(np.mean(ph_err ** 2))))
        hist_samples[mode_key]['phase'].append(_subsample(ph_err))

        # ── Velocity and IVSD ─────────────────────────────────────────────────
        if kvs is not None:
            vel_o_i  = vel_orig[..., i]
            vel_r_i  = vel_mp[..., i]   if mode_key == 'magphase' else vel_ri[..., i]
            ivsd_o_i = ivsd_orig[..., i]
            ivsd_r_i = ivsd_mp[..., i]  if mode_key == 'magphase' else ivsd_ri[..., i]

            # Full-image metrics
            metrics[mode_key]['vel_snr'].append(_snr_db(vel_o_i, vel_r_i))
            metrics[mode_key]['vel_rmse'].append(_rmse(vel_o_i, vel_r_i))
            metrics[mode_key]['ivsd_snr'].append(_snr_db(ivsd_o_i, ivsd_r_i))
            metrics[mode_key]['ivsd_rmse'].append(_rmse(ivsd_o_i, ivsd_r_i))

            # Masked metrics
            vel_o_m  = vel_o_i.reshape(-1, vel_o_i.shape[-1])[mask_flat]
            vel_r_m  = vel_r_i.reshape(-1, vel_r_i.shape[-1])[mask_flat]
            ivsd_o_m = ivsd_o_i.reshape(-1, ivsd_o_i.shape[-1])[mask_flat]
            ivsd_r_m = ivsd_r_i.reshape(-1, ivsd_r_i.shape[-1])[mask_flat]

            metrics[mode_key]['vel_snr_m'].append(_snr_db(vel_o_m, vel_r_m))
            metrics[mode_key]['vel_rmse_m'].append(_rmse(vel_o_m, vel_r_m))
            metrics[mode_key]['ivsd_snr_m'].append(_snr_db(ivsd_o_m, ivsd_r_m))
            metrics[mode_key]['ivsd_rmse_m'].append(_rmse(ivsd_o_m, ivsd_r_m))

            hist_samples[mode_key]['vel_m'].append(_subsample(vel_o_m - vel_r_m))
            hist_samples[mode_key]['ivsd_m'].append(_subsample(ivsd_o_m - ivsd_r_m))

# Collect middle-frame arrays for spatial visualisation
vis_mri = dict(
    dims=dims, spacing=spacing,
    mask=mask_all[..., mid_mri],
    sig_orig=sig_orig[..., mid_mri],
    sig_mp=sig_mp[..., mid_mri],
    sig_ri=sig_ri[..., mid_mri],
)
if kvs is not None:
    vis_mri.update(
        vel_orig=vel_orig[..., mid_mri],   vel_mp=vel_mp[..., mid_mri],   vel_ri=vel_ri[..., mid_mri],
        ivsd_orig=ivsd_orig[..., mid_mri], ivsd_mp=ivsd_mp[..., mid_mri], ivsd_ri=ivsd_ri[..., mid_mri],
    )


# ---------------------------------------------------------------------------
# Step 5 – Load and evaluate CFD compression (single middle frame)
# ---------------------------------------------------------------------------

print(f"\nEvaluating CFD compression quality (frame {mid_gt}) …")

dims_g, _, fields_orig, _  = read_fields_pv(src_gt)
_,      _, fields_recon, _ = read_fields_pv(COMP_GT_DIR / src_gt.name)

cfd_metrics = {}
cfd_hist    = {}
cfd_vis     = {}

for key in fields_orig:
    o = fields_orig[key].astype(np.float64)
    r = fields_recon[key].astype(np.float64)
    cfd_metrics[key] = {'snr': _snr_db(o, r), 'rmse': _rmse(o, r)}
    cfd_hist[key]    = _subsample(o - r)
    cfd_vis[key]     = {'orig': fields_orig[key], 'recon': fields_recon[key]}


# ---------------------------------------------------------------------------
# Step 5b – Load and evaluate coil sensitivity compression
# ---------------------------------------------------------------------------

print("\nEvaluating coil sensitivity compression quality …")

dims_s, _, fields_orig_s, _  = read_fields_pv(src_sens)
_,      _, fields_recon_s, _ = read_fields_pv(COMP_SENS_DIR / src_sens.name)

sens_metrics = {}
sens_hist    = {}
sens_vis     = {}

for key in fields_orig_s:
    o = fields_orig_s[key].astype(np.float64)
    r = fields_recon_s[key].astype(np.float64)
    sens_metrics[key] = {'snr': _snr_db(o, r), 'rmse': _rmse(o, r)}
    sens_hist[key]    = _subsample(o - r)
    sens_vis[key]     = {'orig': fields_orig_s[key], 'recon': fields_recon_s[key]}


# ---------------------------------------------------------------------------
# Step 6 – Print summary tables
# ---------------------------------------------------------------------------

def _mean(lst):
    return float(np.mean(lst)) if lst else float('nan')


print("\n" + "=" * 66)
print("  MRI Compression Summary (mean over all frames)")
print("=" * 66)
print(f"  {'Compression ratio':<34} {ratio_mp:>11.2f}x {ratio_ri:>11.2f}x")
print(f"  {'Metric':<34} {'Mag/Phase':>12} {'Real/Imag':>12}")
print(f"  {'-'*58}")

rows = [
    ('Magnitude   SNR  (dB)',        'mag_snr'),
    ('Magnitude   RMSE',             'mag_rmse'),
    ('Phase       SNR  (dB)',        'phase_snr'),
    ('Phase       RMSE (rad)',       'phase_rmse'),
    ('Velocity    SNR  (dB) [full]', 'vel_snr'),
    ('Velocity    RMSE (m/s)[full]', 'vel_rmse'),
    ('Velocity    SNR  (dB) [mask]', 'vel_snr_m'),
    ('Velocity    RMSE (m/s)[mask]', 'vel_rmse_m'),
    ('IVSD        SNR  (dB) [full]', 'ivsd_snr'),
    ('IVSD        RMSE (m/s)[full]', 'ivsd_rmse'),
    ('IVSD        SNR  (dB) [mask]', 'ivsd_snr_m'),
    ('IVSD        RMSE (m/s)[mask]', 'ivsd_rmse_m'),
]

for label, key in rows:
    mp_vals = metrics['magphase'][key]
    if not mp_vals:
        continue
    print(f"  {label:<34} {_mean(mp_vals):>12.4f} {_mean(metrics['realimag'][key]):>12.4f}")

print("\n" + "=" * 66)
print(f"  CFD Compression (frame {mid_gt})")
print("=" * 66)
print(f"  Compression ratio: {ratio_cfd:.2f}x")
for key, m in cfd_metrics.items():
    print(f"  [{key}]  SNR = {m['snr']:.2f} dB   RMSE = {m['rmse']:.4e}")

print("\n" + "=" * 66)
print("  Coil Sensitivity Compression")
print("=" * 66)
print(f"  Compression ratio: {ratio_sens:.2f}x")
for key, m in sens_metrics.items():
    print(f"  [{key}]  SNR = {m['snr']:.2f} dB   RMSE = {m['rmse']:.4e}")


# ---------------------------------------------------------------------------
# Step 7 – Plots
# ---------------------------------------------------------------------------

PALETTE = {
    'mag':      '#4C72B0',
    'phase':    '#DD8452',
    'vel_m':    '#55A868',
    'ivsd_m':   '#C44E52',
    'magphase': '#4C72B0',
    'realimag': '#DD8452',
}


def _save(fig, name):
    path = RESULTS_DIR / name
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Saved {path.name}")


# ── File size comparison (compressed vs original .pv) ────────────────────────

mri_total_orig = orig_sizes.sum() / 1024 ** 2
mri_total_mp   = mp_sizes.sum()   / 1024 ** 2
mri_total_ri   = ri_sizes.sum()   / 1024 ** 2

cfd_orig_mb = src_gt.stat().st_size / 1024 ** 2
cfd_comp_mb = (COMP_GT_DIR / src_gt.name).stat().st_size / 1024 ** 2

sens_orig_mb = src_sens.stat().st_size / 1024 ** 2
sens_comp_mb = (COMP_SENS_DIR / src_sens.name).stat().st_size / 1024 ** 2

fig, axes = plt.subplots(1, 3, figsize=(15, 4))
fig.suptitle('Uint16 Compression – File Size', fontsize=11)

# MRI: mag/phase vs real/imag
ax = axes[0]
mri_labels = ['Mag/Phase', 'Real/Imag']
mri_sizes  = [mri_total_mp, mri_total_ri]
bars = ax.bar(mri_labels, mri_sizes, width=0.6,
               color=[PALETTE['magphase'], PALETTE['realimag']], alpha=0.85)
ax.axhline(mri_total_orig, color='k', linewidth=1.5, linestyle='--',
           label=f'Original .pv  ({mri_total_orig:.1f} MB)')
for bar, size in zip(bars, mri_sizes):
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + mri_total_orig * 0.01,
            f'{mri_total_orig / size:.2f}×', ha='center', va='bottom', fontsize=9)
ax.set_ylabel('Total file size (MB)')
ax.set_title(f'MRI ({len(mri_files)} frames)')
ax.legend(fontsize=8)
ax.grid(axis='y', alpha=0.3)

# CFD: uint16-compressed middle frame
ax = axes[1]
bar = ax.bar(['uint16'], [cfd_comp_mb], width=0.4, color=PALETTE['ivsd_m'], alpha=0.85)[0]
ax.axhline(cfd_orig_mb, color='k', linewidth=1.5, linestyle='--',
           label=f'Original .pv  ({cfd_orig_mb:.2f} MB)')
ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + cfd_orig_mb * 0.01,
        f'{cfd_orig_mb / cfd_comp_mb:.2f}×', ha='center', va='bottom', fontsize=9)
ax.set_ylabel('File size (MB)')
ax.set_title(f'CFD (frame {mid_gt})')
ax.legend(fontsize=8)
ax.grid(axis='y', alpha=0.3)

# Sensitivity: uint16-compressed coil sensitivity field
ax = axes[2]
bar = ax.bar(['uint16'], [sens_comp_mb], width=0.4, color=PALETTE['vel_m'], alpha=0.85)[0]
ax.axhline(sens_orig_mb, color='k', linewidth=1.5, linestyle='--',
           label=f'Original .pv  ({sens_orig_mb:.2f} MB)')
ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + sens_orig_mb * 0.01,
        f'{sens_orig_mb / sens_comp_mb:.2f}×', ha='center', va='bottom', fontsize=9)
ax.set_ylabel('File size (MB)')
ax.set_title('Coil Sensitivity')
ax.legend(fontsize=8)
ax.grid(axis='y', alpha=0.3)

fig.tight_layout()
_save(fig, 'file_sizes.png')


# ── MRI error histograms (one figure per mode) ───────────────────────────────

for mode_key, mode_label in (('magphase', 'Mag/Phase'), ('realimag', 'Real/Imag')):
    fields_h = [
        ('mag',    'Magnitude error',           PALETTE['mag']),
        ('phase',  'Phase error (rad)',          PALETTE['phase']),
        ('vel_m',  'Velocity error (m/s)\n[masked]', PALETTE['vel_m']),
        ('ivsd_m', 'IVSD error (m/s)\n[masked]',     PALETTE['ivsd_m']),
    ]
    fields_h = [(k, lbl, col) for k, lbl, col in fields_h if hist_samples[mode_key][k]]

    nc  = len(fields_h)
    fig, axes = plt.subplots(1, nc, figsize=(4.5 * nc, 4), squeeze=False)
    fig.suptitle(f'MRI Quantisation Error Distributions – {mode_label}', fontsize=11)

    for j, (k, lbl, col) in enumerate(fields_h):
        err = np.concatenate(hist_samples[mode_key][k])
        ax  = axes[0, j]
        ax.hist(err, bins=120, color=col, density=True, alpha=0.85, edgecolor='none')
        ax.axvline(0, color='k', linewidth=0.9, linestyle='--', alpha=0.6)
        ax.set_title(f'{lbl}\nμ={err.mean():.2e}  σ={err.std():.2e}', fontsize=8)
        ax.set_xlabel('Error', fontsize=8)
        ax.set_ylabel('Density', fontsize=8)
        ax.tick_params(labelsize=7)

    fig.tight_layout()
    _save(fig, f'mri_{mode_key}_histograms.png')


# ── MRI SNR comparison bar chart (masked metrics) ────────────────────────────

bar_groups = [
    ('Magnitude',     'mag_snr'),
    ('Phase',         'phase_snr'),
    ('Vel (full)',    'vel_snr'),
    ('Vel (masked)',  'vel_snr_m'),
    ('IVSD (full)',   'ivsd_snr'),
    ('IVSD (masked)', 'ivsd_snr_m'),
]
bar_groups = [(lbl, k) for lbl, k in bar_groups if metrics['magphase'][k]]

bar_labels = [lbl for lbl, _ in bar_groups]
mp_snrs    = [_mean(metrics['magphase'][k]) for _, k in bar_groups]
ri_snrs    = [_mean(metrics['realimag'][k]) for _, k in bar_groups]

x, w = np.arange(len(bar_labels)), 0.35
fig, ax = plt.subplots(figsize=(10, 4))
ax.bar(x - w/2, mp_snrs, width=w, label='Mag/Phase', color=PALETTE['magphase'], alpha=0.85)
ax.bar(x + w/2, ri_snrs, width=w, label='Real/Imag', color=PALETTE['realimag'], alpha=0.85)
ax.set_xticks(x)
ax.set_xticklabels(bar_labels, rotation=20, ha='right')
ax.set_ylabel('Mean SNR (dB)')
ax.set_title('MRI Uint16 Compression – SNR Comparison')
ax.legend()
ax.grid(axis='y', alpha=0.3)
fig.tight_layout()
_save(fig, 'mri_comparison_snr.png')


# ── MRI spatial error maps (middle frame) ────────────────────────────────────

for mode_key, mode_label in (('magphase', 'Mag/Phase'), ('realimag', 'Real/Imag')):
    sig_o    = vis_mri['sig_orig']
    sig_comp = vis_mri['sig_mp'] if mode_key == 'magphase' else vis_mri['sig_ri']
    panels   = []

    # Magnitude (encoding 0)
    mag_o = np.abs(sig_o[..., 0]).astype(np.float32)
    mag_r = np.abs(sig_comp[..., 0]).astype(np.float32)
    panels.append(('Magnitude [enc 0]',
                    _mid_slice(mag_o), _mid_slice(np.abs(mag_o - mag_r))))

    # Phase (encoding 0, circular error)
    ph_o = np.angle(sig_o[..., 0]).astype(np.float32)
    ph_r = np.angle(sig_comp[..., 0]).astype(np.float32)
    panels.append(('Phase [enc 0] (rad)',
                    _mid_slice(ph_o), _mid_slice(np.abs(_circ_err(ph_o, ph_r)))))

    # Velocity magnitude and IVSD mean
    if 'vel_orig' in vis_mri:
        vel_o_v  = vis_mri['vel_orig']
        vel_r_v  = vis_mri['vel_mp']   if mode_key == 'magphase' else vis_mri['vel_ri']
        ivsd_o_v = vis_mri['ivsd_orig']
        ivsd_r_v = vis_mri['ivsd_mp']  if mode_key == 'magphase' else vis_mri['ivsd_ri']

        vmag_o = np.sqrt(np.sum(vel_o_v ** 2, axis=-1)).astype(np.float32)
        vmag_r = np.sqrt(np.sum(vel_r_v ** 2, axis=-1)).astype(np.float32)
        panels.append(('|Velocity| (m/s)',
                        _mid_slice(vmag_o), _mid_slice(np.abs(vmag_o - vmag_r))))

        ivsd_mean_o = ivsd_o_v.mean(axis=-1).astype(np.float32)
        ivsd_mean_r = ivsd_r_v.mean(axis=-1).astype(np.float32)
        panels.append(('IVSD mean (m/s)',
                        _mid_slice(ivsd_mean_o), _mid_slice(np.abs(ivsd_mean_o - ivsd_mean_r))))

    nc  = len(panels)
    fig, axes = plt.subplots(2, nc, figsize=(3.8 * nc, 7), squeeze=False)
    fig.suptitle(f'Middle Axial Slice – MRI {mode_label}', fontsize=11)

    for j, (name, orig_2d, err_2d) in enumerate(panels):
        cmap = 'RdBu_r' if 'Phase' in name else 'gray'
        im0  = axes[0, j].imshow(orig_2d[::-1, ::-1], cmap=cmap, origin='lower', aspect='equal')
        axes[0, j].set_title(f'Original\n{name}', fontsize=8)
        axes[0, j].axis('off')
        plt.colorbar(im0, ax=axes[0, j], fraction=0.046, pad=0.04)

        vmax_e = float(np.percentile(err_2d[err_2d > 0], 99)) if (err_2d > 0).any() else 1.0
        im1    = axes[1, j].imshow(err_2d[::-1, ::-1], cmap='hot', origin='lower', aspect='equal',
                                    vmin=0, vmax=vmax_e)
        axes[1, j].set_title(f'|Error|\n{name}', fontsize=8)
        axes[1, j].axis('off')
        plt.colorbar(im1, ax=axes[1, j], fraction=0.046, pad=0.04)

    fig.tight_layout()
    _save(fig, f'mri_spatial_{mode_key}.png')


# ── CFD error histograms (single frame) ──────────────────────────────────────

if cfd_hist:
    keys_cfd = list(cfd_hist.keys())
    nc       = len(keys_cfd)
    fig, axes = plt.subplots(1, nc, figsize=(4.5 * nc, 4), squeeze=False)
    fig.suptitle(f'CFD Uint16 Quantisation Error Distributions (frame {mid_gt})', fontsize=11)

    for j, key in enumerate(keys_cfd):
        err = cfd_hist[key]
        ax  = axes[0, j]
        ax.hist(err, bins=120, density=True, alpha=0.85, edgecolor='none')
        ax.axvline(0, color='k', linewidth=0.9, linestyle='--', alpha=0.6)
        ax.set_title(f'{key}\nμ={err.mean():.2e}  σ={err.std():.2e}', fontsize=8)
        ax.set_xlabel('Error', fontsize=8)
        ax.set_ylabel('Density', fontsize=8)
        ax.tick_params(labelsize=7)

    fig.tight_layout()
    _save(fig, 'cfd_histograms.png')


# ── CFD spatial error maps ────────────────────────────────────────────────────

if cfd_vis:
    keys_cfd = list(cfd_vis.keys())
    nc       = len(keys_cfd)
    fig, axes = plt.subplots(2, nc, figsize=(3.8 * nc, 7), squeeze=False)
    fig.suptitle(f'Middle Axial Slice – CFD Ground Truth (frame {mid_gt})', fontsize=11)

    for j, key in enumerate(keys_cfd):
        orig_f  = cfd_vis[key]['orig']
        recon_f = cfd_vis[key]['recon']

        if orig_f.ndim == 4:
            orig_2d  = _mid_slice(np.sqrt(np.sum(orig_f  ** 2, axis=-1)).astype(np.float32))
            recon_2d = _mid_slice(np.sqrt(np.sum(recon_f ** 2, axis=-1)).astype(np.float32))
            name     = f'|{key}|'
        else:
            orig_2d  = _mid_slice(orig_f.astype(np.float32))
            recon_2d = _mid_slice(recon_f.astype(np.float32))
            name     = key

        err_2d = np.abs(orig_2d - recon_2d)

        im0 = axes[0, j].imshow(orig_2d[::-1, ::-1], cmap='viridis', origin='lower', aspect='equal')
        axes[0, j].set_title(f'Original\n{name}', fontsize=8)
        axes[0, j].axis('off')
        plt.colorbar(im0, ax=axes[0, j], fraction=0.046, pad=0.04)

        vmax_e = float(np.percentile(err_2d[err_2d > 0], 99)) if (err_2d > 0).any() else 1.0
        im1    = axes[1, j].imshow(err_2d[::-1, ::-1], cmap='hot', origin='lower', aspect='equal',
                                    vmin=0, vmax=vmax_e)
        axes[1, j].set_title(f'|Error|\n{name}', fontsize=8)
        axes[1, j].axis('off')
        plt.colorbar(im1, ax=axes[1, j], fraction=0.046, pad=0.04)

    fig.tight_layout()
    _save(fig, 'cfd_spatial.png')


# ── Sensitivity error histograms ──────────────────────────────────────────────

if sens_hist:
    keys_sens = list(sens_hist.keys())
    nc        = len(keys_sens)
    fig, axes = plt.subplots(1, nc, figsize=(4.5 * nc, 4), squeeze=False)
    fig.suptitle('Coil Sensitivity Uint16 Quantisation Error Distributions', fontsize=11)

    for j, key in enumerate(keys_sens):
        err = sens_hist[key]
        ax  = axes[0, j]
        ax.hist(err, bins=120, density=True, alpha=0.85, edgecolor='none')
        ax.axvline(0, color='k', linewidth=0.9, linestyle='--', alpha=0.6)
        ax.set_title(f'{key}\nμ={err.mean():.2e}  σ={err.std():.2e}', fontsize=8)
        ax.set_xlabel('Error', fontsize=8)
        ax.set_ylabel('Density', fontsize=8)
        ax.tick_params(labelsize=7)

    fig.tight_layout()
    _save(fig, 'sensitivity_histograms.png')


# ── Sensitivity spatial error maps ────────────────────────────────────────────

if sens_vis:
    keys_sens = list(sens_vis.keys())
    nc        = len(keys_sens)
    fig, axes = plt.subplots(2, nc, figsize=(3.8 * nc, 7), squeeze=False)
    fig.suptitle('Middle Axial Slice – Coil Sensitivity (RSS over coils)', fontsize=11)

    for j, key in enumerate(keys_sens):
        orig_f  = sens_vis[key]['orig']
        recon_f = sens_vis[key]['recon']

        if orig_f.ndim == 4:
            orig_2d  = _mid_slice(np.sqrt(np.sum(orig_f  ** 2, axis=-1)).astype(np.float32))
            recon_2d = _mid_slice(np.sqrt(np.sum(recon_f ** 2, axis=-1)).astype(np.float32))
            name     = f'|{key}|'
        else:
            orig_2d  = _mid_slice(orig_f.astype(np.float32))
            recon_2d = _mid_slice(recon_f.astype(np.float32))
            name     = key

        err_2d = np.abs(orig_2d - recon_2d)

        im0 = axes[0, j].imshow(orig_2d[::-1, ::-1], cmap='viridis', origin='lower', aspect='equal')
        axes[0, j].set_title(f'Original\n{name}', fontsize=8)
        axes[0, j].axis('off')
        plt.colorbar(im0, ax=axes[0, j], fraction=0.046, pad=0.04)

        vmax_e = float(np.percentile(err_2d[err_2d > 0], 99)) if (err_2d > 0).any() else 1.0
        im1    = axes[1, j].imshow(err_2d[::-1, ::-1], cmap='hot', origin='lower', aspect='equal',
                                    vmin=0, vmax=vmax_e)
        axes[1, j].set_title(f'|Error|\n{name}', fontsize=8)
        axes[1, j].axis('off')
        plt.colorbar(im1, ax=axes[1, j], fraction=0.046, pad=0.04)

    fig.tight_layout()
    _save(fig, 'sensitivity_spatial.png')


print(f"\nAll done. Results saved to {RESULTS_DIR}/")
