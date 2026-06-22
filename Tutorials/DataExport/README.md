# Data Export

This tutorial group demonstrates how to export 4D-flow MRI data to seven different formats.
All methods operate on the same dataset (7p\_2Venc, VirtualSubject\_n001) and load data via the
shared `Scripts/dataHandler.py` helpers. No external repositories are required beyond the
standard scientific Python stack (`numpy`, `h5py`, `nibabel`, `pydicom`, `pynrrd`, `pyvista`).

---

## PV (Native RACLETTE Format)

**Script:** `pv/tutorial_pv_export.py`

RACLETTE's `.pv` format is a zstd-compressed binary `pyvista` container. `save_4dflow_pv()` and
`save_fields_pv()` are the inverses of the readers `read_4dflow_frames()` and
`read_fields_pv()`. The typical use case is to load data, apply processing (masking, cropping,
denoising), and persist the result back to disk so that downstream RACLETTE tools can read it
unchanged. No coordinate-system conversion is involved; data round-trips bit-for-bit.

The tutorial exports the full 25-frame MRI dataset, the coil sensitivity maps, and the
middle CFD ground-truth frame, then reloads each to verify byte-for-byte identity.

**Output:** `pv/Results/file_sizes.png`: original vs round-trip file sizes per dataset.

![PV file sizes](pv/Results/file_sizes.png)

---

## HDF5

**Script:** `H5/tutorial_h5_export.py`

HDF5 (via `h5py`) stores multi-dimensional arrays with optional chunking and compression.
Four compression levels are compared:

| Option | Description |
|--------|-------------|
| `none` | Uncompressed, fastest I/O, largest files |
| `gzip1` | Fast compression |
| `gzip4` | Balanced (recommended default) |
| `gzip9` | Maximum compression |

Float32 storage is lossless. The tutorial focuses on file size and compression ratios rather
than reconstruction quality. MRI data, CFD ground truth, and coil sensitivity maps are each
exported and reloaded to confirm zero round-trip error.

**Output:** `H5/Results/file_sizes.png`: file sizes vs compression level for all three datasets.

![H5 file sizes](H5/Results/file_sizes.png)

---

## NIfTI

**Script:** `NIFTI/tutorial_nifti_export.py`

NIfTI (via `nibabel`) is the standard format for neuroimaging tools (FSL, ITK-SNAP, 3D Slicer).
RACLETTE stores spatial coordinates in RAF (Right-Anterior-Foot / GyroTools LPS), while NIfTI
tools expect RAS. The conversion negates the first two axes:

```
xyz_to_ras = diag([-1, -1, 1, 1]) @ xyz_to_raf
```

Encoding directions are rotated to RAS to remain consistent with the NIfTI world space.
Each quantity (mask, magnitude per encoding, phase per encoding, velocity per direction) is
exported as a separate 4D NIfTI (`*dims*, n_frames`). Two storage variants are compared:
uncompressed `.nii` and compressed `.nii.gz`.

**Output:** `NIFTI/Results/file_sizes.png`: raw vs gzip file sizes per exported quantity.

![NIfTI file sizes](NIFTI/Results/file_sizes.png)

---

## NRRD

**Script:** `NRRD/tutorial_nrrd_export.py`

NRRD (via `pynrrd`) is the native format of 3D Slicer's Sequences / MultiVolume reader.
RACLETTE's RAF frame is identical to NRRD's LPS convention, so no axis sign-flip is needed
(unlike NIfTI). The `ijk_to_lps` affine maps directly onto NRRD's `space directions` and
`space origin` header fields. Each quantity is stored as a 4D array with three spatial "domain"
axes and one "list" axis for cardiac frames. Raw (uncompressed) and gzip encodings are compared.

**Output:** `NRRD/Results/file_sizes.png`: raw vs gzip file sizes per exported quantity.

![NRRD file sizes](NRRD/Results/file_sizes.png)

---

## DICOM

**Script:** `DICOM/tutorial_dicom_export.py`

DICOM export (via `pydicom`) follows the Enhanced MR convention: one 3D volume per
`(quantity, cardiac phase)`, each forming its own Series sharing a common Study and
FrameOfReferenceUID. Per-phase metadata (`TemporalPositionIdentifier`, `TriggerTime`) allows
both series-grouping and instance-tag based readers to reassemble the cine.

RAF and DICOM LPS are identical, so no axis sign-flip is required. `ImageOrientationPatient`,
`ImagePositionPatient`, `PixelSpacing`, and `SliceThickness` are derived directly from
`ijk_to_lps = xyz_to_raf @ ijk_to_xyz`. Scalar values (kvs, vencs) are stored unchanged.

Each `.dcm` file has `NumberOfFrames = nz` and `DimensionOrganizationType = '3D'`, making it
openable as a standard 3D volume in virtually any DICOM viewer.

**Output:** `DICOM/Results/file_sizes.png`: series file sizes per exported quantity.

![DICOM file sizes](DICOM/Results/file_sizes.png)

---

## VTK / VTI

**Script:** `vtk/tutorial_vtk_export.py`

VTK export (via `pyvista`) produces files readable directly by ParaView and other VTK-based
tools. Two writer options are compared:

| Format | Description |
|--------|-------------|
| `.vtk` | Legacy binary, compact, stores geometry as float32 (small precision loss in metadata) |
| `.vti` | XML ImageData, exact float64 geometry, zlib-compressed with base64 overhead (~33% larger for dense data) |

Point/field data round-trips bit-for-bit in both cases. `.vti` only outperforms `.vtk` in size
when data compresses well enough to offset the base64 overhead (e.g. sparse CFD regions with
large zero-filled extents).

**Output:** `vtk/Results/file_sizes.png`: `.vtk` vs `.vti` vs original `.pv` sizes per dataset.

![VTK file sizes](vtk/Results/file_sizes.png)

---

## Uint16 Compression

**Script:** `Uint16Compression/tutorial_uint16_compression.py`

Float32 data can be linearly quantised to uint16 to reduce storage by 2× while preserving
most diagnostic information. Two MRI compression strategies are compared:

| Strategy | Fields quantised |
|----------|-----------------|
| mag/phase | `\|signal\|` and `angle(signal)` independently |
| real/imag | real and imaginary parts independently |

CFD ground-truth and coil sensitivity maps are quantised field-by-field via
`compress_fields_pv`. The tutorial evaluates quantisation SNR and RMSE for each
strategy and plots both histograms of the quantisation error and spatial SNR maps.

**Outputs:**

`Uint16Compression/Results/mri_comparison_snr.png`: quantisation SNR across encodings and
frames for both MRI strategies, providing a direct quality comparison.

![MRI SNR comparison](Uint16Compression/Results/mri_comparison_snr.png)

`Uint16Compression/Results/mri_spatial_magphase.png`: spatial SNR maps for the mag/phase
strategy at a representative slice and cardiac frame.

![MRI spatial mag/phase](Uint16Compression/Results/mri_spatial_magphase.png)

`Uint16Compression/Results/file_sizes.png`: file sizes before and after quantisation for
all three datasets.

![Uint16 file sizes](Uint16Compression/Results/file_sizes.png)
