# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# RACLETTE · Realistic Synthetic Aortic 4D/5D Flow MRI
# Description : k-space utilities (centered FFT/IFFT, forward undersampling
#               model) and BART LLR compressed-sensing reconstruction helpers
# Version     : 1.0
# Authors     : P. Dirix; S. Buoso; S. Kozerke
# License     : MIT (code) · CC-BY-NC-4.0 (data)
# Repo        : https://gitlab.ethz.ch/ibt-cmr/publications/raclette
# Dataset     : https://doi.org/10.3929/ethz-c-000799752
# Cite        : https://doi.org/10.1007/978-3-031-73281-2_15 (paper)
#               https://doi.org/10.3929/ethz-c-000799752 (dataset)
# -----------------------------------------------------------------------------
import os
import sys

import numpy as np


def fftnc(x, axes=(0, 1, 2)):
    """Centered, unitary FFT (image -> k-space).

    Matches BART's `fft -u <bitmask>` convention: both image and k-space are
    centered in their array (DC / k-space origin at the geometric center).

    Parameters
    ----------
    x    : np.ndarray, complex
    axes : tuple of int – axes to transform

    Returns
    -------
    np.ndarray, same shape/dtype as `x`
    """
    return np.fft.fftshift(np.fft.fftn(np.fft.ifftshift(x, axes=axes), axes=axes, norm='ortho'), axes=axes)


def ifftnc(x, axes=(0, 1, 2)):
    """Centered, unitary inverse FFT (k-space -> image).

    Matches BART's `fft -u -i <bitmask>` convention; inverse of `fftnc`.

    Parameters
    ----------
    x    : np.ndarray, complex
    axes : tuple of int – axes to transform

    Returns
    -------
    np.ndarray, same shape/dtype as `x`
    """
    return np.fft.fftshift(np.fft.ifftn(np.fft.ifftshift(x, axes=axes), axes=axes, norm='ortho'), axes=axes)


def simulate_undersampled_kspace(image, sens, mask, axes=(0, 1, 2)):
    """Forward model for retrospective multi-coil undersampling.

    Combines the image with the coil sensitivities, transforms to k-space
    with a centered FFT, then zeroes out non-sampled locations.

    Parameters
    ----------
    image : np.ndarray, shape (*dims, n_frames), complex
    sens  : np.ndarray, shape (*dims, n_coils), complex
    mask  : np.ndarray, shape (*dims, n_frames) – sampling mask/count,
            broadcast over coils; locations where `mask == 0` are zeroed
    axes  : tuple of int – spatial axes to FFT (default: the first 3 dims)

    Returns
    -------
    np.ndarray, shape (*dims, n_coils, n_frames), complex – undersampled k-space
    """
    coil_images = image[..., np.newaxis, :] * sens[..., :, np.newaxis]
    kspace = fftnc(coil_images, axes=axes)
    return kspace * (mask[..., np.newaxis, :] > 0)


def bart_llr_recon(kspace, sens, blk, lam, n_iter=20):
    """Locally Low Rank (LLR) compressed-sensing recon via BART `pics`.

    Jointly reconstructs all frames in `kspace` by placing them along BART's
    TIME dimension (array index 10), enabling spatiotemporal LLR
    regularization (`-R L:7:7:{lam}`, spatial decimation over x/y/z).

    Requires a working BART installation with the `TOOLBOX_PATH` environment
    variable set (see https://mrirecon.github.io/bart/).

    Parameters
    ----------
    kspace : np.ndarray, shape (*dims, n_coils, n_frames), complex – undersampled k-space
    sens   : np.ndarray, shape (*dims, n_coils), complex – coil sensitivity maps
    blk    : int   – LLR block size (`-b`)
    lam    : float – LLR regularization weight (`-R L:7:7:{lam}`)
    n_iter : int   – number of `pics` iterations (`-i`)

    Returns
    -------
    np.ndarray, shape (*dims, n_frames), complex – reconstructed images
    """
    sys.path.append(os.path.join(os.environ['TOOLBOX_PATH'], 'python'))
    from bart import bart

    *dims, ncoil, nframes = kspace.shape
    pad = (1,) * 6  # BART dims 4-9, unused here

    kspace_bart = kspace.reshape(*dims, ncoil, *pad, nframes).astype(np.complex64)
    sens_bart = sens.reshape(*dims, ncoil, *pad, 1).astype(np.complex64)

    out = bart(1, f'pics -u1 -w 1 -H -d0 -e -i {n_iter} -b {blk} -R L:7:7:{lam}', kspace_bart, sens_bart)
    out = out.reshape(*dims, nframes)

    # BART's internal centered FFT uses a phase-modulation ("fftmod")
    # convention, which differs from fftnc/ifftnc's array-shift
    # (fftshift/ifftshift) convention by exactly one sample on each
    # odd-length spatial axis (fftshift and ifftshift differ by one sample
    # for odd N, but coincide for even N). Without this correction, `out` is
    # circularly shifted by -1 voxel relative to `kspace`/`sens` on every
    # odd-length axis -- confirmed via a fully-sampled, near-zero-lambda
    # sanity check (50% magnitude error collapsing to ~7% once corrected).
    shift = tuple(-(d % 2) for d in dims)
    if any(shift):
        out = np.roll(out, shift=shift, axis=tuple(range(len(dims))))

    return out
