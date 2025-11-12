# RACLETTE: **R**ealistic Synthetic **A**ortic 4D Flow MRI with **C**omputationa**l** **E**nhancement for **T**raining and **Te**sting Algorithms

We introduce RACLETTE (**R**ealistic Synthetic **A**ortic 4D Flow MRI with **C**omputationa**l** **E**nhancement for **T**raining and **Te**sting Algorithms), a collection of Computational Fluid Dynamics (CFD)-enhanced Aortic 4D Flow MRI datasets presented at the [9th International Workshop on Simulation and Synthesis in Medical Imaging](https://2024.sashimi-workshop.org/) (SASHIMI 2024). 

This repository will contain code & data currently being curated.

![Alt text](logo_.png)

<p align="center" width="100%">
  <img width="33%" src="logo_.png" />
</p>

# RACLETTE: **R**ealistic Synthetic **A**ortic 4D/5D Flow MRI with **C**omputational **E**nhancement for **T**raining and **Te**sting Algorithms

We introduce **RACLETTE** (**R**ealistic Synthetic **A**ortic 4D/5D Flow MRI with **C**omputational **E**nhancement for **T**raining and **Te**sting Algorithms), a collection of CFD-enhanced synthetic 4D and 5D Flow MRI datasets designed for benchmarking image reconstruction, segmentation, and hemodynamic quantification algorithms.

Originally presented at the [9th International Workshop on Simulation and Synthesis in Medical Imaging (SASHIMI 2024)](https://2024.sashimi-workshop.org/), the project is being expanded into a comprehensive, openly available resource for the cardiovascular MRI community.

---

## Project Status

**Current phase:** data generation and curation in progress  
**Planned public release:** **9 May 2026**, aligned with the *ISMRM & ISMRT Annual Meeting 2026* in Singapore.

This repository currently contains project documentation, structure definitions, and teaser material.  
Data and code will be released progressively as they are finalized and verified.

---

## Overview

The **RACLETTE** framework combines *Computational Fluid Dynamics (CFD)* simulations with *numerical MRI signal modeling* to generate realistic synthetic datasets with known ground truth.  
These datasets enable controlled evaluation and comparison of algorithms under reproducible conditions.

---

## Planned Dataset Families

| Dataset | Description | Target size | Status |
|:---------|:-------------|:-------------|:--------|
| **Aortic 4D Flow** | Time-resolved volumetric velocity fields with CFD-based realism | ≈ 500 synthetic subjects | Generation in progress |
| **Aortic 5D Flow** | Respiratory-resolved synthetic MRI (cardiac × breathing motion) | ≈ 100 cases | Generation in progress |
| **Cerebrovascular 4D Flow** | High-resolution synthetic flow in the Circle of Willis | ≈ 50 cases | Model preparation |

---

## Roadmap

| Date | Milestone |
|:------|:-----------|
| **Q4 2025** | Finalize simulation pipelines and dataset schemas |
| **Q1 2026** | Quality control and metadata consolidation |
| **9 May 2026** | **Public release (v1.0)** – datasets, loaders, and documentation |
| **Post-release** | Extended cohorts, additional physics models, benchmark scripts |

---

## Case Study (Teaser)

A preview of the upcoming **5D Flow dataset** is available here:

- [ISMRM 2026 Case Study – Free-breathing 5D Flow MRI](./docs/case-studies/ISMRM_2026_Breathing.pdf)

This study demonstrates the integration of realistic respiratory motion into synthetic CFD-based MRI data.  
Self-gated reconstructions using two to three respiratory bins achieved the lowest velocity errors (nRMSEᵥ ≈ 0.42), illustrating the value of RACLETTE data for benchmarking free-breathing MRI strategies.

A small teaser sample will be provided under [`data/teasers/`](./data/teasers/) for testing file formats and loaders.

---

## Repository Layout

