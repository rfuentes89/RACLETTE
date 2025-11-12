# Synthetic 5D Flow MRI with Respiratory Motion

This document provides a short introduction to the RACLETTE 5D Flow MRI dataset, an extension of the synthetic 4D Flow MRI framework to include **respiratory motion** and investigate **self-gated free-breathing acquisitions**.

---

## Motivation

Free-breathing 5D Flow MRI allows simultaneous assessment of **cardiac** and **respiratory dynamics**, but in-vivo acquisitions suffer from:
- Motion artefacts,
- Undersampling,
- Lack of precise ground truth for quantitative evaluation.

Synthetic data provides full control of geometry, flow, and motion, enabling **quantitative benchmarking** of motion-compensated reconstruction and analysis methods.

---

## Method

<figure style="text-align:center;">
  <img src="Documentation/Figures/pipeline_5D.png" width="70%">
  <figcaption><em>Figure 1 – Overview of the synthetic 5D flow MRI data generation pipeline. (a.2-3) In-vivo 4D/5D Flow MRI and aortic geometry datasets. (a.1-b–c) CFD simulations provide ground-truth hemodynamics. (d) Registration aligns simulated and in-vivo data, including respiratory motion. (e) MR synthesis generates phase-encoded signals. (f.1-2) Synthetic 5D Flow MRI data scan be used for free-breathing, gated, or self-gated acquisitions. (g) Resulting datasets could enable training, validation and evaluation of neural networks. </em></figcaption>
</figure>

---

## Dataset Design

| Component | Description |
|:-----------|:-------------|
| **Geometry** | Patient-specific aortic CFD mesh with boundary conditions derived from flow measurements. |
| **Cardiac phases** | ~25 temporal cardiac frames. |
| **Respiratory phases** | 2–4 respiratory bins derived from in-vivo motion fields. |
| **Velocity encoding** | 3-directional, Cartesian encoding. |
| **Output fields** | Magnitude and velocity volumes for each cardiac–respiratory state. |

---

## Results Overview

- Self-gated reconstructions with **2–3 respiratory bins** achieved the **lowest velocity errors** (nRMSEᵥ ≈ 0.42).  
- The approach demonstrates that incorporating realistic respiratory motion in synthetic datasets allows controlled benchmarking of **motion-resolved 5D Flow MRI** reconstructions.

---

## Significance

The synthetic 5D Flow MRI dataset:
- Provides *ground-truth* motion, flow, and magnitude information.  
- Bridges CFD simulations and MR physics for realistic data generation.  
- Enables systematic evaluation of **free-breathing and motion-compensated reconstruction** methods.

---

