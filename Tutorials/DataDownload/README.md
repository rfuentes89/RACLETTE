# Data Download

Before running any other tutorial, example data must be downloaded from the public RACLETTE
dataset on the ETH Zurich research collection. This tutorial automates the download via WebDAV
and verifies that the data loads correctly with the same readers used throughout the rest of the
tutorial series.

**DOI:** [10.3929/ethz-c-000799752](https://doi.org/10.3929/ethz-c-000799752)

The share is read-only and public; no account or credentials are required. The token used as
the WebDAV username is embedded in the script.

---

## Tutorial: Data Download and Cohort Overview

**Script:** `tutorial_data_download.py`

**Dataset variants available on the share:**

| Variant | Subjects | Description |
|---------|----------|-------------|
| `7p_2Venc` | 139 | 4D flow, 7-point encoding, 2 vencs |
| `7p_2Venc_Breathing` | 25 | 5D flow, 12 breathing bins |
| `7p_2Venc_Super` | 25 | Multi-resolution (Low / Mid / High) |
| `13p_2Venc_ICOSA` | 25 | 13-point icosahedral encoding, 2 vencs |

Each subject follows the standard RACLETTE layout:

```
<variant>/<subject>/
  meta.json          # hemodynamic & geometric metadata (7p_2Venc_Super: meta_low/mid/high.json)
  Data/              # MRI frames + coil sensitivity maps (.pv)
  GroundTruth/       # CFD reference frames (.pv)
  Visualization/     # preview GIFs
```

**Pipeline:**
1. Connect via `webdav4.Client` and browse the top-level catalog.
2. **Part A** (~1 MB): download `meta.json` for every subject in all 4 variants. Build a
   cohort overview: stenosis-grade distribution and peak velocity vs. aortic valve area per
   variant. For `7p_2Venc_Super`, `meta_mid.json` is used (hemodynamics and geometry are
   identical across resolutions; only acquisition spacing and frame count differ).
3. **Part B** (~12.6 GB): download the full `Data/` folder for the tutorial subjects:
   - `VirtualSubject_n001` for `7p_2Venc` and `7p_2Venc_Super`
     (including all three resolution tiers for Super).
   - `VirtualSubject_n004` for `7p_2Venc_Breathing`
     (including all 12 breathing bins).
   - `VirtualSubject_n020` for `13p_2Venc_ICOSA`, a severe-stenosis, high-turbulence case
     used by the TurbulenceEncoding tutorial.
   - `GroundTruth/` for `7p_2Venc` (~1.3 GB, 100 CFD reference frames).
   Re-runs skip files already present on disk.
4. **Part C**: for one representative sub-folder per variant, load data via
   `dataHandler.read_4dflow_frames`, the same reader used by all other tutorials, and verify
   the loaded geometry and vencs against the corresponding `meta.json`.

Downloaded data is saved under `Downloaded/` next to the script.

**Outputs:**

`Results/cohort_overview.png`: per-variant stenosis-grade distribution and scatter plot of
peak velocity vs. aortic valve area across all downloaded metadata. The cohort spans normal to
severely stenotic aortae; peak velocity and valve area show an inverse relationship consistent
with stenotic flow acceleration.

![Cohort overview](Results/cohort_overview.png)

`Results/subject_overview.png`: magnitude and velocity slices of the downloaded subject for
each variant (`VirtualSubject_n001`, `n004`, or `n020`), confirming correct geometry orientation
and velocity encoding signs across all four dataset variants.

![Subject overview](Results/subject_overview.png)
