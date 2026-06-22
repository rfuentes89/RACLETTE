# Aortic Segmentation

Automatic delineation of the thoracic aorta from 4D-flow MRI is a prerequisite for
region-of-interest analyses, flow quantification, and visualisation. This tutorial demonstrates
fully automatic, time-resolved aortic segmentation using pre-trained nnU-Net v2 checkpoints,
applied to the downloaded 7p\_2Venc dataset (VirtualSubject\_n001).

## Repository Dependencies

| Repository | Purpose |
|-----------|---------|
| `4dflowmri-segmentation/`, `git@gitlab.ethz.ch:ibt-cmr/publications/4dflowmri-segmentation.git` | nnU-Net checkpoints and preprocessing utilities; clone next to `tutorial_segmentation.py` |

> Wolkerstorfer J et al. *Automatic aortic segmentation in 4D flow MRI.* JCMR 2026.

---

## Tutorial: Automatic Aortic Segmentation with nnU-Net

**Script:** `tutorial_segmentation.py`

**Background:**
The `4dflowmri-segmentation` repository provides nnU-Net v2 checkpoints trained to segment the
thoracic aorta from a single 3D magnitude frame. This tutorial uses the recommended updated
checkpoint `Dataset742_4DFLOW_V2` (3d\_fullres, fold `all`), retrained on a larger cohort than
the original publication model (`Dataset502_Sfull_synthetic_Aorta`).

**Pipeline:**
1. Load the 25-frame MRI data via `read_4dflow_frames`; extract per-frame magnitude images
   (encoding state 0) and the ground-truth aortic mask.
2. Preprocess each frame for nnU-Net inference
   (from `4dflowmri-segmentation/tutorial/_utils.py`):
   - Linear upsampling by `MULT_FACTOR = 2.0` (recommended for ~2 mm isotropic resolution).
   - Central crop/pad to `TARGET_SHAPE = (240, 144, 96)`.
   - Min-max normalisation to `[0, 1]`.
   - Reorientation with `.T[:, :, ::-1]` to match the checkpoint's expected orientation.
3. Export preprocessed volumes as temporary NIfTI files in nnU-Net `imagesTs/labelsTs` layout.
4. Run nnU-Net v2 inference via the `nnUNetPredictor` Python API
   (GPU-accelerated if available).
5. Invert the preprocessing chain to map each prediction back to the original
   `(115, 100, 21)` grid.
6. Threshold at 0.1 to binarise, then compute per-frame Dice and IoU against the ground-truth
   mask.

Note: nnU-Net's predictor spawns worker processes for preprocessing, requiring the standard
`if __name__ == '__main__':` guard around the pipeline.

**Outputs:**

`Results/segmentation_overlay.png`: magnitude images at several axial slices of the
peak-volume frame, with ground-truth (green) and predicted (red) aorta contours overlaid.

![Segmentation overlay](Results/segmentation_overlay.png)

`Results/segmentation_metrics.png`: per-frame Dice and IoU scores over the cardiac cycle,
plus relative GT/predicted aortic volume change (each normalised to its own minimum),
illustrating temporal consistency of the segmentation.

![Segmentation metrics](Results/segmentation_metrics.png)
