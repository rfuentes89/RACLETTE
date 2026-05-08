# RACLETTE Dataset

We introduce RACLETTE (Realistic Synthetic Aortic 4D/5D Flow MRI with Computational Enhancement for Training and Testing Algorithms), a collection of CFD-enhanced synthetic 4D and 5D Flow MRI datasets designed for benchmarking image reconstruction, segmentation, and hemodynamic quantification algorithms. Additional information and tutorials are available at [https://gitlab.ethz.ch/ibt-cmr/publications/raclette](https://gitlab.ethz.ch/ibt-cmr/publications/raclette).

---

## Repository Structure

```
.
├── 7p_2Venc/                   # 4D Flow, 7-point encoding, 2 Vencs, Cartesian encoding scheme (139 subjects)
├── 7p_2Venc_Breathing/         # 5D Flow variant with respiratory motion bins (25 subjects)
├── 7p_2Venc_Super/             # 4D Flow variant with multiple spatial/temporal resolution levels (25 subjects)
└── 13p_2Venc_ICOSA/            # 4D Flow, 13-point encoding, 2 Vencs, icosahedral encoding scheme (25 subjects)
```

Each subject folder follows the same internal layout:

```
<variant>/<subject>/
├── meta.json               # Detailed subject hemodynamic and geometric metadata
│                           # (7p_2Venc_Super has meta_low.json, meta_mid.json, meta_high.json)
├── Data/                   # 4D Flow MRI frames (.pv) and coil sensitivity maps (.pv)
├── GroundTruth/            # High-resolution CFD ground-truth frames (.pv)
└── Visualization/          # Preview GIF animations
```

---

## Dataset Variants

### 7p_2Venc (139 subjects)

4D Flow MRI with 7-point encoding (1 flow-compensated reference + 6 velocity encodings along 3 Cartesian directions with 2 Vencs each).

- **Encoding directions**: X, Y, Z (Cartesian)
- **Venc values**: 1.0 m/s and Venc > Umax (max. flow velocity) per direction
- **Cardiac frames**: 25
- **Temporal resolution**: 40 ms
- **Spatial resolution**: case dependent (2x2x2mm to 2.5x2.5x2.5mm)

```
Data/
├── sensitivity.pv              # Coil sensitivity map
└── 7p_4DFlow_<frame>.pv        # One file per cardiac frame (25 total)
```

---

### 7p_2Venc_Breathing (25 subjects)

5D Flow MRI variant with simulated respiratory motion. Data is split into breathing bins, each representing a phase of the respiratory cycle.

- **Encoding directions**: X, Y, Z (Cartesian)
- **Venc values**: 1.0 m/s and Venc > Umax (max. flow velocity) per direction
- **Breathing bins**: 12
- **Cardiac frames per bin**: 25
- **Temporal resolution**: 40 ms
- **Spatial resolution**: case dependent (2x2x2mm to 2.5x2.5x2.5mm)

```
Data/
├── bin_00/
│   ├── breathing_motion.pv         # Breathing motion for this bin
│   └── 7p_4DFlow_<frame>.pv        # One file per cardiac frame (25 total)
├── bin_01/
│   └── ...
├── bin_11/
│   └── ...
└── sensitivity.pv              # Coil sensitivity map
```

---

### 7p_2Venc_Super (25 subjects)

4D Flow MRI variant with 7-point encoding (1 flow-compensated reference + 6 velocity encodings along 3 Cartesian directions with 2 Vencs each) at three spatial and temporal resolution levels: low, mid, and high. 

- **Encoding directions**: X, Y, Z (Cartesian)
- **Venc values**: 1.0 m/s and Venc > Umax (max. flow velocity) per direction
- **Cardiac frames**: 12 (low), 24 (mid), 48 (high)
- **Temporal resolution**: 80ms (low), 40ms (mid), 20ms (high)
- **Spatial resolution**: case dependent (1x1x1mm to 5x5x5mm)

```
Data/
├── low/
│   ├── sensitivity.pv              # Coil sensitivity map (low resolution)
│   └── 7p_4DFlow_<frame>.pv        # One file per cardiac frame (12 total)
├── mid/
│   ├── sensitivity.pv              # Coil sensitivity map (mid resolution)
│   └── 7p_4DFlow_<frame>.pv        # One file per cardiac frame (24 total)
└── high/
    ├── sensitivity.pv              # Coil sensitivity map (high resolution)
    └── 7p_4DFlow_<frame>.pv        # One file per cardiac frame (48 total)
```

---

### 13p_2Venc_ICOSA (25 subjects)

4D Flow MRI variant with 13-point icosahedral encoding (1 flow-compensated reference + 12 velocity encodings along 6 icosahedral directions with 2 Vencs each).

- **Encoding directions**: 6 icosahedral directions
- **Venc values**: 1.0 m/s and Venc > Umax (max. flow velocity) per direction
- **Cardiac frames**: 25
- **Temporal resolution**: 40 ms
- **Spatial resolution**: case dependent (2x2x2mm to 2.5x2.5x2.5mm)

```
Data/
├── sensitivity.pv                  # Coil sensitivity map
└── 13p_4DFlow_<frame>.pv           # One file per cardiac frame (25 total)
```

---

## File Formats

### 4D Flow MRI Frames (`*4DFlow*.pv`)

Each file represents a single cardiac frame of the complex-valued 4D Flow MRI signal, containing all encoding directions.

**Point Data**

| Field | Type | Description |
|-------|------|-------------|
| `real` | float32 `[N_voxels, N_encodings]` | Real part of the complex signal for each encoding direction |
| `imag` | float32 `[N_voxels, N_encodings]` | Imaginary part of the complex signal for each encoding direction |
| `mask` | uint8 `[N_voxels]` | Binary mask; 1 inside the vessel lumen, 0 outside |

`N_encodings` is 7 for 7-point datasets and 13 for the ICOSA dataset. Encoding index 0 is always the non-encoded reference (k_v = 0); the remaining indices are velocity encoded segments.

**Field Data**

| Field | Shape | Description |
|-------|-------|-------------|
| `vencs` | `[N_encodings]` | Velocity encoding value for each encoding direction (m/s); 0 for the reference |
| `kvs` | `[N_encodings]` | Corresponding k-values (rad/m); `kv = π / venc`; 0 for the reference |
| `enc_dirs` | `[N_encodings, 3]` | Unit encoding direction vectors in XYZ physical space; reference is [0,0,0] |
| `ms_parameters` | `[5]` | MRI signal model parameters: flip angle (°), M0 (-), T1 (ms), TR (ms), multiplicative scaling factor |
| `dtime` | scalar | Temporal position of this frame within the cardiac cycle (s) |
| `xyz_to_raf` | `[4, 4]` | Affine transform matrix (rotation only) from physical coordinates (m) to Anterior-Posterior (AP), Right-Left (RL) and Feet-Head (FH) coordinates (m) |
| `xyz_to_mps` | `[4, 4]` | Affine transform matrix (rotation only) from physical coordinates (m) to the MPS coordinates (m) |
| `ijk_to_xyz` | `[4, 4]` | Affine transform from image coordinates (m) to physical coordinates (m) |
| `xyz_to_ijk` | `[4, 4]` | Inverse affine transform from physical coordinates (m) to image coordinates (m) |

Note: The coordinates are based on recommendations from [Gyrotools](https://docs.gyrotools.com/mrecon/latest/src/geo/geometry_transformations.html). By design in this data, `ijk` is not in pixel but in m and the `MPS` system is not centered on the image volume but rather at the image corner.

---

### Coil Sensitivity Maps (`sensitivity.pv`)

One file per acquisition configuration, providing the complex coil sensitivity profile used during synthetic signal generation.

**Point Data**

| Field | Type | Description |
|-------|------|-------------|
| `real` | float32 `[N_voxels, 8]` | Real part of the 8 compressed coil sensitivity |
| `imag` | float32 `[N_voxels, 8]` | Imaginary part of the 8 compressed coil sensitivity |

**Field Data**: coordinate transformation matrices only (`xyz_to_raf`, `xyz_to_mps`, `ijk_to_xyz`, `xyz_to_ijk`).

---

### Breathing Motion Fields (`breathing_motion.pv`)

One file per breathing bin (7p_2Venc_Breathing only), storing voxel-wise displacement fields between the end-expiration reference state and the corresponding breathing state.

**Point Data**

| Field | Type | Description |
|-------|------|-------------|
| `end_expiration_to_breathing_state_mm` | float32 `[N_voxels, 3]` | Displacement from end-expiration to this breathing state (mm), in physical coordinates |
| `breathing_state_to_end_expiration_mm` | float32 `[N_voxels, 3]` | Inverse displacement from this breathing state to end-expiration (mm), in physical coordinates |
| `end_expiration_to_breathing_state_ijk` | float32 `[N_voxels, 3]` | Same forward displacement in image coordinates (voxels) |
| `breathing_state_to_end_expiration_ijk` | float32 `[N_voxels, 3]` | Inverse displacement in image coordinates (voxels) |

**Field Data**: coordinate transformation matrices only (`xyz_to_raf`, `xyz_to_mps`, `ijk_to_xyz`, `xyz_to_ijk`).

---

### Ground-Truth CFD Frames (`GroundTruth/*.pv`)

High-resolution Computational Fluid Dynamics (CFD) frames at approximately 4x finer spatial resolution than the corresponding MRI data (~0.5 mm isotropic). Each file represents one CFD time step (96–100 frames per subject).

**Point Data**

| Field | Type | Description |
|-------|------|-------------|
| `U` | float32 `[N_voxels, 3]` | Velocity vector field (m/s) in XYZ physical coordinates |
| `RST` or `diag(RST)`| float32 `[N_voxels, 6]` or `[N_voxels, 3]` | Reynolds stress tensor (m²/s²) or Diagonal of the Reynolds stress tensor (m²/s²)|
| `p` | float32 `[N_voxels]` | Pressure field (Pa) |
| `mask` | uint8 `[N_voxels]` | Binary mask of the vessel lumen |

**Field Data**

| Field | Description |
|-------|-------------|
| `dtime` | Temporal position of this frame in the cardiac cycle (s) |

---

### Metadata Files

**`meta.json`** (or `meta_low/mid/high.json` for 7p_2Venc_Super): Subject metadata including acquisition geometry, aortic valve area, stenosis grade, peak velocity, Bernoulli pressure gradients, flow-rate curves, wall motion amplitudes, and jet angulation angles.

| Field | Type | Description |
|-------|------|-------------|
| `meta_version` | string | Schema version of the metadata file |
| `subject_id` | string | Unique identifier for the virtual subject |
| `synthetic` | bool | Whether the data is synthetically generated |
| `source_geometry` | string | Identifier of the source aortic geometry |
| `source_background` | string | Identifier of the background patient scan used |
| `breathing_motion` | bool | Whether respiratory motion is included |
| `dataset_variant` | string | Dataset variant identifier (e.g. `7p_2Venc`) |
| `subfolder` | string \| null | Target subfolder |
| **`acquisition`** | object | MRI acquisition parameters |
| `acquisition.spatial_resolution_mm` | float32 `[3]` | Voxel size in mm (X, Y, Z) |
| `acquisition.temporal_resolution_ms` | float | Temporal resolution in milliseconds |
| `acquisition.n_cardiac_frames` | int | Number of reconstructed cardiac frames |
| `acquisition.encoding_directions` | float32 `[N, 3]` | Velocity encoding directions |
| `acquisition.venc_mps` | float32 `[N]` | Velocity encoding limits in m/s per encoding (0 = magnitude) |
| **`geometry`** | object | Aortic geometry measurements |
| `geometry.aortic_valve_area_cm2` | float | Aortic valve orifice area (cm²) |
| `geometry.aortic_inlet_area_cm2` | float | Aortic inlet cross-sectional area (cm²) |
| **`hemodynamics`** | object | Hemodynamic ground-truth quantities |
| `hemodynamics.stenosis_grade` | string | Stenosis severity label (e.g. `Healthy`) |
| `hemodynamics.peak_velocity_mps` | float | Peak systolic velocity (m/s) |
| `hemodynamics.TPG_max_mmhg` | float | Bernoulli maximum transvalvular pressure gradient (mmHg) |
| `hemodynamics.TPG_mean_mmhg` | float | Bernoulli mean transvalvular pressure gradient (mmHg) |
| `hemodynamics.peak_flow_rate_mlps` | float | Peak flow rate (ml/s) |
| `hemodynamics.mean_flow_rate_mlps` | float | Mean flow rate (ml/s) |
| `hemodynamics.flow_rate_curve_mlps` | float `[N]` | Flow rate curve over the cardiac cycle (ml/s) |
| **`wall_motion`** | object | Aortic wall motion parameters |
| `wall_motion.wall_motion_simulated` | bool | Whether wall motion was simulated |
| `wall_motion.ascending_area_diastole_cm2` | float | Ascending aorta cross-sectional area at diastole (cm²) |
| `wall_motion.ascending_area_change_percentage` | float | Relative area change in ascending aorta (%) |
| `wall_motion.descending_area_diastole_cm2` | float | Descending aorta cross-sectional area at diastole (cm²) |
| `wall_motion.descending_area_change_percentage` | float | Relative area change in descending aorta (%) |
| `wall_motion.aortic_volume_diastole_cm3` | float | Aortic (Ascending, arch and descending up to the aortic root height) volume at diastole (cm³)|
| `wall_motion.aortic_volume_change_percentage` | float | Relative volume change over the cardiac cycle (%) |
| `wall_motion.aortic_root_max_displacement_mm` | float | Maximum aortic root displacement (mm) |
| **`jet_angulation`** | object | Aortic jet direction parameters |
| `jet_angulation.jet_tilt_euler_xyz_deg` | float32 `[3]` | Jet tilt as Euler angles in XYZ convention (degrees) |
| `jet_angulation.jet_tilt_total_deg` | float | Total jet tilt angle from the inlet normal (degrees) |
| `jet_angulation.inlet_plane_normal` | float32 `[3]` | Unit normal vector of the aortic inlet plane |
| `jet_angulation.jet_direction` | float32 `[3]` | Unit vector of the peak-velocity jet direction |

---

### Visualization

Each subject includes animated GIF previews for rapid visual quality assessment. All animations come in a noiseless and a noisy variant (aortic SNR = 20). Each GIF shows four vignettes side by side:

| File | Vignettes (left → right) |
|------|--------------------------|
| `syntheticMagnitude.gif` | Reference magnitude · Enc. dir. 1 magnitude · Enc. dir. 2 magnitude · Enc. dir. 3 magnitude |
| `syntheticMagnitudeNoisy.gif` | Same as above with simulated noise |
| `syntheticPhase.gif` | Reference phase · Enc. dir. 1 phase · Enc. dir. 2 phase · Enc. dir. 3 phase |
| `syntheticPhaseNoisy.gif` | Same as above with simulated noise |
| `syntheticTurbulence.gif` | Enc. dir. 1 IVSD · Enc. dir. 2 IVSD · Enc. dir. 3 IVSD · TKE map |
| `syntheticTurbulenceNoisy.gif` | Same as above with simulated noise |
| `syntheticVelocity.gif` | Reference magnitude · Enc. dir. 1 velocity · Enc. dir. 2 velocity · Enc. dir. 3 velocity |
| `syntheticVelocityNoisy.gif` | Same as above with simulated noise |

For the **7p_2Venc_Breathing** variant, the `Visualization/` folder is subdivided into four subfolders, each containing the same eight GIFs described above but animating a different dimension:

| Subfolder | Animated dimension | Notes |
|-----------|-------------------|-------|
| `cardiac_bins/` | Cardiac cycle | Same as the standard case |
| `breathing_bins/` | Breathing phases at peak systole | Cardiac motion frozen at peak systole |
| `breathing_registration/` | Breathing phase at peak systole | Same as `breathing_bins/` but on motion-registered data |
| `composite/` | Combined cardiac and breathing motion | Full 5D animation |

---

## Loading Data

All `.pv` files are PyVista `ImageData` objects (structured VTK grids) compressed with Zstandard. They require the `pyvista` and `pyvista_zstd` packages.

```python
import numpy as np
import pyvista_zstd 

img = pyvista_zstd.read('path/to/7p_4DFlow_00.pv')
sens = pyvista_zstd.read('path/to/sensitivity.pv')

dims    = img.dimensions          # (nx, ny, nz): number of voxels along each axis
spacing = img.spacing             # (dx, dy, dz) in m: voxel sizes 
dtime = img.field_data['dtime']   # (t) in s: time along the cardiac cycle

# Reshape from flat VTK order to 3D+encoding
nx, ny, nz = dims
n_enc = img['real'].shape[1]
n_coils = sens['real'].shape[1]

real = img['real'].reshape((nx, ny, nz, n_enc), order='F')
imag = img['imag'].reshape((nx, ny, nz, n_enc), order='F')
signal = real + 1j*imag

sens_real = sens['real'].reshape((nx, ny, nz, n_coils), order='F')
sens_imag = sens['imag'].reshape((nx, ny, nz, n_coils), order='F')
sensitivity = sens_real + 1j*sens_imag

mask = img['mask'].reshape((nx, ny, nz),         order='F')

kvs      = img.field_data['kvs']       # [n_enc]: encoding strengths
enc_dirs = img.field_data['enc_dirs']  # [n_enc, 3]: encoding directions
```

---

## Funding

The work was financially supported by grant 325230_197702 of the Swiss National Science Foundation (SNSF) and a Microsoft Joint Swiss Research grant.

---
