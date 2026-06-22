"""
Automatic Aortic Segmentation Tutorial
========================================
Demonstrates fully automatic, time-resolved segmentation of the thoracic
aorta in 4D-flow MRI with the pre-trained nnU-Net checkpoints from the
4dflowmri-segmentation repository
(git@gitlab.ethz.ch:ibt-cmr/publications/4dflowmri-segmentation.git, vendored
in ./4dflowmri-segmentation/), applied to the downloaded 7p_2Venc dataset
(Tutorials/DataDownload/Downloaded/7p_2Venc/VirtualSubject_n001/Data/).

Background
----------
4dflowmri-segmentation provides nnU-Net v2 checkpoints trained to segment the
thoracic aorta from a single 4D-flow magnitude frame. This tutorial uses the
updated, recommended checkpoint "Dataset742_4DFLOW_V2" (3d_fullres, fold
"all"), retrained on a larger cohort than the original publication model
("Dataset502_Sfull_synthetic_Aorta").

The network expects a single 3D magnitude volume per cardiac frame,
preprocessed exactly as during training (4dflowmri-segmentation/tutorial/_utils.py):
  1. Linearly upsample by `MULT_FACTOR` (2.0 here, recommended for the
     ~2 mm isotropic resolution of this dataset).
  2. Centrally crop/pad to `TARGET_SHAPE` = (240, 144, 96), the resolution
     Dataset742_4DFLOW_V2 was trained at.
  3. Min-max normalize to [0, 1].
  4. Reorient with `.T[:, :, ::-1]` (the orientation the checkpoint expects).

Predictions are transformed back to the original (115, 100, 21) grid by
reversing each of these steps (`undo_nnunet_orientation`,
`central_crop_and_pad`, `interpolate_3d_grid(..., 1 / MULT_FACTOR)`), then
thresholded at 0.1 to binarize.

The 7p_2Venc data already contains a ground-truth aortic segmentation --
the `mask` point-data field of each `7p_4DFlow_*.pv` frame, on the same
spatial grid as the magnitude images. This tutorial compares the recombined
nnU-Net prediction to that mask, frame by frame.

Pipeline
--------
  1. Load the 25-frame MRI data (Scripts/dataHandler.read_4dflow_frames),
     extract the magnitude images (v_enc_state=0) and the ground-truth mask.
  2. Preprocess every frame and export it to nnU-Net imagesTs/labelsTs NIfTI
     format (a temporary directory, removed again at the end).
  3. Run nnU-Net v2 inference (Dataset742_4DFLOW_V2, 3d_fullres, fold "all",
     checkpoint_final.pth) via the nnUNetPredictor Python API -- on the GPU
     if one is available.
  4. Recombine each frame's prediction back onto the original grid.
  5. Compute per-frame Dice and IoU against the ground-truth mask.

Note: nnU-Net's predictor spawns worker processes for preprocessing/export,
which requires the standard `if __name__ == '__main__':` guard around the
pipeline below -- the one structural difference from the other tutorials in
this repo.

Outputs (written to Results/ next to this script)
--------------------------------------------------
  segmentation_overlay.png – magnitude images at several axial slices of the
                              peak-volume frame, with the ground-truth (green)
                              and predicted (red) aorta contours overlaid.
  segmentation_metrics.png – per-frame Dice/IoU and the relative GT/predicted
                              aortic volume change over the cardiac cycle
                              (each curve normalized to its own minimum).
  segmentation_overlay.gif – animated version of the overlay, across all
                              cardiac frames.
"""

import sys
import time
import tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
from tqdm import tqdm

import torch
import nibabel as nib

REPO_ROOT = Path(__file__).parents[3]
sys.path.insert(0, str(REPO_ROOT / 'Scripts'))

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / '4dflowmri-segmentation' / 'tutorial'))

from dataHandler import read_4dflow_frames
from _utils import (
    create_nifti, interpolate_3d_grid, central_crop_and_pad,
    normalize_between, load_nifti, undo_nnunet_orientation,
)
from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor

DATA_DIR    = REPO_ROOT / 'Tutorials' / 'DataDownload' / 'Downloaded' / '7p_2Venc' / 'VirtualSubject_n001' / 'Data'
RESULTS_DIR = HERE / 'Results'
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

MODEL_DIR = (HERE / '4dflowmri-segmentation' / 'models' / 'nnUNet_results'
             / 'Dataset742_4DFLOW_V2' / 'nnUNetTrainer__nnUNetPlans__3d_fullres')

V_ENC_STATE  = 0              # reference (non-velocity-encoded) channel
MULT_FACTOR  = 2.0            # upsampling factor before crop/pad
TARGET_SHAPE = (240, 144, 96)  # Dataset742_4DFLOW_V2 training resolution
CASE_PREFIX  = 'VirtualSubject_n001'


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _save_fig(fig, name):
    path = RESULTS_DIR / name
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"  Saved {path.name}")


def _dice(a, b):
    a, b = a.astype(bool), b.astype(bool)
    denom = a.sum() + b.sum()
    return float(2 * np.logical_and(a, b).sum() / denom) if denom > 0 else 1.0


def _iou(a, b):
    a, b = a.astype(bool), b.astype(bool)
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union > 0 else 1.0


def _oriented(img2d):
    return img2d[::-1, ::-1]   # match the PhaseUnwrapping tutorial's orientation convention


def main():
    # -----------------------------------------------------------------------
    # Step 1 -- Load MRI data and the ground-truth segmentation
    # -----------------------------------------------------------------------

    print("Loading 7p_2Venc VirtualSubject_n001 MRI frames …")
    dims, spacing, mask, signal, params = read_4dflow_frames(
        str(DATA_DIR / '7p_4DFlow_*.pv'), max_workers=4)

    n_frames   = signal.shape[-1]
    magn_4d    = np.abs(signal[..., V_ENC_STATE, :]).astype(np.float32)  # (*dims, n_frames)
    mask_gt_4d = mask > 0.5                                              # (*dims, n_frames)

    print(f"  dims={dims}  spacing={np.round(np.array(spacing) * 1000, 3)} mm  n_frames={n_frames}")
    print(f"  magnitude range: [{magn_4d.min():.3f}, {magn_4d.max():.3f}]")
    print(f"  ground-truth mask voxel counts per frame: "
          f"min={mask_gt_4d.sum(axis=(0, 1, 2)).min()}, "
          f"max={mask_gt_4d.sum(axis=(0, 1, 2)).max()}")

    with tempfile.TemporaryDirectory(prefix='nnunet_io_') as tmp:
        tmp = Path(tmp)
        images_ts = tmp / 'imagesTs'
        labels_ts = tmp / 'labelsTs'
        pred_dir  = tmp / 'predictions'
        images_ts.mkdir(parents=True)
        labels_ts.mkdir(parents=True)

        # ---------------------------------------------------------------
        # Step 2 -- Preprocess every frame and export to nnU-Net format
        # ---------------------------------------------------------------

        print(f"\nPreprocessing {n_frames} frames for nnU-Net "
              f"(x{MULT_FACTOR} upsample -> crop/pad to {TARGET_SHAPE} -> "
              f"normalize -> reorient) …")

        case_ids = []
        for frame in tqdm(range(n_frames), desc="Exporting"):
            magn_up   = interpolate_3d_grid(magn_4d[..., frame], MULT_FACTOR, method='linear')
            magnitude = central_crop_and_pad(magn_up, TARGET_SHAPE)
            magn_norm = normalize_between(magnitude)
            magn_nnunet = magn_norm.T[:, :, ::-1]

            case_id = f"{CASE_PREFIX}_{int(MULT_FACTOR * 10)}_{frame:02d}"
            case_ids.append(case_id)

            nib.save(create_nifti(magn_nnunet.astype(np.float32)), images_ts / f"{case_id}_0000.nii.gz")
            nib.save(create_nifti(np.zeros(magn_nnunet.shape, dtype=np.int8)), labels_ts / f"{case_id}.nii.gz")

        # ---------------------------------------------------------------
        # Step 3 -- Run nnU-Net v2 inference (Dataset742_4DFLOW_V2)
        # ---------------------------------------------------------------

        device = torch.device('cuda') if torch.cuda.is_available() else torch.device('cpu')
        print(f"\nRunning nnU-Net v2 inference "
              f"(Dataset742_4DFLOW_V2, 3d_fullres, fold 'all') on {device} …")

        predictor = nnUNetPredictor(
            tile_step_size=0.5, use_gaussian=True, use_mirroring=True,
            perform_everything_on_device=True, device=device,
            verbose=False, verbose_preprocessing=False, allow_tqdm=True,
        )
        predictor.initialize_from_trained_model_folder(
            str(MODEL_DIR), use_folds=('all',), checkpoint_name='checkpoint_final.pth')

        t0 = time.time()
        predictor.predict_from_files(
            str(images_ts), str(pred_dir),
            save_probabilities=False, overwrite=True,
            num_processes_preprocessing=2, num_processes_segmentation_export=2,
        )
        dt = time.time() - t0
        print(f"  Inference done: {n_frames} frames in {dt:.1f}s "
              f"({dt / n_frames:.1f}s/frame on average)")

        # ---------------------------------------------------------------
        # Step 4 -- Recombine predictions onto the original grid
        # ---------------------------------------------------------------

        print("\nRecombining predictions onto the original (115, 100, 21) grid …")
        mask_pred_4d = np.zeros_like(magn_4d, dtype=np.float32)
        for frame, case_id in enumerate(tqdm(case_ids, desc="Recombining")):
            pred = load_nifti(pred_dir / f"{case_id}.nii.gz")
            pred_target = undo_nnunet_orientation(pred)
            pred_target = central_crop_and_pad(pred_target, TARGET_SHAPE)

            original_frame = magn_4d[..., frame]
            up      = interpolate_3d_grid(original_frame, MULT_FACTOR, method='linear')
            pred_up = central_crop_and_pad(pred_target, up.shape)
            pred_down = interpolate_3d_grid(pred_up, 1 / MULT_FACTOR, method='linear')
            pred_back = central_crop_and_pad(pred_down, original_frame.shape)

            mask_pred_4d[..., frame] = (pred_back > 0.1).astype(np.float32)

    mask_pred_b = mask_pred_4d > 0.5

    # -----------------------------------------------------------------------
    # Step 5 -- Compare to the ground-truth mask
    # -----------------------------------------------------------------------

    print("\nComparing automatic segmentation to the ground-truth mask …")
    dice = np.array([_dice(mask_gt_4d[..., f], mask_pred_b[..., f]) for f in range(n_frames)])
    iou  = np.array([_iou(mask_gt_4d[..., f], mask_pred_b[..., f]) for f in range(n_frames)])
    n_gt   = mask_gt_4d.sum(axis=(0, 1, 2))
    n_pred = mask_pred_b.sum(axis=(0, 1, 2))

    header = f"  {'Frame':>5} {'GT voxels':>10} {'Pred voxels':>11} {'Dice':>8} {'IoU':>8}"
    print("\n" + "=" * len(header))
    print("  Automatic Aortic Segmentation -- Summary (nnU-Net Dataset742_4DFLOW_V2)")
    print("=" * len(header))
    print(header)
    print(f"  {'-' * (len(header) - 2)}")
    for f in range(n_frames):
        print(f"  {f:>5d} {int(n_gt[f]):>10d} {int(n_pred[f]):>11d} {dice[f]:>8.4f} {iou[f]:>8.4f}")
    print(f"  {'-' * (len(header) - 2)}")
    print(f"  {'mean':>5} {n_gt.mean():>10.1f} {n_pred.mean():>11.1f} {dice.mean():>8.4f} {iou.mean():>8.4f}")
    print(f"  {'std':>5} {n_gt.std():>10.1f} {n_pred.std():>11.1f} {dice.std():>8.4f} {iou.std():>8.4f}")

    print("\nNotes:")
    print("  • Ground truth = the 'mask' point-data field already stored in the")
    print("    .pv files (defined at MRI resolution, independent of nnU-Net).")
    print("  • Dataset742_4DFLOW_V2 was trained on a larger, heterogeneous cohort")
    print("    (in-vivo + synthetic). Some Dice loss relative to this synthetic")
    print("    dataset's own ground truth is therefore expected -- the comparison")
    print("    quantifies how well a generic, pre-trained model transfers here.")
    print("  • Preprocessing (upsample, central crop/pad, min-max normalize, ")
    print("    .T[:, :, ::-1] reorientation) and its inverse are from")
    print("    4dflowmri-segmentation/tutorial/_utils.py.")

    # -----------------------------------------------------------------------
    # Step 6 -- Plots
    # -----------------------------------------------------------------------

    print()

    # -- spatial overlay at the peak-volume frame ---------------------------
    frame_peak = int(np.argmax(n_gt))
    zs = np.where(mask_gt_4d[..., frame_peak].sum(axis=(0, 1)) > 0)[0]
    z_indices = np.unique(np.linspace(zs.min(), zs.max(), 5).astype(int))[1:]

    fig, axes = plt.subplots(1, len(z_indices), figsize=(3.0 * len(z_indices), 3.5), facecolor='black')
    fig.suptitle(f"Aorta Segmentation Overlay -- frame {frame_peak} "
                  f"(green = ground truth, red = nnU-Net prediction)", color='white', fontsize=11)
    for ax, z in zip(axes, z_indices):
        ax.set_facecolor('black')
        ax.imshow(_oriented(magn_4d[:, :, z, frame_peak]), cmap='gray', origin='lower', aspect='equal')
        ax.contour(_oriented(mask_gt_4d[:, :, z, frame_peak]), levels=[0.5], colors='lime', linewidths=1.5)
        ax.contour(_oriented(mask_pred_b[:, :, z, frame_peak]), levels=[0.5], colors='red', linewidths=1.5)
        ax.set_title(f"z={z}", color='white', fontsize=9)
        ax.axis('off')
    fig.tight_layout()
    _save_fig(fig, 'segmentation_overlay.png')

    # -- Dice/IoU and voxel counts over the cardiac cycle --------------------
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))

    axes[0].plot(dice, marker='o', markersize=3, label='Dice')
    axes[0].plot(iou, marker='o', markersize=3, label='IoU')
    axes[0].axvline(frame_peak, color='r', linestyle='--', alpha=0.5, label=f'peak-volume frame ({frame_peak})')
    axes[0].set_xlabel('Cardiac frame')
    axes[0].set_ylabel('Score')
    axes[0].set_ylim(0, 1)
    axes[0].set_title('Segmentation Overlap vs Ground Truth')
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.3)

    axes[1].plot(n_gt / n_gt.min(), marker='o', markersize=3, label='ground truth')
    axes[1].plot(n_pred / n_pred.min(), marker='o', markersize=3, label='nnU-Net prediction')
    axes[1].set_xlabel('Cardiac frame')
    axes[1].set_ylabel('Relative volume (normalized to minimum)')
    axes[1].set_title('Relative Aortic Volume Change over the Cardiac Cycle')
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.3)

    fig.suptitle('Automatic Aortic Segmentation -- nnU-Net Dataset742_4DFLOW_V2', fontsize=11)
    fig.tight_layout()
    _save_fig(fig, 'segmentation_metrics.png')

    # -- animated overlay across all cardiac frames --------------------------
    gif_path = RESULTS_DIR / 'segmentation_overlay.gif'
    frames_rgb = []
    for f in range(n_frames):
        fig, axes = plt.subplots(1, len(z_indices), figsize=(3.0 * len(z_indices), 3.5), facecolor='black')
        fig.subplots_adjust(left=0, right=1, top=0.88, bottom=0)
        fig.suptitle(f"Frame {f:02d}  (green = ground truth, red = prediction)", color='white', fontsize=11)
        for ax, z in zip(axes, z_indices):
            ax.set_facecolor('black')
            ax.imshow(_oriented(magn_4d[:, :, z, f]), cmap='gray', origin='lower', aspect='equal')
            ax.contour(_oriented(mask_gt_4d[:, :, z, f]), levels=[0.5], colors='lime', linewidths=1.5)
            ax.contour(_oriented(mask_pred_b[:, :, z, f]), levels=[0.5], colors='red', linewidths=1.5)
            ax.axis('off')
        fig.canvas.draw()
        frame_rgba = np.asarray(fig.canvas.buffer_rgba())
        frames_rgb.append(frame_rgba[..., :3].copy())
        plt.close(fig)

    import imageio
    imageio.mimsave(gif_path, frames_rgb, duration=0.15, loop=0)
    print(f"  Saved {gif_path.name}")

    print(f"\nAll done. Results saved to {RESULTS_DIR}/")


if __name__ == '__main__':
    main()
