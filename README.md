<div style="text-align:center;">
  <img src="Documentation/Figures/logo_.png" width="70%">
</div>


# RACLETTE: **R**ealistic Synthetic **A**ortic 4D/5D Flow MRI with **C**omputational **E**nhancement for **T**raining and **Te**sting Algorithms

We introduce **RACLETTE** (**R**ealistic Synthetic **A**ortic 4D/5D Flow MRI with **C**omputational **E**nhancement for **T**raining and **Te**sting Algorithms), a collection of CFD-enhanced synthetic 4D and 5D Flow MRI datasets designed for benchmarking image reconstruction, segmentation, and hemodynamic quantification algorithms.

The data generation method ([Dirix et al. (a), 2024](https://link.springer.com/chapter/10.1007/978-3-031-73281-2_15)) was originally presented at the [9th International Workshop on Simulation and Synthesis in Medical Imaging (SASHIMI 2024)](https://2024.sashimi-workshop.org/), the project is currently being expanded into a comprehensive, openly available resource for the cardiovascular MRI community.

The RACLETTE dataset can be downloaded from ETHZ's research collection: [https://doi.org/10.3929/ethz-c-000799752](https://doi.org/10.3929/ethz-c-000799752). The tructure of the dataset as well as details on the available files are described in the [Documentation/DatasetStructure](Documentation/DatasetStructure/). 

---

## Overview

The **RACLETTE** dataset combines *Computational Fluid Dynamics (CFD)* simulations with *MRI signal modeling* to generate realistic synthetic datasets with known ground truth. Such datasets enable controlled evaluation and comparison of algorithms under reproducible conditions ([Dirix et al. (b), 2024](https://www.nature.com/articles/s41598-024-70449-9)).

<figure style="text-align:center;">
  <img src="Documentation/Figures/cardiac_phases_corrected.png" width="70%">
  <figcaption><em>Figure 1 – Examples of synthetic 4D Flow MRI datasets (cardiac motion).</em></figcaption>
</figure>

<figure style="text-align:center;">
  <img src="Documentation/Figures/breathing_phases_corrected.png" width="70%">
  <figcaption><em>Figure 2 – Examples of synthetic 4D Flow MRI datasets (breathing motion).</em></figcaption>
</figure>

---

## Goals

- Provide realistic, reproducible synthetic **4D/5D Flow MRI** data with **known ground truth**  
- Enable **quantitative benchmarking** of reconstruction and analysis algorithms  
- Support **reproducibility** and **transparency** in MRI flow research  
- Bridge the **CFD** and **MRI physics** communities through open, standardized data

---

## Dataset Families

| Dataset | Description | Target size | Status |
|:---------|:-------------|:-------------|:--------|
| **Aortic 4D Flow** | Aortic time-resolved synthentic MRI (cardiac motion) | 139 virtual subjects | Generated |
| **Aortic 5D Flow** | Aortic respiratory-resolved synthetic MRI (cardiac × breathing motion) | 25 virtual subjects | Generated |
| **Aortic 4D Flow for Superresolution** | Aortic time-resolved synthentic MRI (cardiac motion) with paired Lres-Hres | 25 virtual subjects | Generated |
| **Aortic 4D Flow with icosahedral encoding** | Aortic time-resolved synthentic MRI (cardiac motion) with icosahedral encoding | 25 virtual subjects | Generated |
| **Cerebrovascular 4D Flow** | Time-resolved synthentic MRI of the Circle of Willis | ≈ 20 virtual subjects | Model preparation |

---

## Project Status

**Current phase:** data generation and curation completed 
**Planned full public release:** **May 2026**, aligned with the *ISMRM & ISMRT Annual Meeting 2026*.
 
Data and code will be released progressively as they are finalized and verified.

| Date | Milestone |
|:------|:-----------|
| **Q1-Q3/2024**  ✔️| Original CFD-enhancement methodology for synthetic aortic 4D Flow MRI |
| **08/2024** ✔️| Demonstration of the potential of synthetic 4D Flow MRI datasets for improving image acquisition ([Scientific Reports](https://www.nature.com/articles/s41598-024-70449-9))|
| **06/2024** ✔️| Digital twinning of the Circle of Willis using CFD ([ECCOMAS 2024](https://eccomas2024.org/))|
| **10/2024** ✔️| Presentation of the first CFD-enhanced 4D Flow MRI synthetic dataset ([SASHIMI 2024](https://2024.sashimi-workshop.org/))|
| **10/2024 - 02/2025** ✔️| Aortic 4D Flow MRI data generation trial (~30 virtual subjects) |
| **09/2025** ✔️| Demonstration of the potential of synthetic 4D Flow MRI datasets for training deep learning segmentation algorithms ([ISMRM 2025](https://www.ismrm.org/25m/)) |
| **02 - 12/2025** ✔️| Improvements on registration, morphing and data blending |
| **11/2025** ✔️| Addition of breathing motion to expand data generation to 5D Flow MRI (submission to [ISMRM 2026](https://www.ismrm.org/26m/)) |
| **11/2025** ✔️| Demonstration of the potential of synthetic 5D Flow MRI datasets for training deep learning reconstruction algorithms (submission to [ISMRM 2026](https://www.ismrm.org/26m/)) |
| **11/2025-05/2026** ✔️| Final data generation for aortic 4D and 5D Flow MRI |
| **05/2025-09/2026** ⏳| Expansion of synthetic data generation to simulated cerebrovascular virtual subjects |
| **5/2026** ✔️| **Public release (v1.0)** – datasets, loaders, documentation and examples |
| **Post-release** ⏳ | To be announced. |

---


## Tutorials

A full set of tutorials is available in the [`Tutorials/`](Tutorials/) folder, covering data
download, export, post-processing (segmentation, super-resolution, phase unwrapping, turbulence
encoding), and reconstruction (BART LLR, FlowMRI-Net SSDU). See
[`Tutorials/README.md`](Tutorials/README.md) for the complete overview.

### Quick Start

Follow the steps below to go from a fresh clone to running your first tutorial. All commands
are run from the repository root — no need to change directory after the initial clone.

**1. Clone the repository**
```bash
git clone https://gitlab.ethz.ch/ibt-cmr/publications/raclette.git
cd raclette
```

**2. Create the Python environment**

Requires [Miniconda](https://docs.conda.io/en/latest/miniconda.html) or
[Anaconda](https://www.anaconda.com/download). The `--auto-cuda` flag detects the CUDA version
on your machine and installs the matching PyTorch build automatically.

```bash
Environment/setup_envs.sh pytorch --auto-cuda
conda activate pyvista_311_pytorch
```

**3. Install the tutorial repository dependencies**

The following installs all four external repositories from the local archives — no network
access required. For the best experience and access to all tutorials:

```bash
Environment/install.sh all unzip
```

**4. Download the example datasets**

Downloads all four example cases (~16 GB total) from the public RACLETTE WebDAV share.
Depending on your internet connection this takes between **5 and 30 minutes**.

```bash
python Tutorials/DataDownload/tutorial_data_download.py
```

**5. Run your first tutorial**

As an example, the aortic segmentation tutorial applies a pre-trained nnU-Net model to the
downloaded 4D-flow data and outputs overlay images and metrics:

```bash
python Tutorials/PostProcessing/Segmentation/tutorial_segmentation.py
```

Results are written to `Tutorials/PostProcessing/Segmentation/Results/`.

From here, explore any of the other tutorials in [`Tutorials/`](Tutorials/) or start working
with the data directly using the loaders in [`Scripts/`](Scripts/).

---

## Related Work

RACLETTE type datasets have supported or are associated with several contributions:
- [*ECCOMAS, 2024*](https://eccomas2024.org/event/contribution/90cb1451-95c7-11ee-8178-000c29ddfc0c) – A CFD-enhanced Cerebrovascular 4D Flow MRI Dataset 
- [*Scientific Reports, 2024*](https://www.nature.com/articles/s41598-024-70449-9) – Optimizing encoding strategies for 4D Flow MRI of mean and turbulent flow 
- [*SASHIMI, 2024*](https://link.springer.com/chapter/10.1007/978-3-031-73281-2_15) – Synthesizing Scalable CFD-Enhanced Aortic 4D Flow MRI for Assessing Accuracy and Precision of Deep-Learning Image Reconstruction and Segmentation Tasks  
- [*ISMRM, 2024*](https://archive.ismrm.org/2024/4776.html) – Neural Network-based Classification of Aortic Stenosis Severity and Velocity Inlet Prediction from Cine 2D Flow MRI 
- [*ISMRM, 2024*](https://archive.ismrm.org/2024/0091.html) – Impact of flow encoding strategies on velocity and turbulence quantification in 4D flow MRI 
- [*ISMRM, 2025*](https://archive.ismrm.org/2025/3506.html) – Synthetically trained convolutional neural network vessel segmentation for 4D Flow MRI
- [*JCMR, 2026*](https://www.sciencedirect.com/science/article/pii/S1097664726000530) - Synthetically trained convolutional neural networks for time-resolved aortic segmentation of 4D flow MRI
- *ISMRM 2026 (submitted)* – Various submissions.   

---

## Release Information

- **Authors** — Pietro Dirix, Stefano Buoso, Sebastian Kozerke
- **Contributors** — Gloria Wolkerstorfer, Luuk Jacobs, Sébastien Emery
- **Dataset release:** - May 2026 --> uploading data... 
- **Code** – released under the [MIT License](./LICENSE_code.txt)  
  You are free to use, modify, and distribute the code with proper attribution.
- **Data** – released under the [Creative Commons Attribution-NonCommercial 4.0 International License](./LICENSE_data.txt)  
  The datasets are provided for research and educational use; commercial use is not permitted without explicit permission.  
- **Citation** – please cite RACLETTE and the accompanying SASHIMI 2024 paper as specified in [`CITATION.cff`](./CITATION.cff).

    **Dataset / Repository**  
    > Dirix, P., Buoso, S., & Kozerke, S. (2026).  
    > *RACLETTE: Realistic Synthetic Aortic 4D/5D Flow MRI with Computational Enhancement for Training and Testing Algorithms.*  
    > Version 1.0, released May 9, 2026.
    > https://doi.org/10.3929/ethz-c-000799752

    **Conference paper**  
    > Dirix, P., Jacobs, L., Buoso, S., & Kozerke, S. (2024, October).  
    > *Synthesizing Scalable CFD-Enhanced Aortic 4D Flow MRI for Assessing Accuracy and Precision of Deep-Learning Image Reconstruction and Segmentation Tasks.*  
    > In *International Workshop on Simulation and Synthesis in Medical Imaging* (pp. 157–166). Cham: Springer Nature Switzerland.  
    > https://doi.org/10.1007/978-3-031-73281-2_15

- **Contact** – please open an issue for questions, if you detect a mistake in the dataset or if you encounter an error in the tutorials. We are very grateful for your feedback and suggestions on how to improve and extend the dataset. Please don't hesitate to reach out if you are interested in collaborating with us. 

---

## Funding

The work was financially supported by grant 325230_197702 of the Swiss National Science Foundation (SNSF) and a Microsoft Joint Swiss Research grant.

---