"""
Data Download / Setup
======================
Downloads the example RACLETTE data used by the other tutorials directly from
the public ETH Zurich "libdrive" share via WebDAV, using the `webdav4` package
-- a download-on-setup alternative to bundling multi-GB example data in git.

The share (DOI: 10.3929/ethz-c-000799752) hosts the full RACLETTE cohort that
ExampleData/ is sampled from:
  7p_2Venc            -- 139 subjects (4D flow, 7-point encoding, 2 Vencs)
  7p_2Venc_Breathing  --  25 subjects (5D flow, respiratory bins)
  7p_2Venc_Super      --  25 subjects (multi-resolution)
  13p_2Venc_ICOSA     --  25 subjects (13-point icosahedral encoding)

Each <variant>/<subject>/ follows the same layout as ExampleData/Example_*:
  meta.json (7p_2Venc_Super: meta_low/mid/high.json instead)
                 -- hemodynamic & geometric metadata for this subject
  Data/          -- MRI frames + coil sensitivity (.pv, same format as ExampleData)
  GroundTruth/   -- CFD reference frames (.pv)
  Visualization/ -- preview GIFs

The share is read-only and public: the token below is used as the WebDAV
"username" with an empty password -- no account or credentials needed.

Pipeline
--------
  1. Connect via webdav4.Client and browse the top-level catalog.
  2. Part A (light, ~1 MB total): download the meta file for every subject in
     all 4 variants and build a per-variant cohort overview -- number of
     subjects, stenosis-grade distribution, and peak velocity vs. aortic valve
     area. 7p_2Venc_Super has meta_low/mid/high.json instead of meta.json;
     meta_mid.json is used since hemodynamics/geometry are identical across
     resolutions (only acquisition spacing/n_cardiac_frames differ).
  3. Part B (~12.6 GB total): download VirtualSubject_n001/Data for 7p_2Venc,
     7p_2Venc_Breathing and 7p_2Venc_Super -- the full per-bin
     (7p_2Venc_Breathing, 12 bins) / per-resolution (7p_2Venc_Super,
     Low/Mid/High) folder structure -- plus GroundTruth/ for 7p_2Venc
     (~1.3 GB, 100 CFD reference frames), needed by other tutorials.
     For 13p_2Venc_ICOSA, VirtualSubject_n020/Data is downloaded instead --
     a severe-stenosis, high-turbulence case used by the TurbulenceEncoding
     tutorial.
  4. Part C: for one representative sub-folder per variant (the flat Data/ for
     7p_2Venc and 13p_2Venc_ICOSA, bin_00 for 7p_2Venc_Breathing, Mid for
     7p_2Venc_Super), load via dataHandler.read_4dflow_frames -- the same
     loader used by every other tutorial -- and verify the loaded
     geometry/vencs against the meta file.
  5. Plot a magnitude/velocity slice per variant to confirm the downloaded data
     loaded correctly.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  cohort_overview.png  -- per-variant stenosis-grade distribution & peak
                           velocity vs. aortic valve area
  subject_overview.png -- per-variant magnitude & velocity slice of the
                           downloaded subject data (VirtualSubject_n001, or
                           VirtualSubject_n020 for 13p_2Venc_ICOSA)

Downloaded MRI data is saved under Downloaded/ next to this script (~12.6 GB
total across all 4 variants; re-runs skip files that are already present).
"""

import sys
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from concurrent.futures import ThreadPoolExecutor

from webdav4.client import Client

REPO_ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(REPO_ROOT / 'Scripts'))

from dataHandler import read_4dflow_frames
from flowProcessing import extract_velocities

HERE         = Path(__file__).parent
DOWNLOAD_DIR = HERE / 'Downloaded'
RESULTS_DIR  = HERE / 'Results'
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Public RACLETTE dataset share -- read-only WebDAV, token as username
REMOTE_URL   = "https://libdrive.ethz.ch/public.php/webdav"
REMOTE_TOKEN = "YLRgP6R5mDz7fLg"

SUBJECT  = 'VirtualSubject_n001'
SUBJECT_TURBULENCE = 'VirtualSubject_n020'
SUBJECT_BREATHING = 'VirtualSubject_n004'
VARIANTS = ['7p_2Venc', '7p_2Venc_Breathing', '7p_2Venc_Super', '13p_2Venc_ICOSA']


def _subject_for(variant):
    """Subject downloaded/verified/plotted for this variant.

    13p_2Venc_ICOSA uses SUBJECT_TURBULENCE (a severe-stenosis, high-turbulence
    case) instead of SUBJECT, for the TurbulenceEncoding tutorial.
    """
    if variant == '13p_2Venc_ICOSA':
        return SUBJECT_TURBULENCE
    elif variant == '7p_2Venc_Breathing':
        return SUBJECT_BREATHING
    else:
        return SUBJECT

# Per-variant meta filename (cohort stats) and Data/ sub-path used for the
# load + verify + plot steps (Parts C/D).
VARIANT_CFG = {
    '7p_2Venc':           dict(meta='meta.json',     data_glob='7p_4DFlow_*.pv'),
    '7p_2Venc_Breathing': dict(meta='meta.json',     data_glob='bin_00/7p_4DFlow_*.pv'),
    '7p_2Venc_Super':     dict(meta='meta_mid.json', data_glob='Mid/7p_4DFlow_*.pv'),
    '13p_2Venc_ICOSA':    dict(meta='meta.json',     data_glob='13p_4DFlow_*.pv'),
}

# Subject sub-folders to download per variant. All variants get Data/; 7p_2Venc
# additionally gets GroundTruth/ (CFD reference frames, ~1.3 GB), needed by
# other tutorials.
VARIANT_SUBFOLDERS = {
    '7p_2Venc': ['Data', 'GroundTruth'],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _basename(item):
    return item['name'].rsplit('/', 1)[-1]


def _save_fig(fig, name):
    path = RESULTS_DIR / name
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"  Saved {path.name}")


def _list_files_recursive(remote_dir):
    files = []
    for item in client.ls(remote_dir, detail=True):
        if item['type'] == 'directory':
            files.extend(_list_files_recursive(f"{remote_dir}/{_basename(item)}"))
        else:
            files.append(item)
    return files


def _download_remote_dir(remote_dir, local_dir):
    prefix = remote_dir.lstrip('/') + '/'
    local_dir.mkdir(parents=True, exist_ok=True)

    remote_files = _list_files_recursive(remote_dir)
    total_mb = sum(item['content_length'] for item in remote_files) / 1024 ** 2

    def _download(item):
        rel = item['name'].split(prefix, 1)[-1]
        local_path = local_dir / rel
        local_path.parent.mkdir(parents=True, exist_ok=True)
        if local_path.exists() and local_path.stat().st_size == item['content_length']:
            return rel, False
        client.download_file('/' + item['name'], str(local_path))
        return rel, True

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(_download, remote_files))
    dt = time.time() - t0
    n_new = sum(1 for _, downloaded in results if downloaded)
    return total_mb, dt, n_new, len(results)


# ---------------------------------------------------------------------------
# Step 1 -- Connect and browse the remote catalog
# ---------------------------------------------------------------------------

print(f"Connecting to {REMOTE_URL} (RACLETTE, DOI 10.3929/ethz-c-000799752) …")
client = Client(REMOTE_URL, auth=(REMOTE_TOKEN, ""))

print("Remote dataset catalog:")
for v in VARIANTS:
    n_subjects = sum(1 for item in client.ls(f'/{v}', detail=True) if item['type'] == 'directory')
    print(f"  {v:<20} {n_subjects} subjects")


# ---------------------------------------------------------------------------
# Step 2 -- Part A: download meta files for every subject, all 4 variants
# ---------------------------------------------------------------------------

print("\nDownloading meta files for all subjects, all variants …")

cohort = {}
for variant in VARIANTS:
    metafile = VARIANT_CFG[variant]['meta']
    subjects = sorted(
        _basename(item) for item in client.ls(f'/{variant}', detail=True)
        if item['type'] == 'directory'
    )

    def _load_meta(subject):
        with client.open(f'/{variant}/{subject}/{metafile}') as f:
            return json.load(f)

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=8) as ex:
        metas = list(ex.map(_load_meta, subjects))

    grades  = [m['hemodynamics']['stenosis_grade'] for m in metas]
    peak_v  = np.array([m['hemodynamics']['peak_velocity_mps'] for m in metas])
    valve_a = np.array([m['geometry']['aortic_valve_area_cm2'] for m in metas])

    cohort[variant] = dict(subjects=subjects, metas=metas,
                            grades=grades, peak_v=peak_v, valve_a=valve_a)
    print(f"  {variant:<20} {len(subjects):3d} subjects ({metafile}, {time.time() - t0:.1f}s)")

for variant in VARIANTS:
    grade_counts = Counter(cohort[variant]['grades'])
    print(f"\n  {variant} stenosis grade distribution:")
    for g, n in grade_counts.items():
        print(f"    {g:<20} {n}")


# ---------------------------------------------------------------------------
# Step 3 -- Plot: cohort overview, one row per variant
# ---------------------------------------------------------------------------

GRADE_ORDER = ['Healthy', 'Sclerosis', 'Mild', 'Moderate', 'Severe_LowGradient',
               'Severe_HighGradient', 'Critical', 'Unclassified']
all_grades = {g for variant in VARIANTS for g in cohort[variant]['grades']}
present_grades = [g for g in GRADE_ORDER if g in all_grades] + \
                 [g for g in all_grades if g not in GRADE_ORDER]
colors = dict(zip(present_grades, plt.cm.viridis(np.linspace(0, 1, len(present_grades)))))

fig, axes = plt.subplots(len(VARIANTS), 2, figsize=(12, 4 * len(VARIANTS)))

for row, variant in enumerate(VARIANTS):
    c = cohort[variant]
    grade_counts = Counter(c['grades'])
    var_grades = [g for g in present_grades if g in grade_counts]

    ax0 = axes[row, 0]
    ax0.bar(var_grades, [grade_counts[g] for g in var_grades],
            color=[colors[g] for g in var_grades])
    ax0.set_ylabel('Number of subjects')
    ax0.set_title(f'{variant} -- stenosis grade distribution (n={len(c["subjects"])})')
    ax0.grid(axis='y', alpha=0.3)
    plt.setp(ax0.get_xticklabels(), rotation=30, ha='right', fontsize=9)

    ax1 = axes[row, 1]
    grades_arr = np.array(c['grades'])
    for g in var_grades:
        sel = grades_arr == g
        ax1.scatter(c['valve_a'][sel], c['peak_v'][sel], label=g, color=colors[g], alpha=0.8)
    ax1.set_xlabel('Aortic valve area (cm²)')
    ax1.set_ylabel('Peak velocity (m/s)')
    ax1.set_title(f'{variant} -- peak velocity vs. valve area')
    ax1.legend(fontsize=7)
    ax1.grid(alpha=0.3)

fig.suptitle('RACLETTE cohort overview -- all dataset variants', fontsize=14)
fig.tight_layout()
_save_fig(fig, 'cohort_overview.png')


# ---------------------------------------------------------------------------
# Step 4 -- Part B: download VirtualSubject_n001/Data (all variants) and
# GroundTruth (7p_2Venc only -- needed by later tutorials)
# ---------------------------------------------------------------------------

print(f"\nDownloading {SUBJECT} or {SUBJECT_TURBULENCE} data for all {len(VARIANTS)} variants …")

for variant in VARIANTS:
    subject = _subject_for(variant)
    for sub in VARIANT_SUBFOLDERS.get(variant, ['Data']):
        remote_dir = f'/{variant}/{subject}/{sub}'
        local_dir  = DOWNLOAD_DIR / variant / subject / sub

        total_mb, dt, n_new, n_files = _download_remote_dir(remote_dir, local_dir)
        print(f"  {f'{variant}/{sub}':<28} {n_files:3d} files, {total_mb:7.1f} MB  "
              f"done in {dt:5.1f}s ({total_mb / max(dt, 1e-6):5.1f} MB/s, {n_new} new)")


# ---------------------------------------------------------------------------
# Step 5 -- Part C: load downloaded data and verify against meta
# ---------------------------------------------------------------------------

print(f"\nLoading & verifying downloaded data against meta "
      f"({SUBJECT}, ICOSA: {SUBJECT_TURBULENCE}) …")

loaded = {}
for variant in VARIANTS:
    cfg       = VARIANT_CFG[variant]
    subject   = _subject_for(variant)
    local_dir = DOWNLOAD_DIR / variant / subject / 'Data'
    pattern   = str(local_dir / cfg['data_glob'])

    dims, spacing, mask, signal, params = read_4dflow_frames(pattern, max_workers=4)

    meta = cohort[variant]['metas'][cohort[variant]['subjects'].index(subject)]
    spacing_mm          = np.array(spacing) * 1000
    expected_spacing_mm = np.array(meta['acquisition']['spatial_resolution_mm'])
    expected_vencs      = np.array(meta['acquisition']['venc_mps'])

    print(f"\n  {variant} ({subject}, {cfg['data_glob']}):")
    print(f"    dims={dims}  spacing={spacing_mm.round(3).tolist()} mm")
    print(f"    meta spacing={expected_spacing_mm.tolist()} mm  -> match: "
          f"{np.allclose(spacing_mm, expected_spacing_mm, atol=1e-3)}")
    print(f"    vencs={params['vencs'].round(3).tolist()}")
    print(f"    meta vencs={expected_vencs.tolist()}  -> match: "
          f"{np.allclose(params['vencs'], expected_vencs)}")
    print(f"    n_cardiac_frames={signal.shape[-1]}  meta={meta['acquisition']['n_cardiac_frames']}")

    loaded[variant] = dict(dims=dims, mask=mask, signal=signal, params=params)


# ---------------------------------------------------------------------------
# Step 6 -- Plot: magnitude & velocity slice, one row per variant
# ---------------------------------------------------------------------------

fig, axes = plt.subplots(len(VARIANTS), 2, figsize=(9, 4.5 * len(VARIANTS)))

for row, variant in enumerate(VARIANTS):
    data    = loaded[variant]
    subject = _subject_for(variant)
    mask_b  = data['mask'].astype(bool)
    signal  = data['signal']
    params  = data['params']

    vel = extract_velocities(signal, params['kvs'])  # (*dims, n_enc-1, n_frames)
    vel_hi = vel[..., 1, :]                           # 1st encoding direction, high venc
    speed_in_mask = np.where(mask_b, np.abs(vel_hi), 0.0)
    _, _, _, f_v = np.unravel_index(np.argmax(speed_in_mask), speed_in_mask.shape)
    k_i = mask_b.shape[2] // 2
    venc_hi = float(params['vencs'][2])

    mag2d = np.abs(signal[:, :, k_i, 0, f_v])
    vel2d = vel_hi[:, :, k_i, f_v].copy()
    vel2d[~mask_b[:, :, k_i, f_v]] = np.nan

    ax0, ax1 = axes[row, 0], axes[row, 1]

    im0 = ax0.imshow(mag2d[::-1, ::-1], cmap='gray', origin='lower')
    ax0.set_title(f'{variant} ({subject}) -- magnitude (z={k_i}, frame {f_v})')
    ax0.axis('off')
    fig.colorbar(im0, ax=ax0, fraction=0.046)

    im1 = ax1.imshow(vel2d[::-1, ::-1], cmap='RdBu_r', origin='lower',
                      vmin=-venc_hi, vmax=venc_hi)
    ax1.set_title(f'{variant} ({subject}) -- velocity (m/s, enc. dir. 1)')
    ax1.axis('off')
    fig.colorbar(im1, ax=ax1, fraction=0.046)

fig.suptitle('Downloaded subjects -- loaded via read_4dflow_frames', fontsize=12)
fig.tight_layout()
_save_fig(fig, 'subject_overview.png')

print(f"\nAll done. Downloaded data in {DOWNLOAD_DIR}/, results saved to {RESULTS_DIR}/")
