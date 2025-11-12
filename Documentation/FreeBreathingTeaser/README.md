# Synthetic 5D Flow MRI with Respiratory Motion

This document provides a short introduction to the **RACLETTE 5D Flow MRI** dataset, an extension of the synthetic 4D Flow MRI framework to include **respiratory motion** and **self-gated free-breathing acquisitions**.

---

## 🩺 Motivation

Free-breathing 5D Flow MRI allows simultaneous assessment of **cardiac** and **respiratory dynamics**, but in-vivo acquisitions suffer from:
- Motion artefacts,
- Undersampling,
- Lack of precise ground truth for quantitative evaluation.

Synthetic data provides full control of geometry, flow, and motion, enabling **quantitative benchmarking** of motion-compensated reconstruction and analysis methods.

---

## ⚙️ Approach

- **Base flow fields:** Computed using CFD simulations of the thoracic aorta with physiologic inflow waveforms.  
- **Respiratory motion:** Extracted from in-vivo 5D Flow data and applied to the CFD fields to generate realistic deformation fields.  
- **MRI signal synthesis:** A numerical signal model was used to generate k-space data under different respiratory and cardiac states.  
- **Reconstruction:** Self-gating and binning approaches were evaluated to recover motion-resolved velocity fields.

---

## 🧩 Dataset Design

| Component | Description |
|:-----------|:-------------|
| **Geometry** | Patient-specific aortic CFD mesh with boundary conditions derived from flow measurements. |
| **Cardiac phases** | ~25 temporal cardiac frames. |
| **Respiratory phases** | 2–4 respiratory bins derived from in-vivo motion fields. |
| **Velocity encoding** | 3-directional, Cartesian encoding. |
| **Output fields** | Magnitude and velocity volumes for each cardiac–respiratory state. |

---

## 📈 Results Overview

- Self-gated reconstructions with **2–3 respiratory bins** achieved the **lowest velocity errors** (nRMSEᵥ ≈ 0.42).  
- The approach demonstrates that incorporating realistic respiratory motion in synthetic datasets allows controlled benchmarking of **motion-resolved 5D Flow MRI** reconstructions.

---

## 💡 Significance

The synthetic 5D Flow MRI dataset:
- Provides *ground-truth* motion, flow, and magnitude information.  
- Bridges CFD simulations and MR physics for realistic data generation.  
- Enables systematic evaluation of **free-breathing and motion-compensated reconstruction** methods.

---

